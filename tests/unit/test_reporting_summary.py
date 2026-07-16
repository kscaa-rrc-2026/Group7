from __future__ import annotations

from datetime import date
from decimal import Decimal

import pandas as pd

from msme_cashflow_app.reporting.summary import build_forecast_run_summary


def test_build_forecast_run_summary_returns_expected_aggregates() -> None:
    projection = pd.DataFrame(
        [
            {"date": date(2026, 7, 1), "expected_receipts": Decimal("100.00"), "expected_payments": Decimal("20.00"), "closing_balance": Decimal("80.00")},
            {"date": date(2026, 7, 2), "expected_receipts": Decimal("0.00"), "expected_payments": Decimal("50.00"), "closing_balance": Decimal("-10.00")},
        ]
    )

    summary = build_forecast_run_summary(projection)

    assert summary["days"] == 2
    assert summary["negative_days"] == 1
    assert summary["total_receipts"] == Decimal("100.00")
    assert summary["total_payments"] == Decimal("70.00")
