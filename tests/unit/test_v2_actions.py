from __future__ import annotations

from datetime import date
from decimal import Decimal

import pandas as pd

from msme_cashflow_app_v2.actions.workflow import apply_cash_gap_actions, make_action_record


def _schedules() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    receipts = pd.DataFrame(
        [{"date": date(2026, 7, 20), "amount": Decimal("1000.00"), "reference": "INV-1", "category": "sales"}]
    )
    payments = pd.DataFrame(
        [{"date": date(2026, 7, 18), "amount": Decimal("600.00"), "reference": "BILL-1", "category": "vendor"}]
    )
    assumptions = pd.DataFrame(
        [
            {"date": date(2026, 7, 15), "amount": Decimal("500.00"), "reference": "ORDER-1", "category": "future_order", "cash_flow_type": "inflow"},
            {"date": date(2026, 7, 16), "amount": Decimal("200.00"), "reference": "RENT-1", "category": "rent", "cash_flow_type": "outflow"},
        ]
    )
    return receipts, payments, assumptions


def test_only_approved_actions_change_schedules() -> None:
    receipts, payments, assumptions = _schedules()
    pending = make_action_record(
        "collect_invoice_earlier", "invoice", "INV-1", date(2026, 7, 20), date(2026, 7, 10), 1000, 1000, 0, "pending", approval_status="pending"
    )
    approved = make_action_record(
        "delay_vendor_payment", "bill", "BILL-1", date(2026, 7, 18), date(2026, 7, 25), 600, 600, 0, "approved", approval_status="approved"
    )

    adjusted_receipts, adjusted_payments, _ = apply_cash_gap_actions(receipts, payments, assumptions, [pending, approved])

    assert adjusted_receipts.iloc[0]["date"] == date(2026, 7, 20)
    assert adjusted_payments.iloc[0]["date"] == date(2026, 7, 25)


def test_partial_vendor_payment_creates_deferred_line() -> None:
    receipts, payments, assumptions = _schedules()
    action = make_action_record(
        "part_pay_vendor", "bill", "BILL-1", date(2026, 7, 18), date(2026, 7, 25), 600, 250, 0, "part pay", approval_status="approved"
    )

    _, adjusted_payments, _ = apply_cash_gap_actions(receipts, payments, assumptions, [action])

    assert adjusted_payments["amount"].tolist() == [Decimal("250.00"), Decimal("350.00")]
    assert adjusted_payments["reference"].tolist() == ["BILL-1", "BILL-1__deferred"]


def test_assumption_actions_preserve_inflow_and_outflow_types() -> None:
    receipts, payments, assumptions = _schedules()
    actions = [
        make_action_record(
            "advance_future_order_billing", "assumption", "ORDER-1", date(2026, 7, 15), date(2026, 7, 8), 500, 300, 0, "advance", approval_status="approved"
        ),
        make_action_record(
            "postpone_capex", "assumption", "RENT-1", date(2026, 7, 16), date(2026, 7, 30), 200, 200, 0, "postpone", approval_status="approved"
        ),
    ]

    _, _, adjusted_assumptions = apply_cash_gap_actions(receipts, payments, assumptions, actions)

    assert set(adjusted_assumptions["cash_flow_type"]) == {"inflow", "outflow"}
    assert adjusted_assumptions.loc[adjusted_assumptions["reference"] == "ORDER-1__split", "cash_flow_type"].iloc[0] == "inflow"
    assert adjusted_assumptions.loc[adjusted_assumptions["reference"] == "RENT-1", "cash_flow_type"].iloc[0] == "outflow"
