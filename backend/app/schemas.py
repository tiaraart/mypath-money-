from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


TxType = Literal["expense", "income", "transfer"]
InputSource = Literal["ios_shortcut", "web", "api"]
ThresholdStatus = Literal["ok", "warning", "hard_alert", "overshoot"]


# ---------- Master Data Schemas ----------


class AccountCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    account_type: Literal["cash", "bank", "ewallet", "credit_card", "other"] = "bank"
    currency: str = Field(default="IDR", min_length=3, max_length=3)
    initial_balance: int = 0
    aliases: list[str] = Field(default_factory=list)


class AccountRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    account_type: str
    currency: str
    initial_balance: int
    aliases: list[str]
    is_active: bool


class CategoryCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    kind: TxType = "expense"
    color: str | None = None
    icon: str | None = None
    aliases: list[str] = Field(default_factory=list)


class CategoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    kind: str
    color: str | None
    icon: str | None
    aliases: list[str]
    is_active: bool


class BudgetAllocationInput(BaseModel):
    category_id: uuid.UUID
    allocated_amount: int = Field(ge=0)
    warning_threshold_pct: int | None = Field(default=None, ge=1, le=100)
    hard_alert_threshold_pct: int | None = Field(default=None, ge=1, le=100)

    @model_validator(mode="after")
    def validate_thresholds(self) -> BudgetAllocationInput:
        if (
            self.warning_threshold_pct is not None
            and self.hard_alert_threshold_pct is not None
            and self.warning_threshold_pct > self.hard_alert_threshold_pct
        ):
            raise ValueError("warning_threshold_pct must be <= hard_alert_threshold_pct")
        return self


class BudgetAllocationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    category_id: uuid.UUID
    allocated_amount: int
    warning_threshold_pct: int | None
    hard_alert_threshold_pct: int | None


class MonthlyBudgetCreate(BaseModel):
    label: str = Field(min_length=1, max_length=100)
    period_start: date
    period_end: date
    total_limit: int = Field(ge=0)
    warning_threshold_pct: int = Field(default=75, ge=1, le=100)
    hard_alert_threshold_pct: int = Field(default=90, ge=1, le=100)
    notes: str | None = None
    allocations: list[BudgetAllocationInput] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_budget(self) -> MonthlyBudgetCreate:
        if self.period_start > self.period_end:
            raise ValueError("period_start must be <= period_end")
        if self.warning_threshold_pct > self.hard_alert_threshold_pct:
            raise ValueError("warning_threshold_pct must be <= hard_alert_threshold_pct")
        return self


class MonthlyBudgetRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    label: str
    period_start: date
    period_end: date
    total_limit: int
    warning_threshold_pct: int
    hard_alert_threshold_pct: int
    notes: str | None
    allocations: list[BudgetAllocationRead] = Field(default_factory=list)


# ---------- Budget Impact & Summary Schemas ----------


class BudgetBucketStatus(BaseModel):
    limit: int
    spent: int
    remaining: int
    utilization_pct: float
    warning_threshold_pct: int
    hard_alert_threshold_pct: int
    status: ThresholdStatus


class CategoryBudgetSummary(BudgetBucketStatus):
    category_id: uuid.UUID
    category_name: str
    color: str | None = None
    icon: str | None = None


class BudgetImpactDetail(BaseModel):
    before_spent: int
    after_spent: int
    limit: int
    remaining_after: int
    utilization_pct_after: float
    warning_threshold_pct: int
    hard_alert_threshold_pct: int
    status_before: ThresholdStatus
    status_after: ThresholdStatus
    threshold_crossed: bool


class BudgetImpactResponse(BaseModel):
    budget_id: uuid.UUID | None = None
    budget_label: str | None = None
    overall: BudgetImpactDetail | None = None
    category: BudgetImpactDetail | None = None
    category_name: str | None = None
    safe_daily_spend_after: int | None = None
    remaining_days: int | None = None


class SummaryResponse(BaseModel):
    as_of: date
    timezone: str
    budget_id: uuid.UUID | None = None
    budget_label: str | None = None
    period_start: date | None = None
    period_end: date | None = None
    total_days: int = 0
    elapsed_days: int = 0
    remaining_days: int = 0
    total_income: int = 0
    total_expense: int = 0
    unallocated_expense: int = 0
    daily_burn_rate: int = 0
    safe_daily_spend: int = 0
    projected_spend: int = 0
    needs_review_count: int = 0
    overall: BudgetBucketStatus | None = None
    categories: list[CategoryBudgetSummary] = Field(default_factory=list)


# ---------- Transaction Ingestion & CRUD Schemas ----------


class TransactionIngestRequest(BaseModel):
    """Payload utama dari iPhone Shortcuts (teks bebas) atau form web."""

    raw_text: str | None = Field(default=None, max_length=500)
    source: InputSource = "ios_shortcut"
    dry_run: bool = False
    occurred_at: datetime | None = None

    # Field eksplisit opsional (berguna untuk form Web Dashboard)
    amount: int | None = Field(default=None, gt=0)
    tx_type: TxType | None = None
    account_id: uuid.UUID | None = None
    category_id: uuid.UUID | None = None
    merchant: str | None = Field(default=None, max_length=200)
    note: str | None = Field(default=None, max_length=500)
    metadata: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def require_raw_text_or_amount(self) -> TransactionIngestRequest:
        if not (self.raw_text and self.raw_text.strip()) and self.amount is None:
            raise ValueError("Either raw_text or amount must be provided")
        return self


class TransactionRead(BaseModel):
    id: uuid.UUID
    raw_input_id: uuid.UUID | None = None
    idempotency_key: str | None = None
    account_id: uuid.UUID | None = None
    account_name: str | None = None
    category_id: uuid.UUID | None = None
    category_name: str | None = None
    tx_type: TxType
    amount: int
    currency: str
    merchant: str | None = None
    note: str | None = None
    raw_text: str | None = None
    occurred_at: datetime
    needs_review: bool
    review_reasons: list[str]
    created_at: datetime
    updated_at: datetime
    deleted_at: datetime | None = None


class ParsedPreview(BaseModel):
    amount: int | None
    tx_type: TxType
    account_id: uuid.UUID | None = None
    account_name: str | None = None
    category_id: uuid.UUID | None = None
    category_name: str | None = None
    merchant: str | None = None
    note: str | None = None
    needs_review: bool
    review_reasons: list[str]
    parse_status: Literal["parsed", "needs_review", "failed"]
    parse_confidence: Decimal


class TransactionIngestResponse(BaseModel):
    dry_run: bool = False
    idempotent_replay: bool = False
    transaction: TransactionRead | None = None
    parsed: ParsedPreview
    budget_impact: BudgetImpactResponse | None = None


class TransactionListResponse(BaseModel):
    total: int
    limit: int
    offset: int
    items: list[TransactionRead]


class TransactionPatchRequest(BaseModel):
    account_id: uuid.UUID | None = None
    category_id: uuid.UUID | None = None
    tx_type: TxType | None = None
    amount: int | None = Field(default=None, gt=0)
    merchant: str | None = Field(default=None, max_length=200)
    note: str | None = Field(default=None, max_length=500)
    occurred_at: datetime | None = None
    needs_review: bool | None = None
    review_reasons: list[str] | None = None


class TransactionDeleteResponse(BaseModel):
    id: uuid.UUID
    deleted_at: datetime
    soft_deleted: bool = True
