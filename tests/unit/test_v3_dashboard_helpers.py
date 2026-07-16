from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

import pandas as pd

from msme_cashflow_app_v2.actions.workflow import CashGapActionRecord
from msme_cashflow_app_v3.ui.dashboard import _actions_to_flow_adjustments, _default_assumptions, _derive_tax_cash_schedule


def _action(cash_impact: str, approval_status: str = "approved", revised_date: date = date(2026, 8, 1)) -> CashGapActionRecord:
    return CashGapActionRecord(
        action_type="collect_invoice_earlier",
        reference_type="invoice",
        reference_number="INV-1",
        original_date=date(2026, 7, 20),
        revised_date=revised_date,
        original_amount=Decimal("50000.00"),
        revised_amount=Decimal("50000.00"),
        discount_or_penalty=Decimal("0.00"),
        cash_impact=Decimal(cash_impact),
        reason="Test action",
        approval_status=approval_status,
    )


def test_actions_to_flow_adjustments_splits_by_sign_and_ignores_pending() -> None:
    actions = [
        _action("15000.00", approval_status="approved", revised_date=date(2026, 8, 1)),
        _action("-5000.00", approval_status="approved", revised_date=date(2026, 8, 5)),
        _action("-99999.00", approval_status="pending"),
    ]

    inflows, outflows = _actions_to_flow_adjustments(actions)

    assert inflows.to_dict("records") == [{"date": date(2026, 8, 1), "amount": 15000.0}]
    assert outflows.to_dict("records") == [{"date": date(2026, 8, 5), "amount": 5000.0}]


def test_actions_to_flow_adjustments_empty_when_none_approved() -> None:
    inflows, outflows = _actions_to_flow_adjustments([_action("10000.00", approval_status="pending")])

    assert inflows.empty
    assert outflows.empty


def test_derive_tax_cash_schedule_buckets_quarterly_and_applies_lag() -> None:
    monthly_financials = pd.DataFrame(
        {
            "month": pd.date_range("2026-07-01", periods=3, freq="MS"),
            "tax_provision": [1000.0, 2000.0, 3000.0],
        }
    )

    schedule = _derive_tax_cash_schedule(monthly_financials, "quarterly", 10)

    assert len(schedule.index) == 1
    assert schedule.iloc[0]["amount"] == 6000.0
    assert schedule.iloc[0]["date"] == date(2026, 9, 30) + timedelta(days=10)


def test_derive_tax_cash_schedule_handles_missing_data() -> None:
    assert _derive_tax_cash_schedule(pd.DataFrame(), "quarterly", 10).empty
    assert _derive_tax_cash_schedule(pd.DataFrame({"month": [date(2026, 7, 1)]}), "quarterly", 10).empty


def test_default_assumptions_no_longer_has_a_manual_tax_row() -> None:
    assumptions = _default_assumptions(date(2026, 7, 11))

    assert "tax" not in assumptions["category"].astype(str).str.lower().tolist()
    assert len(assumptions.index) == 5
