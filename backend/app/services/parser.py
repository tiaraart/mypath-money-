from __future__ import annotations

import re
import uuid
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from typing import Literal

TxType = Literal["expense", "income", "transfer"]


@dataclass(frozen=True)
class EntityOption:
    id: uuid.UUID
    name: str
    aliases: tuple[str, ...] = ()
    kind: str | None = None  # khusus category ('expense' | 'income' | 'transfer')


@dataclass(frozen=True)
class ParseResult:
    amount: int | None
    tx_type: TxType
    account_id: uuid.UUID | None
    account_name: str | None
    category_id: uuid.UUID | None
    category_name: str | None
    merchant: str | None
    note: str | None
    needs_review: bool
    review_reasons: list[str] = field(default_factory=list)
    parse_status: Literal["parsed", "needs_review", "failed"] = "parsed"
    parse_confidence: Decimal = Decimal("1.00")
    parse_notes: str | None = None


# Regex untuk nominal Indonesia:
# - Dengan suffix: 25k, 25.5k, 25,5rb, 25 ribu, 1.5jt, 1,5 juta, Rp 25k
# - Tanpa suffix: Rp 35.000, Rp35000, 35.000, 1.250.000, 35000 (minimal 3 digit agar tidak nabrak angka kecil seperti "2 kopi")
_AMOUNT_PATTERN = re.compile(
    r"(?i)(?<![a-z0-9])"
    r"(?:rp\.?\s*)?"
    r"(?:"
    r"(?P<suffixed_num>\d+(?:[.,]\d+)?)\s*(?P<suffix>juta|jt|ribu|rb|k)\b"
    r"|"
    r"(?P<dotted_num>\d{1,3}(?:\.\d{3})+)(?![.,\d])"
    r"|"
    r"(?P<plain_num>\d{3,12})(?![.,\d])"
    r")"
)

_INCOME_KEYWORDS = ("gaji", "pemasukan", "income", "bonus", "refund", "cashback", "terima", "dibayar")
_TRANSFER_KEYWORDS = ("transfer", "tf", "topup", "top up", "pindah saldo")
_FILLER_WORDS = {"di", "ke", "dari", "via", "pakai", "pake", "buat", "untuk", "rp", "idr"}


def _parse_number_with_suffix(num_str: str, suffix: str) -> int | None:
    normalized = num_str.replace(",", ".")
    try:
        value = Decimal(normalized)
    except InvalidOperation:
        return None

    suf = suffix.lower()
    if suf in ("k", "rb", "ribu"):
        multiplier = Decimal(1_000)
    elif suf in ("jt", "juta"):
        multiplier = Decimal(1_000_000)
    else:
        return None

    amount = int((value * multiplier).quantize(Decimal("1")))
    return amount if amount > 0 else None


def extract_amount(text: str) -> tuple[int | None, tuple[int, int] | None, bool]:
    """Ekstrak nominal Rupiah dari teks bebas.

    Returns:
        (amount_idr, span, multiple_candidates)
    """
    matches: list[tuple[int, tuple[int, int], int]] = []  # (priority, span, amount)

    for m in _AMOUNT_PATTERN.finditer(text):
        amount: int | None = None
        priority = 1
        if m.group("suffixed_num") is not None:
            amount = _parse_number_with_suffix(m.group("suffixed_num"), m.group("suffix"))
            priority = 3  # paling yakin karena eksplisit k/rb/jt
        elif m.group("dotted_num") is not None:
            digits = m.group("dotted_num").replace(".", "")
            amount = int(digits)
            priority = 2
        elif m.group("plain_num") is not None:
            amount = int(m.group("plain_num"))
            priority = 2 if m.group(0).lower().startswith("rp") else 1

        if amount is not None and amount > 0:
            matches.append((priority, m.span(), amount))

    if not matches:
        return None, None, False

    # Pilih kandidat dengan prioritas tertinggi; jika seri, ambil yang pertama
    matches.sort(key=lambda item: (-item[0], item[1][0]))
    top_priority = matches[0][0]
    same_priority_distinct = {item[2] for item in matches if item[0] == top_priority}
    multiple = len(same_priority_distinct) > 1
    return matches[0][2], matches[0][1], multiple


def _match_entity(
    text_lower: str,
    options: list[EntityOption],
) -> tuple[EntityOption | None, tuple[int, int] | None, bool]:
    """Cocokkan entity (account/category) berdasarkan name & aliases dengan batas kata.

    Returns:
        (matched_option, span, is_ambiguous)
    """
    # Kumpulkan pasangan (phrase, option), urutkan dari frasa terpanjang agar lebih spesifik
    candidates: list[tuple[str, EntityOption]] = []
    for opt in options:
        phrases = [opt.name, *opt.aliases]
        for p in phrases:
            cleaned = p.strip().lower()
            if cleaned:
                candidates.append((cleaned, opt))

    candidates.sort(key=lambda item: -len(item[0]))

    hits: dict[uuid.UUID, tuple[int, tuple[int, int], EntityOption]] = {}
    for phrase, opt in candidates:
        pattern = re.compile(rf"(?<![a-z0-9]){re.escape(phrase)}(?![a-z0-9])")
        match = pattern.search(text_lower)
        if match:
            prev = hits.get(opt.id)
            if prev is None or len(phrase) > prev[0]:
                hits[opt.id] = (len(phrase), match.span(), opt)

    if not hits:
        return None, None, False

    ranked = sorted(hits.values(), key=lambda item: (-item[0], item[1][0]))
    if len(ranked) > 1 and ranked[0][0] == ranked[1][0]:
        # Dua entity berbeda cocok dengan panjang frasa sama -> ambigu
        return None, None, True

    return ranked[0][2], ranked[0][1], False


def _detect_tx_type(text_lower: str, matched_category: EntityOption | None) -> TxType:
    if matched_category is not None and matched_category.kind in ("expense", "income", "transfer"):
        return matched_category.kind  # type: ignore[return-value]

    for kw in _TRANSFER_KEYWORDS:
        if re.search(rf"(?<![a-z0-9]){re.escape(kw)}(?![a-z0-9])", text_lower):
            return "transfer"

    for kw in _INCOME_KEYWORDS:
        if re.search(rf"(?<![a-z0-9]){re.escape(kw)}(?![a-z0-9])", text_lower):
            return "income"

    return "expense"


def _extract_merchant_note(raw_text: str, consumed_spans: list[tuple[int, int]]) -> str | None:
    if not raw_text:
        return None

    chars = list(raw_text)
    for start, end in consumed_spans:
        for idx in range(max(0, start), min(len(chars), end)):
            chars[idx] = " "

    remainder = "".join(chars)
    tokens = [tok.strip(" ,.-;:/") for tok in remainder.split()]
    cleaned_tokens = [tok for tok in tokens if tok and tok.lower() not in _FILLER_WORDS]
    if not cleaned_tokens:
        return None
    return " ".join(cleaned_tokens)


def parse_transaction_text(
    raw_text: str,
    accounts: list[EntityOption],
    categories: list[EntityOption],
) -> ParseResult:
    """Parse teks bebas transaksi Indonesia (mis. 'makan siang 35k gopay')."""
    text = (raw_text or "").strip()
    text_lower = text.lower()
    review_reasons: list[str] = []
    consumed_spans: list[tuple[int, int]] = []

    amount, amount_span, multi_amount = extract_amount(text)
    if amount is None:
        return ParseResult(
            amount=None,
            tx_type="expense",
            account_id=None,
            account_name=None,
            category_id=None,
            category_name=None,
            merchant=None,
            note=text or None,
            needs_review=True,
            review_reasons=["missing_amount"],
            parse_status="failed",
            parse_confidence=Decimal("0.00"),
            parse_notes="Nominal tidak ditemukan pada teks input.",
        )

    if amount_span is not None:
        consumed_spans.append(amount_span)
    if multi_amount:
        review_reasons.append("ambiguous_amount")

    account, acc_span, acc_ambiguous = _match_entity(text_lower, accounts)
    if acc_ambiguous:
        review_reasons.append("ambiguous_account")
    elif account is None:
        review_reasons.append("missing_account")
    elif acc_span is not None:
        consumed_spans.append(acc_span)

    category, cat_span, cat_ambiguous = _match_entity(text_lower, categories)
    if cat_ambiguous:
        review_reasons.append("ambiguous_category")
    elif category is None:
        review_reasons.append("missing_category")
    elif cat_span is not None:
        consumed_spans.append(cat_span)

    tx_type = _detect_tx_type(text_lower, category)
    merchant = _extract_merchant_note(text, consumed_spans)

    needs_review = len(review_reasons) > 0
    if not needs_review:
        confidence = Decimal("0.95")
        parse_status: Literal["parsed", "needs_review", "failed"] = "parsed"
    elif len(review_reasons) == 1:
        confidence = Decimal("0.65")
        parse_status = "needs_review"
    else:
        confidence = Decimal("0.40")
        parse_status = "needs_review"

    return ParseResult(
        amount=amount,
        tx_type=tx_type,
        account_id=account.id if account else None,
        account_name=account.name if account else None,
        category_id=category.id if category else None,
        category_name=category.name if category else None,
        merchant=merchant,
        note=text,
        needs_review=needs_review,
        review_reasons=review_reasons,
        parse_status=parse_status,
        parse_confidence=confidence,
        parse_notes=", ".join(review_reasons) if review_reasons else "ok",
    )
