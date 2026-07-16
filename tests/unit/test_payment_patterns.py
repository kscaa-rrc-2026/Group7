from __future__ import annotations

import pandas as pd

from msme_cashflow_app.stats.payment_patterns import (
    analyze_customer_payment_patterns,
    analyze_vendor_payment_patterns,
)


def test_analyze_customer_payment_patterns_calculates_collection_metrics() -> None:
    sales_register = pd.DataFrame(
        [
            {"customer_name": "Apex", "invoice_date": "2026-01-01", "due_date": "2026-01-10", "payment_date": "2026-01-08", "invoice_amount": 1000, "amount_received": 1000},
            {"customer_name": "Apex", "invoice_date": "2026-01-15", "due_date": "2026-01-25", "payment_date": "2026-01-30", "invoice_amount": 2000, "amount_received": 2000},
        ]
    )

    result = analyze_customer_payment_patterns(sales_register)

    assert result.confidence_level == "low"
    assert result.summary.iloc[0]["customer_name"] == "Apex"
    assert result.summary.iloc[0]["average_collection_days"] == 11.0
    assert result.summary.iloc[0]["percent_paid_on_time"] == 50.0


def test_analyze_vendor_payment_patterns_calculates_delay_metrics() -> None:
    purchase_register = pd.DataFrame(
        [
            {"vendor_name": "Steel", "bill_date": "2026-01-01", "due_date": "2026-01-05", "payment_date": "2026-01-07", "bill_amount": 500, "amount_paid": 500},
            {"vendor_name": "Steel", "bill_date": "2026-01-10", "due_date": "2026-01-20", "payment_date": "2026-01-18", "bill_amount": 600, "amount_paid": 600},
        ]
    )

    result = analyze_vendor_payment_patterns(purchase_register)

    assert result.summary.iloc[0]["vendor_name"] == "Steel"
    assert result.summary.iloc[0]["average_payment_days"] == 7.0
    assert result.summary.iloc[0]["percent_paid_on_time"] == 50.0
