from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    JSON,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


# Cross-dialect column types: native PostgreSQL types in prod, JSON in SQLite unit tests.
StringListType = JSON().with_variant(ARRAY(Text()), "postgresql")
JsonPayloadType = JSON().with_variant(JSONB(), "postgresql")


class Account(Base):
    __tablename__ = "accounts"
    __table_args__ = (
        CheckConstraint(
            "account_type IN ('cash', 'bank', 'ewallet', 'credit_card', 'other')",
            name="chk_accounts_type",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    account_type: Mapped[str] = mapped_column(Text, nullable=False, default="bank")
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="IDR")
    initial_balance: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    aliases: Mapped[list[str]] = mapped_column(StringListType, nullable=False, default=list)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    transactions: Mapped[list[Transaction]] = relationship(back_populates="account")


class Category(Base):
    __tablename__ = "categories"
    __table_args__ = (
        CheckConstraint("kind IN ('expense', 'income', 'transfer')", name="chk_categories_kind"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    kind: Mapped[str] = mapped_column(Text, nullable=False, default="expense")
    color: Mapped[str | None] = mapped_column(Text, nullable=True)
    icon: Mapped[str | None] = mapped_column(Text, nullable=True)
    aliases: Mapped[list[str]] = mapped_column(StringListType, nullable=False, default=list)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    allocations: Mapped[list[BudgetAllocation]] = relationship(back_populates="category")
    transactions: Mapped[list[Transaction]] = relationship(back_populates="category")


class MonthlyBudget(Base):
    """Konfigurasi budget untuk satu siklus (mendukung siklus tanggal custom & threshold custom)."""

    __tablename__ = "monthly_budgets"
    __table_args__ = (
        UniqueConstraint("period_start", "period_end", name="uq_monthly_budgets_period"),
        CheckConstraint("period_start <= period_end", name="chk_monthly_budgets_period_order"),
        CheckConstraint("total_limit >= 0", name="chk_monthly_budgets_total_limit"),
        CheckConstraint(
            "warning_threshold_pct BETWEEN 1 AND 100",
            name="chk_monthly_budgets_warning_pct",
        ),
        CheckConstraint(
            "hard_alert_threshold_pct BETWEEN 1 AND 100",
            name="chk_monthly_budgets_hard_alert_pct",
        ),
        CheckConstraint(
            "warning_threshold_pct <= hard_alert_threshold_pct",
            name="chk_monthly_budgets_threshold_order",
        ),
        Index("idx_monthly_budgets_period", "period_start", "period_end"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    label: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    period_start: Mapped[date] = mapped_column(Date, nullable=False)
    period_end: Mapped[date] = mapped_column(Date, nullable=False)
    total_limit: Mapped[int] = mapped_column(BigInteger, nullable=False)
    warning_threshold_pct: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=75)
    hard_alert_threshold_pct: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=90)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    allocations: Mapped[list[BudgetAllocation]] = relationship(
        back_populates="monthly_budget",
        cascade="all, delete-orphan",
    )


class BudgetAllocation(Base):
    """Alokasi budget per kategori dalam satu siklus, dengan opsi override threshold per pos."""

    __tablename__ = "budget_allocations"
    __table_args__ = (
        UniqueConstraint("monthly_budget_id", "category_id", name="uq_budget_allocation_cycle_cat"),
        CheckConstraint("allocated_amount >= 0", name="chk_budget_allocations_amount"),
        CheckConstraint(
            "warning_threshold_pct IS NULL OR (warning_threshold_pct BETWEEN 1 AND 100)",
            name="chk_budget_allocations_warning_pct",
        ),
        CheckConstraint(
            "hard_alert_threshold_pct IS NULL OR (hard_alert_threshold_pct BETWEEN 1 AND 100)",
            name="chk_budget_allocations_hard_alert_pct",
        ),
        CheckConstraint(
            "warning_threshold_pct IS NULL OR hard_alert_threshold_pct IS NULL "
            "OR warning_threshold_pct <= hard_alert_threshold_pct",
            name="chk_budget_allocations_threshold_order",
        ),
        Index("idx_budget_allocations_budget_id", "monthly_budget_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    monthly_budget_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("monthly_budgets.id", ondelete="CASCADE"),
        nullable=False,
    )
    category_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("categories.id", ondelete="RESTRICT"),
        nullable=False,
    )
    allocated_amount: Mapped[int] = mapped_column(BigInteger, nullable=False)
    warning_threshold_pct: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    hard_alert_threshold_pct: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    monthly_budget: Mapped[MonthlyBudget] = relationship(back_populates="allocations")
    category: Mapped[Category] = relationship(back_populates="allocations")


class RawInput(Base):
    """Audit log mentah setiap request ingestion + idempotency guard."""

    __tablename__ = "raw_inputs"
    __table_args__ = (
        CheckConstraint("source IN ('ios_shortcut', 'web', 'api')", name="chk_raw_inputs_source"),
        CheckConstraint(
            "parse_status IN ('parsed', 'needs_review', 'failed')",
            name="chk_raw_inputs_parse_status",
        ),
        CheckConstraint(
            "parse_confidence IS NULL OR (parse_confidence >= 0 AND parse_confidence <= 1)",
            name="chk_raw_inputs_confidence",
        ),
        Index("idx_raw_inputs_received_at", "received_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    idempotency_key: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    source: Mapped[str] = mapped_column(Text, nullable=False, default="ios_shortcut")
    raw_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    raw_payload: Mapped[dict[str, Any]] = mapped_column(JsonPayloadType, nullable=False, default=dict)
    parse_status: Mapped[str] = mapped_column(Text, nullable=False)
    parse_confidence: Mapped[Decimal | None] = mapped_column(Numeric(3, 2), nullable=True)
    parse_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)

    transactions: Mapped[list[Transaction]] = relationship(back_populates="raw_input")


class Transaction(Base):
    """Entitas transaksi terstruktur yang dapat dikoreksi pengguna tanpa mengubah raw_inputs."""

    __tablename__ = "transactions"
    __table_args__ = (
        CheckConstraint("tx_type IN ('expense', 'income', 'transfer')", name="chk_transactions_type"),
        CheckConstraint("amount > 0", name="chk_transactions_amount_positive"),
        Index(
            "uq_transactions_idempotency_key",
            "idempotency_key",
            unique=True,
            postgresql_where=text("idempotency_key IS NOT NULL"),
            sqlite_where=text("idempotency_key IS NOT NULL"),
        ),
        Index(
            "idx_transactions_active_occurred",
            "occurred_at",
            postgresql_where=text("deleted_at IS NULL"),
            sqlite_where=text("deleted_at IS NULL"),
        ),
        Index(
            "idx_transactions_needs_review_inbox",
            "occurred_at",
            postgresql_where=text("deleted_at IS NULL AND needs_review = true"),
            sqlite_where=text("deleted_at IS NULL AND needs_review = 1"),
        ),
        Index(
            "idx_transactions_category_occurred",
            "category_id",
            "occurred_at",
            postgresql_where=text("deleted_at IS NULL"),
            sqlite_where=text("deleted_at IS NULL"),
        ),
        Index(
            "idx_transactions_account_occurred",
            "account_id",
            "occurred_at",
            postgresql_where=text("deleted_at IS NULL"),
            sqlite_where=text("deleted_at IS NULL"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    raw_input_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("raw_inputs.id", ondelete="SET NULL"),
        nullable=True,
    )
    idempotency_key: Mapped[str | None] = mapped_column(Text, nullable=True)
    account_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("accounts.id", ondelete="RESTRICT"),
        nullable=True,
    )
    category_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("categories.id", ondelete="RESTRICT"),
        nullable=True,
    )
    tx_type: Mapped[str] = mapped_column(Text, nullable=False, default="expense")
    amount: Mapped[int] = mapped_column(BigInteger, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="IDR")
    merchant: Mapped[str | None] = mapped_column(Text, nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    needs_review: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    review_reasons: Mapped[list[str]] = mapped_column(StringListType, nullable=False, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    raw_input: Mapped[RawInput | None] = relationship(back_populates="transactions")
    account: Mapped[Account | None] = relationship(back_populates="transactions")
    category: Mapped[Category | None] = relationship(back_populates="transactions")
