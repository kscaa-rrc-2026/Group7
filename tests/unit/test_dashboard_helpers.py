from __future__ import annotations

from datetime import date
from decimal import Decimal

from msme_cashflow_app.actions.recommendations import RankedActionRecommendation
from msme_cashflow_app.ui.dashboard import _records_from_items
from msme_cashflow_app.validation.import_validation import ValidationIssue


def test_records_from_items_supports_slots_dataclasses() -> None:
    issues = [
        ValidationIssue(
            row_identifier="INV-1001",
            column="invoice_date",
            message="Invalid date format.",
            severity="error",
        )
    ]

    records = _records_from_items(issues)

    assert records == [
        {
            "row_identifier": "INV-1001",
            "column": "invoice_date",
            "message": "Invalid date format.",
            "severity": "error",
        }
    ]


def test_records_from_items_supports_ranked_recommendations() -> None:
    recommendations = [
        RankedActionRecommendation(
            action_type="delay_vendor_payment",
            reference_number="BILL-2001",
            original_date=date(2026, 7, 18),
            revised_date=date(2026, 7, 25),
            original_amount=Decimal("1000.00"),
            revised_amount=Decimal("1010.00"),
            discount_or_penalty=Decimal("10.00"),
            cash_impact=Decimal("-10.00"),
            score=Decimal("450.00"),
            reason="Test recommendation.",
        )
    ]

    records = _records_from_items(recommendations)

    assert records[0]["reference_number"] == "BILL-2001"
    assert records[0]["revised_amount"] == Decimal("1010.00")
