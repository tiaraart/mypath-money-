from __future__ import annotations

import uuid

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import RawInput, Transaction


def test_auth_required_for_protected_endpoints(client: TestClient) -> None:
    assert client.get("/health").status_code == 200
    assert client.get("/v1/summary").status_code == 401
    assert client.post("/v1/transactions", json={"raw_text": "kopi 25k bca"}).status_code == 401
    assert (
        client.get("/v1/transactions", headers={"Authorization": "Bearer wrong-token"}).status_code
        == 401
    )


def test_idempotency_duplicate_returns_existing_without_duplicate_rows(
    client: TestClient,
    auth_headers: dict[str, str],
    db_session: Session,
    seeded_data: dict[str, object],
) -> None:
    headers = {**auth_headers, "Idempotency-Key": "ios-shortcut-20261215-001"}
    payload = {
        "raw_text": "makan siang 35k gopay",
        "source": "ios_shortcut",
        "occurred_at": "2026-12-15T12:00:00+07:00",
    }

    res1 = client.post("/v1/transactions", json=payload, headers=headers)
    assert res1.status_code == 201
    body1 = res1.json()
    assert body1["idempotent_replay"] is False
    assert body1["transaction"]["amount"] == 35_000
    assert body1["transaction"]["account_name"] == "GoPay"
    assert body1["transaction"]["category_name"] == "Makan"
    assert body1["transaction"]["needs_review"] is False

    # Kirim ulang dengan Idempotency-Key sama -> harus replay (200), bukan duplikasi
    res2 = client.post("/v1/transactions", json=payload, headers=headers)
    assert res2.status_code == 200
    body2 = res2.json()
    assert body2["idempotent_replay"] is True
    assert body2["transaction"]["id"] == body1["transaction"]["id"]

    tx_count = db_session.scalar(select(func.count(Transaction.id)))
    raw_count = db_session.scalar(select(func.count(RawInput.id)))
    assert tx_count == 1
    assert raw_count == 1


def test_dry_run_does_not_persist_or_consume_idempotency_key(
    client: TestClient,
    auth_headers: dict[str, str],
    db_session: Session,
    seeded_data: dict[str, object],
) -> None:
    headers = {**auth_headers, "Idempotency-Key": "dry-run-key-001"}
    payload = {
        "raw_text": "kopi kenangan 650k bca",
        "source": "ios_shortcut",
        "dry_run": True,
        "occurred_at": "2026-12-15T10:00:00+07:00",
    }

    sim = client.post("/v1/transactions", json=payload, headers=headers)
    assert sim.status_code == 200
    sim_body = sim.json()
    assert sim_body["dry_run"] is True
    assert sim_body["transaction"] is None
    assert sim_body["parsed"]["amount"] == 650_000
    # Kategori Makan punya override warning 60% dari limit 1jt -> 650k memicu warning
    assert sim_body["budget_impact"]["category"]["status_after"] == "warning"
    assert sim_body["budget_impact"]["category"]["threshold_crossed"] is True

    assert db_session.scalar(select(func.count(Transaction.id))) == 0
    assert db_session.scalar(select(func.count(RawInput.id))) == 0

    # Submit final dengan Idempotency-Key yang sama harus tetap berhasil 201
    payload["dry_run"] = False
    commit_res = client.post("/v1/transactions", json=payload, headers=headers)
    assert commit_res.status_code == 201
    assert db_session.scalar(select(func.count(Transaction.id))) == 1


def test_failed_amount_parse_returns_422_and_logs_raw_input(
    client: TestClient,
    auth_headers: dict[str, str],
    db_session: Session,
    seeded_data: dict[str, object],
) -> None:
    headers = {**auth_headers, "Idempotency-Key": "failed-parse-001"}
    res = client.post(
        "/v1/transactions",
        json={"raw_text": "beli kopi bca tanpa angka", "source": "ios_shortcut"},
        headers=headers,
    )
    assert res.status_code == 422
    assert db_session.scalar(select(func.count(Transaction.id))) == 0

    raw = db_session.scalar(select(RawInput).where(RawInput.idempotency_key == "failed-parse-001"))
    assert raw is not None
    assert raw.parse_status == "failed"


def test_needs_review_patch_auto_clears_and_preserves_raw_input(
    client: TestClient,
    auth_headers: dict[str, str],
    db_session: Session,
    seeded_data: dict[str, object],
) -> None:
    accounts = seeded_data["accounts"]
    categories = seeded_data["categories"]

    res = client.post(
        "/v1/transactions",
        json={
            "raw_text": "beli headset 150rb",
            "source": "ios_shortcut",
            "occurred_at": "2026-12-15T14:00:00+07:00",
        },
        headers={**auth_headers, "Idempotency-Key": "needs-review-001"},
    )
    assert res.status_code == 201
    tx = res.json()["transaction"]
    assert tx["needs_review"] is True
    assert set(tx["review_reasons"]) == {"missing_account", "missing_category"}

    # Cek muncul di Needs Review Inbox
    inbox = client.get("/v1/transactions?needs_review=true", headers=auth_headers)
    assert inbox.status_code == 200
    assert inbox.json()["total"] == 1

    # Koreksi kategori & akun via PATCH
    patch_res = client.patch(
        f"/v1/transactions/{tx['id']}",
        json={
            "account_id": str(accounts["bca"].id),
            "category_id": str(categories["makan"].id),
        },
        headers=auth_headers,
    )
    assert patch_res.status_code == 200
    patched = patch_res.json()
    assert patched["needs_review"] is False
    assert patched["review_reasons"] == []
    assert patched["account_name"] == "BCA"
    assert patched["category_name"] == "Makan"

    # Pastikan raw_inputs tidak berubah (pemisahan audit trail tetap terjaga)
    raw = db_session.scalar(select(RawInput).where(RawInput.idempotency_key == "needs-review-001"))
    assert raw is not None
    assert raw.raw_text == "beli headset 150rb"
    assert raw.parse_status == "needs_review"


def test_budget_thresholds_summary_and_soft_delete(
    client: TestClient,
    auth_headers: dict[str, str],
    db_session: Session,
    seeded_data: dict[str, object],
) -> None:
    # 1. Input 650k Makan -> kategori Makan (limit 1jt, warn 60%, hard 85%) masuk 'warning'
    r1 = client.post(
        "/v1/transactions",
        json={"raw_text": "makan 650k bca", "occurred_at": "2026-12-15T12:00:00+07:00"},
        headers={**auth_headers, "Idempotency-Key": "thr-1"},
    )
    assert r1.status_code == 201
    assert r1.json()["budget_impact"]["category"]["status_after"] == "warning"

    # 2. Tambah 250k Makan (total 900k = 90%) -> kategori Makan masuk 'hard_alert' (>= 85%)
    r2 = client.post(
        "/v1/transactions",
        json={"raw_text": "kopi 250k gopay", "occurred_at": "2026-12-15T15:00:00+07:00"},
        headers={**auth_headers, "Idempotency-Key": "thr-2"},
    )
    assert r2.status_code == 201
    assert r2.json()["budget_impact"]["category"]["status_after"] == "hard_alert"

    # 3. Tambah 200k Makan (total 1.1jt > 1jt) -> kategori Makan masuk 'overshoot'
    r3 = client.post(
        "/v1/transactions",
        json={"raw_text": "jajan 200k cash", "occurred_at": "2026-12-15T18:00:00+07:00"},
        headers={**auth_headers, "Idempotency-Key": "thr-3"},
    )
    assert r3.status_code == 201
    assert r3.json()["budget_impact"]["category"]["status_after"] == "overshoot"
    tx3_id = r3.json()["transaction"]["id"]

    # Cek GET /v1/summary pada as_of=2026-12-15 (sisa 10 hari sampai 24 Des)
    # Total limit 3.000.000, spent 1.100.000 -> remaining 1.900.000 -> safe_daily_spend = 190.000
    summary = client.get("/v1/summary?as_of=2026-12-15", headers=auth_headers)
    assert summary.status_code == 200
    s_body = summary.json()
    assert s_body["total_expense"] == 1_100_000
    assert s_body["remaining_days"] == 10
    assert s_body["safe_daily_spend"] == 190_000
    makan_cat = next(c for c in s_body["categories"] if c["category_name"] == "Makan")
    assert makan_cat["status"] == "overshoot"

    # 4. Soft-delete transaksi ke-3 (200k) -> harus keluar dari list & summary, tapi tetap ada di DB
    del_res = client.delete(f"/v1/transactions/{tx3_id}", headers=auth_headers)
    assert del_res.status_code == 200
    assert del_res.json()["soft_deleted"] is True

    summary_after = client.get("/v1/summary?as_of=2026-12-15", headers=auth_headers).json()
    assert summary_after["total_expense"] == 900_000
    assert summary_after["safe_daily_spend"] == 210_000  # (3.000.000 - 900.000) / 10
    makan_after = next(c for c in summary_after["categories"] if c["category_name"] == "Makan")
    assert makan_after["status"] == "hard_alert"

    # Pastikan baris di DB masih ada dengan deleted_at terisi
    db_tx3 = db_session.scalar(select(Transaction).where(Transaction.id == uuid.UUID(tx3_id)))
    assert db_tx3 is not None
    assert db_tx3.deleted_at is not None
    all_rows = db_session.scalars(select(Transaction)).all()
    assert len(all_rows) == 3
    assert sum(1 for row in all_rows if row.deleted_at is not None) == 1
