from __future__ import annotations

import uuid
from datetime import datetime, timezone
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.models import Account, Category, RawInput, Transaction, utcnow
from app.schemas import (
    ParsedPreview,
    TransactionDeleteResponse,
    TransactionIngestRequest,
    TransactionIngestResponse,
    TransactionListResponse,
    TransactionPatchRequest,
    TransactionRead,
)
from app.services.budget_engine import compute_budget_impact
from app.services.parser import EntityOption, ParseResult, parse_transaction_text

_AUTO_CLEAR_ACCOUNT_REASONS = {"missing_account", "ambiguous_account"}
_AUTO_CLEAR_CATEGORY_REASONS = {"missing_category", "ambiguous_category"}


def _ensure_utc(dt: datetime | None) -> datetime:
    if dt is None:
        return utcnow()
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _to_transaction_read(tx: Transaction) -> TransactionRead:
    return TransactionRead(
        id=tx.id,
        raw_input_id=tx.raw_input_id,
        idempotency_key=tx.idempotency_key,
        account_id=tx.account_id,
        account_name=tx.account.name if tx.account else None,
        category_id=tx.category_id,
        category_name=tx.category.name if tx.category else None,
        tx_type=tx.tx_type,  # type: ignore[arg-type]
        amount=tx.amount,
        currency=tx.currency,
        merchant=tx.merchant,
        note=tx.note,
        raw_text=tx.raw_input.raw_text if tx.raw_input else None,
        occurred_at=tx.occurred_at,
        needs_review=tx.needs_review,
        review_reasons=list(tx.review_reasons or []),
        created_at=tx.created_at,
        updated_at=tx.updated_at,
        deleted_at=tx.deleted_at,
    )


def _load_active_options(db: Session) -> tuple[list[EntityOption], list[EntityOption]]:
    accounts = db.scalars(select(Account).where(Account.is_active.is_(True))).all()
    categories = db.scalars(select(Category).where(Category.is_active.is_(True))).all()
    acc_opts = [
        EntityOption(id=a.id, name=a.name, aliases=tuple(a.aliases or ()))
        for a in accounts
    ]
    cat_opts = [
        EntityOption(id=c.id, name=c.name, aliases=tuple(c.aliases or ()), kind=c.kind)
        for c in categories
    ]
    return acc_opts, cat_opts


def _build_parse_result(
    db: Session,
    payload: TransactionIngestRequest,
) -> ParseResult:
    acc_opts, cat_opts = _load_active_options(db)

    if payload.raw_text and payload.raw_text.strip():
        parsed = parse_transaction_text(payload.raw_text, acc_opts, cat_opts)
    else:
        # Input manual terstruktur dari Web Dashboard (tanpa raw_text)
        review_reasons: list[str] = []
        if payload.account_id is None:
            review_reasons.append("missing_account")
        if payload.category_id is None:
            review_reasons.append("missing_category")
        parsed = ParseResult(
            amount=payload.amount,
            tx_type=payload.tx_type or "expense",
            account_id=payload.account_id,
            account_name=None,
            category_id=payload.category_id,
            category_name=None,
            merchant=payload.merchant,
            note=payload.note,
            needs_review=len(review_reasons) > 0,
            review_reasons=review_reasons,
            parse_status="needs_review" if review_reasons else "parsed",
            parse_confidence=Decimal("1.00") if not review_reasons else Decimal("0.70"),
            parse_notes="structured_input",
        )

    # Field eksplisit (jika dikirim) menang atas hasil parser
    amount = payload.amount if payload.amount is not None else parsed.amount
    tx_type = payload.tx_type if payload.tx_type is not None else parsed.tx_type
    account_id = payload.account_id if payload.account_id is not None else parsed.account_id
    category_id = payload.category_id if payload.category_id is not None else parsed.category_id
    merchant = payload.merchant if payload.merchant is not None else parsed.merchant
    note = payload.note if payload.note is not None else parsed.note

    reasons = list(parsed.review_reasons)
    if payload.amount is not None:
        reasons = [r for r in reasons if r not in ("missing_amount", "ambiguous_amount")]
    if payload.account_id is not None:
        reasons = [r for r in reasons if r not in _AUTO_CLEAR_ACCOUNT_REASONS]
    if payload.category_id is not None:
        reasons = [r for r in reasons if r not in _AUTO_CLEAR_CATEGORY_REASONS]

    acc_name = next((a.name for a in acc_opts if a.id == account_id), parsed.account_name)
    cat_name = next((c.name for c in cat_opts if c.id == category_id), parsed.category_name)

    if amount is None:
        return ParseResult(
            amount=None,
            tx_type=tx_type,
            account_id=account_id,
            account_name=acc_name,
            category_id=category_id,
            category_name=cat_name,
            merchant=merchant,
            note=note,
            needs_review=True,
            review_reasons=["missing_amount"],
            parse_status="failed",
            parse_confidence=Decimal("0.00"),
            parse_notes=parsed.parse_notes or "Nominal tidak ditemukan.",
        )

    needs_review = len(reasons) > 0
    return ParseResult(
        amount=amount,
        tx_type=tx_type,
        account_id=account_id,
        account_name=acc_name,
        category_id=category_id,
        category_name=cat_name,
        merchant=merchant,
        note=note,
        needs_review=needs_review,
        review_reasons=reasons,
        parse_status="needs_review" if needs_review else "parsed",
        parse_confidence=parsed.parse_confidence if needs_review else Decimal("0.95"),
        parse_notes=", ".join(reasons) if reasons else "ok",
    )


def _parse_preview_from_result(parsed: ParseResult) -> ParsedPreview:
    return ParsedPreview(
        amount=parsed.amount,
        tx_type=parsed.tx_type,
        account_id=parsed.account_id,
        account_name=parsed.account_name,
        category_id=parsed.category_id,
        category_name=parsed.category_name,
        merchant=parsed.merchant,
        note=parsed.note,
        needs_review=parsed.needs_review,
        review_reasons=list(parsed.review_reasons),
        parse_status=parsed.parse_status,
        parse_confidence=parsed.parse_confidence,
    )


def ingest_transaction(
    db: Session,
    *,
    payload: TransactionIngestRequest,
    idempotency_key: str | None,
    tz_name: str,
) -> tuple[TransactionIngestResponse, int]:
    """Proses POST /v1/transactions dengan dukungan idempotency, dry_run, dan raw_inputs audit."""
    clean_key = idempotency_key.strip() if idempotency_key and idempotency_key.strip() else None
    occurred_at = _ensure_utc(payload.occurred_at)

    # 1. Cek idempotency terlebih dahulu (hanya untuk non-dry_run)
    if not payload.dry_run and clean_key is not None:
        existing_tx = db.scalar(
            select(Transaction)
            .options(
                selectinload(Transaction.account),
                selectinload(Transaction.category),
                selectinload(Transaction.raw_input),
            )
            .where(Transaction.idempotency_key == clean_key)
        )
        if existing_tx is not None:
            impact = compute_budget_impact(
                db,
                amount=existing_tx.amount,
                tx_type=existing_tx.tx_type,
                category_id=existing_tx.category_id,
                occurred_at=existing_tx.occurred_at,
                tz_name=tz_name,
                exclude_tx_id=existing_tx.id,
            )
            preview = ParsedPreview(
                amount=existing_tx.amount,
                tx_type=existing_tx.tx_type,  # type: ignore[arg-type]
                account_id=existing_tx.account_id,
                account_name=existing_tx.account.name if existing_tx.account else None,
                category_id=existing_tx.category_id,
                category_name=existing_tx.category.name if existing_tx.category else None,
                merchant=existing_tx.merchant,
                note=existing_tx.note,
                needs_review=existing_tx.needs_review,
                review_reasons=list(existing_tx.review_reasons or []),
                parse_status="needs_review" if existing_tx.needs_review else "parsed",
                parse_confidence=(
                    existing_tx.raw_input.parse_confidence
                    if existing_tx.raw_input and existing_tx.raw_input.parse_confidence is not None
                    else Decimal("1.00")
                ),
            )
            return (
                TransactionIngestResponse(
                    dry_run=False,
                    idempotent_replay=True,
                    transaction=_to_transaction_read(existing_tx),
                    parsed=preview,
                    budget_impact=impact,
                ),
                status.HTTP_200_OK,
            )

        existing_raw = db.scalar(select(RawInput).where(RawInput.idempotency_key == clean_key))
        if existing_raw is not None and existing_raw.parse_status == "failed":
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail={
                    "message": "Nominal tidak ditemukan pada teks input (idempotent replay).",
                    "raw_input_id": str(existing_raw.id),
                    "review_reasons": ["missing_amount"],
                },
            )

    # 2. Parse input teks bebas / terstruktur
    parsed = _build_parse_result(db, payload)
    preview = _parse_preview_from_result(parsed)

    # 3. Mode dry_run: tidak menulis ke DB dan tidak mengonsumsi Idempotency-Key
    if payload.dry_run:
        if parsed.amount is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail={
                    "message": "Nominal tidak ditemukan pada teks input.",
                    "dry_run": True,
                    "review_reasons": parsed.review_reasons,
                },
            )
        impact = compute_budget_impact(
            db,
            amount=parsed.amount,
            tx_type=parsed.tx_type,
            category_id=parsed.category_id,
            occurred_at=occurred_at,
            tz_name=tz_name,
        )
        return (
            TransactionIngestResponse(
                dry_run=True,
                idempotent_replay=False,
                transaction=None,
                parsed=preview,
                budget_impact=impact,
            ),
            status.HTTP_200_OK,
        )

    # 4. Catat audit trail di raw_inputs (termasuk jika gagal parse nominal)
    raw_key = clean_key or f"auto-{uuid.uuid4()}"
    raw_input = RawInput(
        idempotency_key=raw_key,
        source=payload.source,
        raw_text=payload.raw_text,
        raw_payload=payload.model_dump(mode="json"),
        parse_status=parsed.parse_status,
        parse_confidence=parsed.parse_confidence,
        parse_notes=parsed.parse_notes,
    )
    db.add(raw_input)

    if parsed.amount is None:
        db.commit()
        db.refresh(raw_input)
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={
                "message": "Nominal tidak ditemukan pada teks input. Raw input tetap dicatat untuk audit.",
                "raw_input_id": str(raw_input.id),
                "review_reasons": parsed.review_reasons,
            },
        )

    # 5. Validasi FK account_id / category_id jika diberikan secara eksplisit
    if parsed.account_id is not None and db.get(Account, parsed.account_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Account not found")
    if parsed.category_id is not None and db.get(Category, parsed.category_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Category not found")

    db.flush()  # pastikan raw_input.id tersedia

    tx = Transaction(
        raw_input_id=raw_input.id,
        idempotency_key=clean_key,
        account_id=parsed.account_id,
        category_id=parsed.category_id,
        tx_type=parsed.tx_type,
        amount=parsed.amount,
        currency="IDR",
        merchant=parsed.merchant,
        note=parsed.note,
        occurred_at=occurred_at,
        needs_review=parsed.needs_review,
        review_reasons=list(parsed.review_reasons),
    )
    db.add(tx)
    db.commit()

    # Reload relasi untuk response lengkap
    saved_tx = db.scalar(
        select(Transaction)
        .options(
            selectinload(Transaction.account),
            selectinload(Transaction.category),
            selectinload(Transaction.raw_input),
        )
        .where(Transaction.id == tx.id)
    )
    assert saved_tx is not None

    impact = compute_budget_impact(
        db,
        amount=saved_tx.amount,
        tx_type=saved_tx.tx_type,
        category_id=saved_tx.category_id,
        occurred_at=saved_tx.occurred_at,
        tz_name=tz_name,
        exclude_tx_id=saved_tx.id,
    )

    return (
        TransactionIngestResponse(
            dry_run=False,
            idempotent_replay=False,
            transaction=_to_transaction_read(saved_tx),
            parsed=preview,
            budget_impact=impact,
        ),
        status.HTTP_201_CREATED,
    )


def list_transactions(
    db: Session,
    *,
    needs_review: bool | None = None,
    category_id: uuid.UUID | None = None,
    account_id: uuid.UUID | None = None,
    tx_type: str | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    search: str | None = None,
    include_deleted: bool = False,
    limit: int = 50,
    offset: int = 0,
) -> TransactionListResponse:
    conditions = []
    if not include_deleted:
        conditions.append(Transaction.deleted_at.is_(None))
    if needs_review is not None:
        conditions.append(Transaction.needs_review.is_(needs_review))
    if category_id is not None:
        conditions.append(Transaction.category_id == category_id)
    if account_id is not None:
        conditions.append(Transaction.account_id == account_id)
    if tx_type is not None:
        conditions.append(Transaction.tx_type == tx_type)
    if date_from is not None:
        conditions.append(Transaction.occurred_at >= _ensure_utc(date_from))
    if date_to is not None:
        conditions.append(Transaction.occurred_at <= _ensure_utc(date_to))
    if search and search.strip():
        pattern = f"%{search.strip()}%"
        conditions.append(
            or_(
                Transaction.merchant.ilike(pattern),
                Transaction.note.ilike(pattern),
            )
        )

    total = int(db.scalar(select(func.count(Transaction.id)).where(*conditions)) or 0)
    rows = db.scalars(
        select(Transaction)
        .options(
            selectinload(Transaction.account),
            selectinload(Transaction.category),
            selectinload(Transaction.raw_input),
        )
        .where(*conditions)
        .order_by(Transaction.occurred_at.desc(), Transaction.created_at.desc())
        .limit(limit)
        .offset(offset)
    ).all()

    return TransactionListResponse(
        total=total,
        limit=limit,
        offset=offset,
        items=[_to_transaction_read(row) for row in rows],
    )


def patch_transaction(
    db: Session,
    *,
    transaction_id: uuid.UUID,
    payload: TransactionPatchRequest,
) -> TransactionRead:
    tx = db.scalar(
        select(Transaction)
        .options(
            selectinload(Transaction.account),
            selectinload(Transaction.category),
            selectinload(Transaction.raw_input),
        )
        .where(Transaction.id == transaction_id, Transaction.deleted_at.is_(None))
    )
    if tx is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transaction not found")

    provided = payload.model_fields_set

    if "account_id" in provided:
        if payload.account_id is not None and db.get(Account, payload.account_id) is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Account not found")
        tx.account_id = payload.account_id

    if "category_id" in provided:
        if payload.category_id is not None and db.get(Category, payload.category_id) is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Category not found")
        tx.category_id = payload.category_id

    if "tx_type" in provided and payload.tx_type is not None:
        tx.tx_type = payload.tx_type
    if "amount" in provided and payload.amount is not None:
        tx.amount = payload.amount
    if "merchant" in provided:
        tx.merchant = payload.merchant
    if "note" in provided:
        tx.note = payload.note
    if "occurred_at" in provided and payload.occurred_at is not None:
        tx.occurred_at = _ensure_utc(payload.occurred_at)

    # Sinkronkan review_reasons & needs_review saat user melengkapi kategori/akun
    reasons = list(payload.review_reasons) if "review_reasons" in provided and payload.review_reasons is not None else list(tx.review_reasons or [])
    if tx.account_id is not None:
        reasons = [r for r in reasons if r not in _AUTO_CLEAR_ACCOUNT_REASONS]
    if tx.category_id is not None:
        reasons = [r for r in reasons if r not in _AUTO_CLEAR_CATEGORY_REASONS]
    tx.review_reasons = reasons

    if "needs_review" in provided and payload.needs_review is not None:
        tx.needs_review = payload.needs_review
    else:
        tx.needs_review = len(reasons) > 0

    db.commit()
    db.refresh(tx)
    # Reload relasi setelah update FK
    updated = db.scalar(
        select(Transaction)
        .options(
            selectinload(Transaction.account),
            selectinload(Transaction.category),
            selectinload(Transaction.raw_input),
        )
        .where(Transaction.id == tx.id)
    )
    assert updated is not None
    return _to_transaction_read(updated)


def soft_delete_transaction(db: Session, *, transaction_id: uuid.UUID) -> TransactionDeleteResponse:
    tx = db.scalar(
        select(Transaction).where(
            Transaction.id == transaction_id,
            Transaction.deleted_at.is_(None),
        )
    )
    if tx is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transaction not found")

    tx.deleted_at = utcnow()
    db.commit()
    db.refresh(tx)
    assert tx.deleted_at is not None
    return TransactionDeleteResponse(id=tx.id, deleted_at=tx.deleted_at, soft_deleted=True)
