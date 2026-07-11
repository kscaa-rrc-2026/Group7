from __future__ import annotations

from decimal import Decimal

import pandas as pd


def build_forecast_run_summary(projection: pd.DataFrame) -> dict[str, object]:
    if projection.empty:
        return {
            "days": 0,
            "min_balance": Decimal("0.00"),
            "max_balance": Decimal("0.00"),
            "negative_days": 0,
            "total_receipts": Decimal("0.00"),
            "total_payments": Decimal("0.00"),
        }
    return {
        "days": len(projection.index),
        "min_balance": projection["closing_balance"].min(),
        "max_balance": projection["closing_balance"].max(),
        "negative_days": int((projection["closing_balance"] < 0).sum()),
        "total_receipts": sum(projection["expected_receipts"], start=Decimal("0.00")),
        "total_payments": sum(projection["expected_payments"], start=Decimal("0.00")),
    }
