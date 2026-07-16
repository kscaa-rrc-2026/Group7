from __future__ import annotations

from datetime import date
from decimal import Decimal

import pandas as pd

from msme_cashflow_app.forecast.base_forecast import (
    build_daily_cashflow_projection,
    prepare_payments_schedule,
    prepare_receipts_schedule,
    summarize_projection,
)


def test_build_daily_cashflow_projection_calculates_running_closing_balance() -> None:
    receipts_schedule = pd.DataFrame(
        [
            {"date": date(2026, 7, 2), "amount": Decimal("500.00")},
            {"date": date(2026, 7, 4), "amount": Decimal("300.00")},
        ]
    )
    payments_schedule = pd.DataFrame(
        [
            {"date": date(2026, 7, 3), "amount": Decimal("200.00")},
        ]
    )
    other_outflows = pd.DataFrame(
        [
            {"date": date(2026, 7, 5), "amount": Decimal("150.00")},
        ]
    )

    projection = build_daily_cashflow_projection(
        opening_balance=Decimal("1000.00"),
        start_date=date(2026, 7, 1),
        horizon_days=5,
        receipts_schedule=receipts_schedule,
        payments_schedule=payments_schedule,
        other_outflows=other_outflows,
    )

    assert projection.iloc[0]["closing_balance"] == Decimal("1000.00")
    assert projection.iloc[1]["closing_balance"] == Decimal("1500.00")
    assert projection.iloc[2]["closing_balance"] == Decimal("1300.00")
    assert projection.iloc[3]["closing_balance"] == Decimal("1600.00")
    assert projection.iloc[4]["closing_balance"] == Decimal("1450.00")


def test_prepare_schedules_use_only_outstanding_amounts() -> None:
    sales_register = pd.DataFrame(
        [
            {
                "invoice_number": "INV-101",
                "due_date": "2026-07-12",
                "outstanding_amount": 450,
            },
            {
                "invoice_number": "INV-102",
                "due_date": "2026-07-13",
                "outstanding_amount": 0,
            },
        ]
    )
    purchase_register = pd.DataFrame(
        [
            {
                "bill_number": "BILL-201",
                "due_date": "2026-07-14",
                "outstanding_amount": 600,
            }
        ]
    )

    receipts = prepare_receipts_schedule(sales_register)
    payments = prepare_payments_schedule(purchase_register)

    assert receipts.to_dict("records") == [
        {"date": date(2026, 7, 12), "amount": Decimal("450.00"), "reference": "INV-101"}
    ]
    assert payments.to_dict("records") == [
        {"date": date(2026, 7, 14), "amount": Decimal("600.00"), "reference": "BILL-201"}
    ]


def test_summarize_projection_detects_first_negative_cash_date() -> None:
    projection = build_daily_cashflow_projection(
        opening_balance=Decimal("200.00"),
        start_date=date(2026, 7, 1),
        horizon_days=3,
        payments_schedule=pd.DataFrame([{"date": date(2026, 7, 2), "amount": Decimal("500.00")}]),
    )

    summary = summarize_projection(projection, opening_balance=Decimal("200.00"))

    assert summary.first_negative_cash_date == date(2026, 7, 2)
    assert summary.lowest_balance == Decimal("-300.00")
