from __future__ import annotations

from datetime import date
from decimal import Decimal

import pandas as pd

from msme_cashflow_app.scenarios.engine import (
    apply_scenario_to_assumptions,
    apply_scenario_to_outflows,
    apply_scenario_to_receipts,
)


def test_apply_scenario_to_receipts_delays_receipts_for_conservative_case() -> None:
    receipts = pd.DataFrame([{"date": date(2026, 7, 10), "amount": Decimal("1000.00"), "reference": "INV-1"}])

    adjusted = apply_scenario_to_receipts(receipts, "conservative")

    assert adjusted.iloc[0]["date"] == date(2026, 7, 20)


def test_apply_scenario_to_assumptions_reduces_future_order_probability() -> None:
    assumptions = pd.DataFrame(
        [
            {"name": "Order A", "category": "future_order", "probability": 80},
            {"name": "Rent", "category": "rent", "probability": 100},
        ]
    )

    adjusted = apply_scenario_to_assumptions(assumptions, "conservative")

    assert adjusted.iloc[0]["probability"] == Decimal("60.00")
    assert adjusted.iloc[1]["probability"] == 100


def test_apply_scenario_to_outflows_defers_non_critical_items_only() -> None:
    outflows = pd.DataFrame(
        [
            {"date": date(2026, 7, 10), "amount": Decimal("100.00"), "category": "rent"},
            {"date": date(2026, 7, 10), "amount": Decimal("200.00"), "category": "tax"},
        ]
    )

    adjusted = apply_scenario_to_outflows(outflows, "optimistic")

    assert adjusted.iloc[0]["date"] == date(2026, 7, 17)
    assert adjusted.iloc[1]["date"] == date(2026, 7, 10)
