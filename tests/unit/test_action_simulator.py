from __future__ import annotations

from datetime import date
from decimal import Decimal

import pandas as pd

from msme_cashflow_app.actions.simulator import (
    simulate_receipt_date_change,
    simulate_vendor_payment_deferral,
)


def test_simulate_receipt_date_change_keeps_base_schedule_and_moves_receipt() -> None:
    receipts_schedule = pd.DataFrame(
        [
            {"date": date(2026, 7, 20), "amount": Decimal("1000.00"), "reference": "INV-300"},
        ]
    )

    result = simulate_receipt_date_change(
        receipts_schedule=receipts_schedule,
        reference="INV-300",
        revised_date=date(2026, 7, 10),
        discount=50,
    )

    assert result.base_schedule.iloc[0]["date"] == date(2026, 7, 20)
    assert result.adjusted_schedule.iloc[0]["date"] == date(2026, 7, 10)
    assert result.adjusted_schedule.iloc[0]["amount"] == Decimal("950.00")
    assert result.cash_impact == Decimal("-50.00")


def test_simulate_vendor_payment_deferral_updates_only_adjusted_schedule() -> None:
    payments_schedule = pd.DataFrame(
        [
            {"date": date(2026, 7, 12), "amount": Decimal("800.00"), "reference": "BILL-410"},
        ]
    )

    result = simulate_vendor_payment_deferral(
        payments_schedule=payments_schedule,
        reference="BILL-410",
        revised_date=date(2026, 7, 30),
        penalty=20,
    )

    assert result.base_schedule.iloc[0]["date"] == date(2026, 7, 12)
    assert result.adjusted_schedule.iloc[0]["date"] == date(2026, 7, 30)
    assert result.adjusted_schedule.iloc[0]["amount"] == Decimal("820.00")
    assert result.cash_impact == Decimal("-20.00")
