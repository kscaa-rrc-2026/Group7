from __future__ import annotations

from datetime import date

import pandas as pd

from msme_cashflow_app_v3.db.repository import approve_plan_version, freeze_plan_version, list_plan_versions, save_plan_version
from msme_cashflow_app_v3.governance.enterprise import (
    apply_cash_stress,
    build_aging_report,
    build_concentration_report,
    build_reverse_stress_test,
    build_sensitivity_matrix,
    calculate_cash_runway,
)


def _projection() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {"date": date(2026, 7, 11), "opening_balance": 1200, "expected_receipts": 0, "other_inflows": 0, "expected_payments": 100, "other_outflows": 0, "closing_balance": 1100},
            {"date": date(2026, 7, 12), "opening_balance": 1100, "expected_receipts": 0, "other_inflows": 0, "expected_payments": 100, "other_outflows": 0, "closing_balance": 1000},
            {"date": date(2026, 7, 13), "opening_balance": 1000, "expected_receipts": 0, "other_inflows": 0, "expected_payments": 100, "other_outflows": 0, "closing_balance": 900},
        ]
    )


def test_aging_and_concentration_reports_identify_exposure() -> None:
    sales = pd.DataFrame(
        [
            {"invoice_number": "I-1", "customer_name": "Apex", "due_date": date(2026, 6, 1), "outstanding_amount": 800},
            {"invoice_number": "I-2", "customer_name": "Metro", "due_date": date(2026, 7, 11), "outstanding_amount": 200},
        ]
    )

    detail, aging = build_aging_report(sales, "customer_name", "due_date", "outstanding_amount", date(2026, 7, 11))
    concentration = build_concentration_report(sales, "customer_name", "outstanding_amount", "customer")

    assert len(detail.index) == 2
    assert aging.iloc[0]["party"] == "Apex"
    assert concentration.iloc[0]["exposure_pct"] == 80.0
    assert concentration.iloc[0]["risk_flag"] == "High concentration"


def test_stress_matrix_and_reverse_stress_are_deterministic() -> None:
    projection = _projection()
    stressed = apply_cash_stress(projection, receipt_delay_days=1, payment_factor=1.10)
    matrix = build_sensitivity_matrix(projection, 950)
    reverse = build_reverse_stress_test(projection, 950, maximum_delay_days=5)

    assert stressed.iloc[0]["closing_balance"] == 1090
    assert len(matrix.index) == 16
    assert reverse["status"] == "breach found"
    assert calculate_cash_runway(projection, 950) == 2


def test_plan_versions_can_be_approved_and_frozen(tmp_path) -> None:
    path = tmp_path / "governance.db"
    version_id = save_plan_version(path, "FY26 Budget", "approved_budget", date(2026, 7, 11), 12, owner="Finance", source="ERP export")
    approve_plan_version(path, version_id, "CFO")
    freeze_plan_version(path, version_id, "CFO")

    versions = list_plan_versions(path)
    assert versions.iloc[0]["status"] == "frozen"
    assert versions.iloc[0]["locked"] == 1
    assert versions.iloc[0]["source"] == "ERP export"
