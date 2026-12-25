from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.auth import require_ingest_token
from app.db import get_db
from app.models import Account, BudgetAllocation, Category, MonthlyBudget
from app.schemas import (
    AccountCreate,
    AccountRead,
    CategoryCreate,
    CategoryRead,
    MonthlyBudgetCreate,
    MonthlyBudgetRead,
)

router = APIRouter(
    prefix="/v1",
    tags=["master-data"],
    dependencies=[Depends(require_ingest_token)],
)


@router.get("/accounts", response_model=list[AccountRead])
def list_accounts(db: Session = Depends(get_db)) -> list[Account]:
    return list(db.scalars(select(Account).where(Account.is_active.is_(True)).order_by(Account.name)).all())


@router.post("/accounts", response_model=AccountRead, status_code=status.HTTP_201_CREATED)
def create_account(payload: AccountCreate, db: Session = Depends(get_db)) -> Account:
    account = Account(**payload.model_dump())
    db.add(account)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Account name already exists")
    db.refresh(account)
    return account


@router.get("/categories", response_model=list[CategoryRead])
def list_categories(db: Session = Depends(get_db)) -> list[Category]:
    return list(db.scalars(select(Category).where(Category.is_active.is_(True)).order_by(Category.name)).all())


@router.post("/categories", response_model=CategoryRead, status_code=status.HTTP_201_CREATED)
def create_category(payload: CategoryCreate, db: Session = Depends(get_db)) -> Category:
    category = Category(**payload.model_dump())
    db.add(category)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Category name already exists")
    db.refresh(category)
    return category


@router.get("/budgets", response_model=list[MonthlyBudgetRead])
def list_budgets(db: Session = Depends(get_db)) -> list[MonthlyBudget]:
    return list(
        db.scalars(
            select(MonthlyBudget)
            .options(selectinload(MonthlyBudget.allocations))
            .order_by(MonthlyBudget.period_start.desc())
        ).all()
    )


@router.post("/budgets", response_model=MonthlyBudgetRead, status_code=status.HTTP_201_CREATED)
def create_budget(payload: MonthlyBudgetCreate, db: Session = Depends(get_db)) -> MonthlyBudget:
    budget = MonthlyBudget(
        label=payload.label,
        period_start=payload.period_start,
        period_end=payload.period_end,
        total_limit=payload.total_limit,
        warning_threshold_pct=payload.warning_threshold_pct,
        hard_alert_threshold_pct=payload.hard_alert_threshold_pct,
        notes=payload.notes,
    )
    for alloc in payload.allocations:
        if db.get(Category, alloc.category_id) is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Category {alloc.category_id} not found",
            )
        budget.allocations.append(
            BudgetAllocation(
                category_id=alloc.category_id,
                allocated_amount=alloc.allocated_amount,
                warning_threshold_pct=alloc.warning_threshold_pct,
                hard_alert_threshold_pct=alloc.hard_alert_threshold_pct,
            )
        )

    db.add(budget)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Budget with the same label or period already exists",
        )

    saved = db.scalar(
        select(MonthlyBudget)
        .options(selectinload(MonthlyBudget.allocations))
        .where(MonthlyBudget.id == budget.id)
    )
    assert saved is not None
    return saved
