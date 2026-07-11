from __future__ import annotations

from datetime import date
from decimal import Decimal

import pandas as pd

from msme_cashflow_app.assumptions.engine import (
    build_capex_schedule,
    expand_assumptions_to_daily_schedule,
    split_assumption_schedules,
)


def test_expand_assumptions_to_daily_schedule_supports_recurring_expenses() -> None:
    assumptions = pd.DataFrame(
        [
            {
                "name": "Factory Rent",
                "category": "rent",
                "amount": 1000,
                "start_date": "2026-07-01",
                "end_date": "2026-09-01",
                "frequency": "monthly",
                "cash_flow_type": "outflow",
                "probability": 100,
                "scenario": "expected",
            }
        ]
    )

    schedule = expand_assumptions_to_daily_schedule(
        assumptions=assumptions,
        projection_start_date=date(2026, 7, 1),
        projection_end_date=date(2026, 9, 30),
    )
    inflows, outflows = split_assumption_schedules(schedule)

    assert inflows.empty
    assert outflows["date"].tolist() == [date(2026, 7, 1), date(2026, 8, 1), date(2026, 9, 1)]
    assert outflows["amount"].tolist() == [Decimal("1000.00")] * 3


def test_expand_assumptions_to_daily_schedule_probability_weights_future_orders() -> None:
    assumptions = pd.DataFrame(
        [
            {
                "name": "Expected Order",
                "category": "future_order",
                "amount": 10000,
                "start_date": "2026-07-10",
                "end_date": "2026-07-10",
                "frequency": "one_time",
                "cash_flow_type": "inflow",
                "probability": 60,
                "scenario": "expected",
            }
        ]
    )

    schedule = expand_assumptions_to_daily_schedule(
        assumptions=assumptions,
        projection_start_date=date(2026, 7, 1),
        projection_end_date=date(2026, 7, 31),
    )

    assert schedule.to_dict("records") == [
        {
            "date": date(2026, 7, 10),
            "amount": Decimal("6000.00"),
            "name": "Expected Order",
            "category": "future_order",
            "cash_flow_type": "inflow",
        }
    ]


def test_build_capex_schedule_includes_only_projection_period_items() -> None:
    capex_items = pd.DataFrame(
        [
            {"asset_name": "CNC Machine", "amount": 250000, "expected_payment_date": "2026-07-20"},
            {"asset_name": "Delivery Van", "amount": 800000, "expected_payment_date": "2026-11-01"},
        ]
    )

    schedule = build_capex_schedule(
        capex_items=capex_items,
        projection_start_date=date(2026, 7, 1),
        projection_end_date=date(2026, 9, 28),
    )

    assert schedule.to_dict("records") == [
        {
            "date": date(2026, 7, 20),
            "amount": Decimal("250000.00"),
            "name": "CNC Machine",
            "category": "capital_expenditure",
            "cash_flow_type": "outflow",
        }
    ]
