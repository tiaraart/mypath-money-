from __future__ import annotations

import os
from collections.abc import Generator
from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

# Set test env defaults before importing app modules
os.environ.setdefault("INGEST_TOKEN", "test-secret-token")
os.environ.setdefault("APP_TIMEZONE", "Asia/Jakarta")

from app.config import Settings, get_settings  # noqa: E402
from app.db import Base, get_db  # noqa: E402
from app.main import create_app  # noqa: E402
from app.models import Account, BudgetAllocation, Category, MonthlyBudget  # noqa: E402


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(
        bind=engine, autoflush=False, autocommit=False, expire_on_commit=False
    )
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture()
def client(db_session: Session) -> Generator[TestClient, None, None]:
    test_settings = Settings(
        database_url="sqlite:///:memory:",
        ingest_token="test-secret-token",
        app_timezone="Asia/Jakarta",
        cors_origins="http://localhost:5173",
    )
    app = create_app()

    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_settings] = lambda: test_settings

    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def auth_headers() -> dict[str, str]:
    return {"Authorization": "Bearer test-secret-token"}


@pytest.fixture()
def seeded_data(db_session: Session) -> dict[str, object]:
    """Seed accounts, categories, and a custom-cycle budget (25 Nov - 24 Des 2026)."""
    bca = Account(name="BCA", account_type="bank", aliases=["m-bca", "mbca"])
    gopay = Account(name="GoPay", account_type="ewallet", aliases=["gp"])
    cash = Account(name="Cash", account_type="cash", aliases=["tunai"])

    makan = Category(name="Makan", kind="expense", aliases=["makan siang", "kopi", "ngopi", "jajan"])
    transport = Category(name="Transport", kind="expense", aliases=["ojol", "gojek", "grab", "bensin"])
    gaji = Category(name="Gaji", kind="income", aliases=["salary"])

    db_session.add_all([bca, gopay, cash, makan, transport, gaji])
    db_session.flush()

    budget = MonthlyBudget(
        label="Siklus Des 2026 (25 Nov - 24 Des)",
        period_start=date(2026, 11, 25),
        period_end=date(2026, 12, 24),
        total_limit=3_000_000,
        warning_threshold_pct=70,  # custom warning threshold
        hard_alert_threshold_pct=90,  # custom hard_alert threshold
    )
    budget.allocations.append(
        BudgetAllocation(
            category_id=makan.id,
            allocated_amount=1_000_000,
            warning_threshold_pct=60,  # custom override per kategori
            hard_alert_threshold_pct=85,
        )
    )
    budget.allocations.append(
        BudgetAllocation(
            category_id=transport.id,
            allocated_amount=500_000,
        )
    )
    db_session.add(budget)
    db_session.commit()

    return {
        "accounts": {"bca": bca, "gopay": gopay, "cash": cash},
        "categories": {"makan": makan, "transport": transport, "gaji": gaji},
        "budget": budget,
    }
