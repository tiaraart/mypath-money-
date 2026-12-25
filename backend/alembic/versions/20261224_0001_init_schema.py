"""init schema for myPath money

Revision ID: 20261224_0001
Revises:
Create Date: 2026-12-24
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "20261224_0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

StringListType = sa.JSON().with_variant(postgresql.ARRAY(sa.Text()), "postgresql")
JsonPayloadType = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    op.create_table(
        "accounts",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("name", sa.Text(), nullable=False, unique=True),
        sa.Column("account_type", sa.Text(), nullable=False, server_default="bank"),
        sa.Column("currency", sa.String(length=3), nullable=False, server_default="IDR"),
        sa.Column("initial_balance", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("aliases", StringListType, nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "account_type IN ('cash', 'bank', 'ewallet', 'credit_card', 'other')",
            name="chk_accounts_type",
        ),
    )

    op.create_table(
        "categories",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("name", sa.Text(), nullable=False, unique=True),
        sa.Column("kind", sa.Text(), nullable=False, server_default="expense"),
        sa.Column("color", sa.Text(), nullable=True),
        sa.Column("icon", sa.Text(), nullable=True),
        sa.Column("aliases", StringListType, nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("kind IN ('expense', 'income', 'transfer')", name="chk_categories_kind"),
    )

    op.create_table(
        "monthly_budgets",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("label", sa.Text(), nullable=False, unique=True),
        sa.Column("period_start", sa.Date(), nullable=False),
        sa.Column("period_end", sa.Date(), nullable=False),
        sa.Column("total_limit", sa.BigInteger(), nullable=False),
        sa.Column("warning_threshold_pct", sa.SmallInteger(), nullable=False, server_default="75"),
        sa.Column("hard_alert_threshold_pct", sa.SmallInteger(), nullable=False, server_default="90"),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("period_start", "period_end", name="uq_monthly_budgets_period"),
        sa.CheckConstraint("period_start <= period_end", name="chk_monthly_budgets_period_order"),
        sa.CheckConstraint("total_limit >= 0", name="chk_monthly_budgets_total_limit"),
        sa.CheckConstraint("warning_threshold_pct BETWEEN 1 AND 100", name="chk_monthly_budgets_warning_pct"),
        sa.CheckConstraint("hard_alert_threshold_pct BETWEEN 1 AND 100", name="chk_monthly_budgets_hard_alert_pct"),
        sa.CheckConstraint(
            "warning_threshold_pct <= hard_alert_threshold_pct",
            name="chk_monthly_budgets_threshold_order",
        ),
    )
    op.create_index("idx_monthly_budgets_period", "monthly_budgets", ["period_start", "period_end"])

    op.create_table(
        "budget_allocations",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "monthly_budget_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("monthly_budgets.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "category_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("categories.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("allocated_amount", sa.BigInteger(), nullable=False),
        sa.Column("warning_threshold_pct", sa.SmallInteger(), nullable=True),
        sa.Column("hard_alert_threshold_pct", sa.SmallInteger(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("monthly_budget_id", "category_id", name="uq_budget_allocation_cycle_cat"),
        sa.CheckConstraint("allocated_amount >= 0", name="chk_budget_allocations_amount"),
        sa.CheckConstraint(
            "warning_threshold_pct IS NULL OR (warning_threshold_pct BETWEEN 1 AND 100)",
            name="chk_budget_allocations_warning_pct",
        ),
        sa.CheckConstraint(
            "hard_alert_threshold_pct IS NULL OR (hard_alert_threshold_pct BETWEEN 1 AND 100)",
            name="chk_budget_allocations_hard_alert_pct",
        ),
        sa.CheckConstraint(
            "warning_threshold_pct IS NULL OR hard_alert_threshold_pct IS NULL "
            "OR warning_threshold_pct <= hard_alert_threshold_pct",
            name="chk_budget_allocations_threshold_order",
        ),
    )
    op.create_index("idx_budget_allocations_budget_id", "budget_allocations", ["monthly_budget_id"])

    op.create_table(
        "raw_inputs",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("idempotency_key", sa.Text(), nullable=False, unique=True),
        sa.Column("source", sa.Text(), nullable=False, server_default="ios_shortcut"),
        sa.Column("raw_text", sa.Text(), nullable=True),
        sa.Column("raw_payload", JsonPayloadType, nullable=False),
        sa.Column("parse_status", sa.Text(), nullable=False),
        sa.Column("parse_confidence", sa.Numeric(3, 2), nullable=True),
        sa.Column("parse_notes", sa.Text(), nullable=True),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("source IN ('ios_shortcut', 'web', 'api')", name="chk_raw_inputs_source"),
        sa.CheckConstraint(
            "parse_status IN ('parsed', 'needs_review', 'failed')",
            name="chk_raw_inputs_parse_status",
        ),
        sa.CheckConstraint(
            "parse_confidence IS NULL OR (parse_confidence >= 0 AND parse_confidence <= 1)",
            name="chk_raw_inputs_confidence",
        ),
    )
    op.create_index("idx_raw_inputs_received_at", "raw_inputs", ["received_at"])

    op.create_table(
        "transactions",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "raw_input_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("raw_inputs.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("idempotency_key", sa.Text(), nullable=True),
        sa.Column(
            "account_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("accounts.id", ondelete="RESTRICT"),
            nullable=True,
        ),
        sa.Column(
            "category_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("categories.id", ondelete="RESTRICT"),
            nullable=True,
        ),
        sa.Column("tx_type", sa.Text(), nullable=False, server_default="expense"),
        sa.Column("amount", sa.BigInteger(), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False, server_default="IDR"),
        sa.Column("merchant", sa.Text(), nullable=True),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("needs_review", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("review_reasons", StringListType, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("tx_type IN ('expense', 'income', 'transfer')", name="chk_transactions_type"),
        sa.CheckConstraint("amount > 0", name="chk_transactions_amount_positive"),
    )
    op.create_index(
        "uq_transactions_idempotency_key",
        "transactions",
        ["idempotency_key"],
        unique=True,
        postgresql_where=sa.text("idempotency_key IS NOT NULL"),
        sqlite_where=sa.text("idempotency_key IS NOT NULL"),
    )
    op.create_index(
        "idx_transactions_active_occurred",
        "transactions",
        ["occurred_at"],
        postgresql_where=sa.text("deleted_at IS NULL"),
        sqlite_where=sa.text("deleted_at IS NULL"),
    )
    op.create_index(
        "idx_transactions_needs_review_inbox",
        "transactions",
        ["occurred_at"],
        postgresql_where=sa.text("deleted_at IS NULL AND needs_review = true"),
        sqlite_where=sa.text("deleted_at IS NULL AND needs_review = 1"),
    )
    op.create_index(
        "idx_transactions_category_occurred",
        "transactions",
        ["category_id", "occurred_at"],
        postgresql_where=sa.text("deleted_at IS NULL"),
        sqlite_where=sa.text("deleted_at IS NULL"),
    )
    op.create_index(
        "idx_transactions_account_occurred",
        "transactions",
        ["account_id", "occurred_at"],
        postgresql_where=sa.text("deleted_at IS NULL"),
        sqlite_where=sa.text("deleted_at IS NULL"),
    )


def downgrade() -> None:
    op.drop_index("idx_transactions_account_occurred", table_name="transactions")
    op.drop_index("idx_transactions_category_occurred", table_name="transactions")
    op.drop_index("idx_transactions_needs_review_inbox", table_name="transactions")
    op.drop_index("idx_transactions_active_occurred", table_name="transactions")
    op.drop_index("uq_transactions_idempotency_key", table_name="transactions")
    op.drop_table("transactions")

    op.drop_index("idx_raw_inputs_received_at", table_name="raw_inputs")
    op.drop_table("raw_inputs")

    op.drop_index("idx_budget_allocations_budget_id", table_name="budget_allocations")
    op.drop_table("budget_allocations")

    op.drop_index("idx_monthly_budgets_period", table_name="monthly_budgets")
    op.drop_table("monthly_budgets")

    op.drop_table("categories")
    op.drop_table("accounts")
