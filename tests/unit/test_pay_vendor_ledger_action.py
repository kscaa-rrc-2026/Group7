from __future__ import annotations

from datetime import date

from msme_cashflow_app_v2.actions.workflow import make_action_record


def test_pay_vendor_from_ledger_uses_vendor_outflow_sign_convention() -> None:
    action = make_action_record(
        action_type="pay_vendor_from_ledger",
        reference_type="vendor_ledger",
        reference_number="ABC Supplies",
        original_date=date(2026, 8, 11),
        revised_date=date(2026, 7, 20),
        original_amount=80000,
        revised_amount=50000,
        discount_or_penalty=0,
        reason="Pay against ledger balance",
    )
    # Paying 50k against an 80k ledger outstanding retains 30k of cash versus the plan.
    assert float(action.cash_impact) == 30000.0
    assert action.reference_type == "vendor_ledger"


def test_pay_vendor_from_ledger_full_settlement_is_cash_neutral() -> None:
    action = make_action_record(
        "pay_vendor_from_ledger", "vendor_ledger", "ABC Supplies",
        date(2026, 8, 11), date(2026, 7, 20), 80000, 80000, 0, "Clear ledger",
    )
    assert float(action.cash_impact) == 0.0


def test_pay_vendor_from_ledger_overpayment_is_an_outflow() -> None:
    action = make_action_record(
        "pay_vendor_from_ledger", "vendor_ledger", "ABC Supplies",
        date(2026, 8, 11), date(2026, 7, 20), 80000, 90000, 0, "Advance on top of ledger",
    )
    assert float(action.cash_impact) == -10000.0
