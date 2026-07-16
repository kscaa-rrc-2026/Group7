from __future__ import annotations

from datetime import date
from decimal import Decimal

import pandas as pd

from msme_cashflow_app.actions.recommendations import recommend_payment_deferrals, recommend_receipt_actions


def test_recommend_receipt_actions_ranks_high_value_collectable_invoices_first() -> None:
    invoices = pd.DataFrame(
        [
            {"invoice_number": "INV-1", "invoice_date": "2026-07-01", "due_date": "2026-07-20", "customer_name": "Apex", "outstanding_amount": 1000},
            {"invoice_number": "INV-2", "invoice_date": "2026-07-01", "due_date": "2026-07-10", "customer_name": "Beta", "outstanding_amount": 400},
        ]
    )
    patterns = pd.DataFrame(
        [
            {"customer_name": "Apex", "probability_within_15_days": 80, "percent_paid_on_time": 75},
            {"customer_name": "Beta", "probability_within_15_days": 40, "percent_paid_on_time": 35},
        ]
    )

    recommendations = recommend_receipt_actions(invoices, patterns)

    assert recommendations[0].reference_number == "INV-1"
    assert recommendations[0].discount_or_penalty == Decimal("20.00")


def test_recommend_payment_deferrals_skips_protected_categories() -> None:
    bills = pd.DataFrame(
        [
            {"bill_number": "BILL-1", "due_date": "2026-07-20", "vendor_name": "RentCo", "outstanding_amount": 1000, "category": "rent"},
            {"bill_number": "BILL-2", "due_date": "2026-07-21", "vendor_name": "TaxDept", "outstanding_amount": 2000, "category": "tax"},
        ]
    )
    patterns = pd.DataFrame(
        [
            {"vendor_name": "RentCo", "vendor_criticality": "medium"},
            {"vendor_name": "TaxDept", "vendor_criticality": "review_required"},
        ]
    )

    recommendations = recommend_payment_deferrals(bills, patterns)

    assert len(recommendations) == 1
    assert recommendations[0].reference_number == "BILL-1"
    assert recommendations[0].revised_date > date(2026, 7, 20)
