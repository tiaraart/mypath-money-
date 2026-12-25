from __future__ import annotations

from datetime import date
import pytest

from app.services.budget_engine import (
    calculate_burn_rate,
    calculate_cycle_days,
    calculate_safe_daily_spend,
    classify_threshold,
    evaluate_bucket_impact,
)


@pytest.mark.parametrize(
    ("spent", "limit", "warn", "hard", "expected_status"),
    [
        (500_000, 1_000_000, 70, 90, "ok"),
        (699_999, 1_000_000, 70, 90, "ok"),
        (700_000, 1_000_000, 70, 90, "warning"),
        (899_999, 1_000_000, 70, 90, "warning"),
        (900_000, 1_000_000, 70, 90, "hard_alert"),
        (1_000_000, 1_000_000, 70, 90, "hard_alert"),
        (1_000_001, 1_000_000, 70, 90, "overshoot"),
        (600_000, 1_000_000, 60, 85, "warning"),  # custom threshold
        (850_000, 1_000_000, 60, 85, "hard_alert"),  # custom threshold
    ],
)
def test_classify_threshold_levels(
    spent: int,
    limit: int,
    warn: int,
    hard: int,
    expected_status: str,
) -> None:
    _, status = classify_threshold(spent, limit, warning_pct=warn, hard_alert_pct=hard)
    assert status == expected_status


def test_evaluate_bucket_impact_threshold_crossed() -> None:
    impact = evaluate_bucket_impact(
        before_spent=650_000,
        delta=100_000,
        limit=1_000_000,
        warning_pct=70,
        hard_alert_pct=90,
    )
    assert impact.status_before == "ok"
    assert impact.status_after == "warning"
    assert impact.threshold_crossed is True
    assert impact.remaining_after == 250_000
    assert impact.utilization_pct_after == 75.0


def test_custom_cycle_days_and_safe_daily_spend() -> None:
    # Siklus gajian custom: 25 Nov - 24 Des (total 30 hari)
    start = date(2026, 11, 25)
    end = date(2026, 12, 24)

    total, elapsed, remaining = calculate_cycle_days(start, end, as_of=date(2026, 12, 15))
    assert total == 30
    assert elapsed == 21
    assert remaining == 10  # 15 Des s/d 24 Des inklusif

    # Sisa 1.000.000 untuk 10 hari -> 100.000/hari
    assert calculate_safe_daily_spend(limit=3_000_000, spent=2_000_000, remaining_days=remaining) == 100_000

    # Jika overshoot -> safe_daily_spend = 0
    assert calculate_safe_daily_spend(limit=3_000_000, spent=3_200_000, remaining_days=remaining) == 0

    # Setelah siklus berakhir -> remaining_days = 0, safe_daily_spend = 0
    _, elapsed_after, remaining_after = calculate_cycle_days(start, end, as_of=date(2026, 12, 26))
    assert elapsed_after == 30
    assert remaining_after == 0
    assert calculate_safe_daily_spend(limit=3_000_000, spent=1_000_000, remaining_days=remaining_after) == 0


def test_burn_rate_and_projection() -> None:
    daily_burn, projected = calculate_burn_rate(spent=1_000_000, elapsed_days=10, total_days=30)
    assert daily_burn == 100_000
    assert projected == 3_000_000
