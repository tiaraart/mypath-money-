from __future__ import annotations

import uuid
import pytest

from app.services.parser import EntityOption, extract_amount, parse_transaction_text


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("kopi 25k bca", 25_000),
        ("kopi 25K bca", 25_000),
        ("makan siang 35rb gopay", 35_000),
        ("parkir 5 ribu cash", 5_000),
        ("bensin 25.5k bca", 25_500),
        ("jajan 12,5rb gopay", 12_500),
        ("cicilan 1.5jt bca", 1_500_000),
        ("sewa kos 1,5 juta bca", 1_500_000),
        ("belanja Rp 150.000 bca", 150_000),
        ("makan Rp35000 gopay", 35_000),
        ("laptop 1.250.000 bca", 1_250_000),
        ("pulsa 50000 gopay", 50_000),
    ],
)
def test_extract_amount_indonesian_formats(text: str, expected: int) -> None:
    amount, span, multiple = extract_amount(text)
    assert amount == expected
    assert span is not None
    assert multiple is False


def test_extract_amount_missing_returns_none() -> None:
    amount, span, multiple = extract_amount("beli kopi di warung bca")
    assert amount is None
    assert span is None
    assert multiple is False


def test_parse_complete_free_text() -> None:
    accounts = [
        EntityOption(id=uuid.uuid4(), name="BCA", aliases=("m-bca",)),
        EntityOption(id=uuid.uuid4(), name="GoPay", aliases=("gp",)),
    ]
    categories = [
        EntityOption(id=uuid.uuid4(), name="Makan", aliases=("makan siang", "kopi"), kind="expense"),
        EntityOption(id=uuid.uuid4(), name="Transport", aliases=("gojek",), kind="expense"),
    ]

    result = parse_transaction_text("makan siang warteg 35rb gopay", accounts, categories)
    assert result.amount == 35_000
    assert result.tx_type == "expense"
    assert result.account_name == "GoPay"
    assert result.category_name == "Makan"
    assert result.merchant == "warteg"
    assert result.needs_review is False
    assert result.review_reasons == []
    assert result.parse_status == "parsed"


def test_parse_missing_account_and_category_triggers_needs_review() -> None:
    accounts = [EntityOption(id=uuid.uuid4(), name="BCA")]
    categories = [EntityOption(id=uuid.uuid4(), name="Makan", kind="expense")]

    result = parse_transaction_text("beli buku novel 85k", accounts, categories)
    assert result.amount == 85_000
    assert result.account_id is None
    assert result.category_id is None
    assert result.needs_review is True
    assert set(result.review_reasons) == {"missing_account", "missing_category"}
    assert result.parse_status == "needs_review"


def test_parse_ambiguous_account_triggers_needs_review() -> None:
    accounts = [
        EntityOption(id=uuid.uuid4(), name="BCA", aliases=("bank",)),
        EntityOption(id=uuid.uuid4(), name="Mandiri", aliases=("bank",)),
    ]
    categories = [EntityOption(id=uuid.uuid4(), name="Makan", aliases=("kopi",), kind="expense")]

    result = parse_transaction_text("kopi 25k bank", accounts, categories)
    assert result.amount == 25_000
    assert result.account_id is None
    assert result.category_name == "Makan"
    assert result.needs_review is True
    assert "ambiguous_account" in result.review_reasons


def test_parse_income_detection() -> None:
    accounts = [EntityOption(id=uuid.uuid4(), name="BCA")]
    categories = [EntityOption(id=uuid.uuid4(), name="Gaji", aliases=("salary",), kind="income")]

    result = parse_transaction_text("gaji bulanan 8,5jt bca", accounts, categories)
    assert result.amount == 8_500_000
    assert result.tx_type == "income"
    assert result.needs_review is False
