from __future__ import annotations

import uuid
from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.auth import require_ingest_token
from app.config import Settings, get_settings
from app.db import get_db
from app.schemas import SummaryResponse
from app.services.budget_engine import compute_summary

router = APIRouter(
    prefix="/v1/summary",
    tags=["summary"],
    dependencies=[Depends(require_ingest_token)],
)


@router.get("", response_model=SummaryResponse)
def get_summary(
    as_of: date | None = Query(default=None, description="Tanggal acuan lokal (YYYY-MM-DD)"),
    budget_id: uuid.UUID | None = Query(default=None, description="ID siklus budget spesifik"),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> SummaryResponse:
    return compute_summary(
        db,
        as_of=as_of,
        budget_id=budget_id,
        tz_name=settings.app_timezone,
    )
