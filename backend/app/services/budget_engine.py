from __future__ import annotations

import uuid
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.models import BudgetAllocation, Category, MonthlyBudget, Transaction
from app.schemas import (
    BudgetBucketStatus,
    BudgetImpactDetail,
    BudgetImpactResponse,
    CategoryBudgetSummary,
    SummaryResponse,
    ThresholdStatus,
)

_STATUS_SEVERITY: dict[ThresholdStatus, int] = {
    "ok": 0,
    "warning": 1,
    "hard_alert": 2,
    "overshoot": 3,
}


# ---------- Pure Budget Math Functions (Easy to Unit Test) ----------


def classify_threshold(
    spent: int,
    limit: int,
    warning_pct: int = 75,
    hard_alert_pct: int = 90,
) -> tuple[float, ThresholdStatus]:
    """Hitung persentase pemakaian & status threshold (ok / warning / hard_alert / overshoot)."""
    if limit <= 0:
        if spent > 0:
            return 100.0, "overshoot"
        return 0.0, "ok"

    utilization_pct = round((spent / limit) * 100.0, 2)
    if spent > limit:
        return utilization_pct, "overshoot"
    if spent * 100 >= hard_alert_pct * limit:
        return utilization_pct, "hard_alert"
    if spent * 100 >= warning_pct * limit:
        return utilization_pct, "warning"
    return utilization_pct, "ok"


def calculate_cycle_days(period_start: date, period_end: date, as_of: date) -> tuple[int, int, int]:
    """Hitung (total_days, elapsed_days, remaining_days) untuk siklus tanggal custom."""
    total_days = max(1, (period_end - period_start).days + 1)

    if as_of < period_start:
        elapsed_days = 0
        remaining_days = total_days
    elif as_of > period_end:
        elapsed_days = total_days
        remaining_days = 0
    else:
        elapsed_days = (as_of - period_start).days + 1
        remaining_days = (period_end - as_of).days + 1  # inklusif hari ini

    return total_days, elapsed_days, remaining_days


def calculate_safe_daily_spend(limit: int, spent: int, remaining_days: int) -> int:
    """Batas aman belanja harian untuk sisa siklus (floor integer IDR, min 0)."""
    remaining = limit - spent
    if remaining <= 0 or remaining_days <= 0:
        return 0
    return remaining // remaining_days


def calculate_burn_rate(spent: int, elapsed_days: int, total_days: int) -> tuple[int, int]:
    """Hitung (daily_burn_rate, projected_spend) berbasis rata-rata harian."""
    if elapsed_days <= 0 or spent <= 0:
        return 0, 0
    daily_burn = spent // elapsed_days
    projected = daily_burn * total_days
    return daily_burn, projected


def evaluate_bucket_impact(
    before_spent: int,
    delta: int,
    limit: int,
    warning_pct: int,
    hard_alert_pct: int,
) -> BudgetImpactDetail:
    """Evaluasi dampak penambahan pengeluaran (delta) terhadap suatu budget bucket."""
    after_spent = before_spent + delta
    _, status_before = classify_threshold(before_spent, limit, warning_pct, hard_alert_pct)
    util_after, status_after = classify_threshold(after_spent, limit, warning_pct, hard_alert_pct)
    crossed = _STATUS_SEVERITY[status_after] > _STATUS_SEVERITY[status_before]
    return BudgetImpactDetail(
        before_spent=before_spent,
        after_spent=after_spent,
        limit=limit,
        remaining_after=limit - after_spent,
        utilization_pct_after=util_after,
        warning_threshold_pct=warning_pct,
        hard_alert_threshold_pct=hard_alert_pct,
        status_before=status_before,
        status_after=status_after,
        threshold_crossed=crossed,
    )


# ---------- Timezone & Period Helpers ----------


def to_local_date(dt: datetime, tz_name: str) -> date:
    tz = ZoneInfo(tz_name)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(tz).date()


def period_utc_bounds(period_start: date, period_end: date, tz_name: str) -> tuple[datetime, datetime]:
    """Konversi [period_start, period_end] lokal menjadi [start_utc, end_exclusive_utc)."""
    tz = ZoneInfo(tz_name)
    start_local = datetime.combine(period_start, time.min, tzinfo=tz)
    end_exclusive_local = datetime.combine(period_end + timedelta(days=1), time.min, tzinfo=tz)
    return start_local.astimezone(timezone.utc), end_exclusive_local.astimezone(timezone.utc)


# ---------- DB-Backed Budget Queries ----------


def find_active_budget(
    db: Session,
    as_of_date: date,
    budget_id: uuid.UUID | None = None,
) -> MonthlyBudget | None:
    stmt = select(MonthlyBudget).options(
        selectinload(MonthlyBudget.allocations).selectinload(BudgetAllocation.category)
    )
    if budget_id is not None:
        return db.scalar(stmt.where(MonthlyBudget.id == budget_id))

    active = db.scalar(
        stmt.where(
            MonthlyBudget.period_start <= as_of_date,
            MonthlyBudget.period_end >= as_of_date,
        ).order_by(MonthlyBudget.period_start.desc())
    )
    if active is not None:
        return active

    return db.scalar(stmt.order_by(MonthlyBudget.period_end.desc()))


def _sum_period_expenses(
    db: Session,
    start_utc: datetime,
    end_exclusive_utc: datetime,
    exclude_tx_id: uuid.UUID | None = None,
) -> tuple[int, dict[uuid.UUID | None, int]]:
    """Return (total_expense, {category_id: spent}) untuk transaksi aktif di periode."""
    conditions = [
        Transaction.deleted_at.is_(None),
        Transaction.tx_type == "expense",
        Transaction.occurred_at >= start_utc,
        Transaction.occurred_at < end_exclusive_utc,
    ]
    if exclude_tx_id is not None:
        conditions.append(Transaction.id != exclude_tx_id)

    rows = db.execute(
        select(Transaction.category_id, func.coalesce(func.sum(Transaction.amount), 0))
        .where(*conditions)
        .group_by(Transaction.category_id)
    ).all()

    by_category: dict[uuid.UUID | None, int] = {}
    total = 0
    for cat_id, amount_sum in rows:
        amt = int(amount_sum or 0)
        by_category[cat_id] = amt
        total += amt
    return total, by_category


def compute_budget_impact(
    db: Session,
    *,
    amount: int,
    tx_type: str,
    category_id: uuid.UUID | None,
    occurred_at: datetime,
    tz_name: str,
    exclude_tx_id: uuid.UUID | None = None,
) -> BudgetImpactResponse | None:
    """Hitung dampak transaksi terhadap budget siklus aktif (untuk normal POST & dry_run)."""
    if tx_type != "expense":
        return None

    local_dt = to_local_date(occurred_at, tz_name)
    budget = find_active_budget(db, local_dt)
    if budget is None:
        return None

    start_utc, end_utc = period_utc_bounds(budget.period_start, budget.period_end, tz_name)
    before_total, by_cat = _sum_period_expenses(db, start_utc, end_utc, exclude_tx_id=exclude_tx_id)

    overall_impact = evaluate_bucket_impact(
        before_spent=before_total,
        delta=amount,
        limit=budget.total_limit,
        warning_pct=budget.warning_threshold_pct,
        hard_alert_pct=budget.hard_alert_threshold_pct,
    )

    cat_impact: BudgetImpactDetail | None = None
    cat_name: str | None = None
    if category_id is not None:
        alloc = next((a for a in budget.allocations if a.category_id == category_id), None)
        if alloc is not None:
            warn_pct = (
                alloc.warning_threshold_pct
                if alloc.warning_threshold_pct is not None
                else budget.warning_threshold_pct
            )
            hard_pct = (
                alloc.hard_alert_threshold_pct
                if alloc.hard_alert_threshold_pct is not None
                else budget.hard_alert_threshold_pct
            )
            cat_impact = evaluate_bucket_impact(
                before_spent=by_cat.get(category_id, 0),
                delta=amount,
                limit=alloc.allocated_amount,
                warning_pct=warn_pct,
                hard_alert_pct=hard_pct,
            )
            cat_name = alloc.category.name if alloc.category else None

    _, _, remaining_days = calculate_cycle_days(budget.period_start, budget.period_end, local_dt)
    safe_daily_after = calculate_safe_daily_spend(
        limit=budget.total_limit,
        spent=overall_impact.after_spent,
        remaining_days=remaining_days,
    )

    return BudgetImpactResponse(
        budget_id=budget.id,
        budget_label=budget.label,
        overall=overall_impact,
        category=cat_impact,
        category_name=cat_name,
        safe_daily_spend_after=safe_daily_after,
        remaining_days=remaining_days,
    )


def compute_summary(
    db: Session,
    *,
    as_of: date | None = None,
    budget_id: uuid.UUID | None = None,
    tz_name: str = "Asia/Jakarta",
) -> SummaryResponse:
    """Hitung ringkasan bulanan lengkap: burn rate, safe_daily_spend, progress per pos, & inbox count."""
    tz = ZoneInfo(tz_name)
    today_local = as_of or datetime.now(tz).date()

    needs_review_count = int(
        db.scalar(
            select(func.count(Transaction.id)).where(
                Transaction.deleted_at.is_(None),
                Transaction.needs_review.is_(True),
            )
        )
        or 0
    )

    budget = find_active_budget(db, today_local, budget_id=budget_id)
    if budget is None:
        return SummaryResponse(
            as_of=today_local,
            timezone=tz_name,
            needs_review_count=needs_review_count,
        )

    start_utc, end_utc = period_utc_bounds(budget.period_start, budget.period_end, tz_name)
    total_expense, expense_by_cat = _sum_period_expenses(db, start_utc, end_utc)

    total_income = int(
        db.scalar(
            select(func.coalesce(func.sum(Transaction.amount), 0)).where(
                Transaction.deleted_at.is_(None),
                Transaction.tx_type == "income",
                Transaction.occurred_at >= start_utc,
                Transaction.occurred_at < end_utc,
            )
        )
        or 0
    )

    total_days, elapsed_days, remaining_days = calculate_cycle_days(
        budget.period_start, budget.period_end, today_local
    )
    daily_burn_rate, projected_spend = calculate_burn_rate(total_expense, elapsed_days, total_days)
    safe_daily_spend = calculate_safe_daily_spend(budget.total_limit, total_expense, remaining_days)

    overall_util, overall_status = classify_threshold(
        spent=total_expense,
        limit=budget.total_limit,
        warning_pct=budget.warning_threshold_pct,
        hard_alert_pct=budget.hard_alert_threshold_pct,
    )
    overall = BudgetBucketStatus(
        limit=budget.total_limit,
        spent=total_expense,
        remaining=budget.total_limit - total_expense,
        utilization_pct=overall_util,
        warning_threshold_pct=budget.warning_threshold_pct,
        hard_alert_threshold_pct=budget.hard_alert_threshold_pct,
        status=overall_status,
    )

    allocated_cat_ids: set[uuid.UUID] = set()
    category_summaries: list[CategoryBudgetSummary] = []

    # Urutkan alokasi berdasarkan nama kategori agar tampilan stabil
    sorted_allocs = sorted(
        budget.allocations,
        key=lambda a: (a.category.name.lower() if a.category else ""),
    )
    for alloc in sorted_allocs:
        allocated_cat_ids.add(alloc.category_id)
        cat_spent = expense_by_cat.get(alloc.category_id, 0)
        warn_pct = (
            alloc.warning_threshold_pct
            if alloc.warning_threshold_pct is not None
            else budget.warning_threshold_pct
        )
        hard_pct = (
            alloc.hard_alert_threshold_pct
            if alloc.hard_alert_threshold_pct is not None
            else budget.hard_alert_threshold_pct
        )
        util_pct, status = classify_threshold(cat_spent, alloc.allocated_amount, warn_pct, hard_pct)
        cat: Category | None = alloc.category
        category_summaries.append(
            CategoryBudgetSummary(
                category_id=alloc.category_id,
                category_name=cat.name if cat else "Unknown",
                color=cat.color if cat else None,
                icon=cat.icon if cat else None,
                limit=alloc.allocated_amount,
                spent=cat_spent,
                remaining=alloc.allocated_amount - cat_spent,
                utilization_pct=util_pct,
                warning_threshold_pct=warn_pct,
                hard_alert_threshold_pct=hard_pct,
                status=status,
            )
        )

    unallocated_expense = sum(
        amt for cat_id, amt in expense_by_cat.items() if cat_id not in allocated_cat_ids
    )

    return SummaryResponse(
        as_of=today_local,
        timezone=tz_name,
        budget_id=budget.id,
        budget_label=budget.label,
        period_start=budget.period_start,
        period_end=budget.period_end,
        total_days=total_days,
        elapsed_days=elapsed_days,
        remaining_days=remaining_days,
        total_income=total_income,
        total_expense=total_expense,
        unallocated_expense=unallocated_expense,
        daily_burn_rate=daily_burn_rate,
        safe_daily_spend=safe_daily_spend,
        projected_spend=projected_spend,
        needs_review_count=needs_review_count,
        overall=overall,
        categories=category_summaries,
    )
