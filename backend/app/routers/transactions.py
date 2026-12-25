from __future__ import annotations

import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, Header, Query, Response
from sqlalchemy.orm import Session

from app.auth import require_ingest_token
from app.config import Settings, get_settings
from app.db import get_db
from app.schemas import (
    TransactionDeleteResponse,
    TransactionIngestRequest,
    TransactionIngestResponse,
    TransactionListResponse,
    TransactionPatchRequest,
    TransactionRead,
)
from app.services.transactions import (
    ingest_transaction,
    list_transactions,
    patch_transaction,
    soft_delete_transaction,
)

router = APIRouter(
    prefix="/v1/transactions",
    tags=["transactions"],
    dependencies=[Depends(require_ingest_token)],
)


@router.post("", response_model=TransactionIngestResponse)
def create_transaction(
    payload: TransactionIngestRequest,
    response: Response,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> TransactionIngestResponse:
    result, status_code = ingest_transaction(
        db,
        payload=payload,
        idempotency_key=idempotency_key,
        tz_name=settings.app_timezone,
    )
    response.status_code = status_code
    return result


@router.get("", response_model=TransactionListResponse)
def get_transactions(
    needs_review: bool | None = Query(default=None),
    category_id: uuid.UUID | None = Query(default=None),
    account_id: uuid.UUID | None = Query(default=None),
    tx_type: str | None = Query(default=None),
    date_from: datetime | None = Query(default=None),
    date_to: datetime | None = Query(default=None),
    search: str | None = Query(default=None),
    include_deleted: bool = Query(default=False),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> TransactionListResponse:
    return list_transactions(
        db,
        needs_review=needs_review,
        category_id=category_id,
        account_id=account_id,
        tx_type=tx_type,
        date_from=date_from,
        date_to=date_to,
        search=search,
        include_deleted=include_deleted,
        limit=limit,
        offset=offset,
    )


@router.patch("/{transaction_id}", response_model=TransactionRead)
def update_transaction(
    transaction_id: uuid.UUID,
    payload: TransactionPatchRequest,
    db: Session = Depends(get_db),
) -> TransactionRead:
    return patch_transaction(db, transaction_id=transaction_id, payload=payload)


@router.delete("/{transaction_id}", response_model=TransactionDeleteResponse)
def delete_transaction(
    transaction_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> TransactionDeleteResponse:
    return soft_delete_transaction(db, transaction_id=transaction_id)
