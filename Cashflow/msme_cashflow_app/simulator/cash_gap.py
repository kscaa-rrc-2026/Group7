from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

import pandas as pd


@dataclass(slots=True)
class CashGapAnalysis:
    first_negative_cash_date: date | None
    lowest_projected_cash_balance: Decimal
    total_funding_requirement: Decimal
    negative_cash_days: int
    deficit_duration_days: int


def analyze_cash_gap(projection: pd.DataFrame) -> CashGapAnalysis:
    if projection.empty:
        return CashGapAnalysis(
            first_negative_cash_date=None,
            lowest_projected_cash_balance=Decimal("0.00"),
            total_funding_requirement=Decimal("0.00"),
            negative_cash_days=0,
            deficit_duration_days=0,
        )

    negative_rows = projection.loc[projection["closing_balance"] < 0].copy()
    lowest_balance = projection["closing_balance"].min()
    first_negative_date = None if negative_rows.empty else negative_rows.iloc[0]["date"]
    negative_cash_days = len(negative_rows.index)

    if negative_rows.empty:
        return CashGapAnalysis(
            first_negative_cash_date=None,
            lowest_projected_cash_balance=lowest_balance,
            total_funding_requirement=Decimal("0.00"),
            negative_cash_days=0,
            deficit_duration_days=0,
        )

    deficit_duration = (negative_rows.iloc[-1]["date"] - negative_rows.iloc[0]["date"]).days + 1
    total_funding_requirement = abs(lowest_balance).quantize(Decimal("0.01"))

    return CashGapAnalysis(
        first_negative_cash_date=first_negative_date,
        lowest_projected_cash_balance=lowest_balance,
        total_funding_requirement=total_funding_requirement,
        negative_cash_days=negative_cash_days,
        deficit_duration_days=deficit_duration,
    )
