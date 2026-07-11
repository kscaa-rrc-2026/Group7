from __future__ import annotations

from datetime import date
from decimal import Decimal

import pandas as pd

from msme_cashflow_app.simulator.cash_gap import analyze_cash_gap


def test_analyze_cash_gap_returns_first_negative_date_and_funding_requirement() -> None:
    projection = pd.DataFrame(
        [
            {"date": date(2026, 7, 1), "closing_balance": Decimal("500.00")},
            {"date": date(2026, 7, 2), "closing_balance": Decimal("-100.00")},
            {"date": date(2026, 7, 3), "closing_balance": Decimal("-250.00")},
            {"date": date(2026, 7, 4), "closing_balance": Decimal("50.00")},
        ]
    )

    analysis = analyze_cash_gap(projection)

    assert analysis.first_negative_cash_date == date(2026, 7, 2)
    assert analysis.lowest_projected_cash_balance == Decimal("-250.00")
    assert analysis.total_funding_requirement == Decimal("250.00")
    assert analysis.negative_cash_days == 2
    assert analysis.deficit_duration_days == 2
