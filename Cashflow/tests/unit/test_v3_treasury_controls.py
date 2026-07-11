from __future__ import annotations

from datetime import date

import pandas as pd

from msme_cashflow_app_v3.governance.controls import run_plan_controls
from msme_cashflow_app_v3.treasury.liquidity import build_funding_waterfall, build_weekly_liquidity_forecast


def test_funding_waterfall_allocates_by_priority() -> None:
    sources = pd.DataFrame(
        [
            {"source": "Internal cash", "available": 100, "priority": 1, "cost_pct": 0, "approval_status": "approved"},
            {"source": "Overdraft", "available": 200, "priority": 2, "cost_pct": 12, "approval_status": "approved"},
        ]
    )

    waterfall = build_funding_waterfall(250, sources)

    assert waterfall.iloc[0]["draw"] == 100
    assert waterfall.iloc[1]["draw"] == 150
    assert waterfall.iloc[-1]["remaining_need"] == 0


def test_weekly_liquidity_marks_unfunded_gap() -> None:
    projection = pd.DataFrame(
        [
            {"date": date(2026, 7, 11), "expected_receipts": 0, "other_inflows": 0, "expected_payments": 1000, "other_outflows": 0, "closing_balance": 500},
        ]
    )

    liquidity = build_weekly_liquidity_forecast(projection, minimum_cash_buffer=1000, available_facility=200)

    assert liquidity.iloc[0]["unfunded_gap"] == 300
    assert liquidity.iloc[0]["status"] == "breach"


def test_plan_controls_pass_for_reconciled_inputs() -> None:
    sales = pd.DataFrame([{"invoice_amount": 100, "amount_received": 40, "outstanding_amount": 60}])
    purchases = pd.DataFrame([{"bill_amount": 80, "amount_paid": 20, "outstanding_amount": 60}])
    bank = pd.DataFrame([
        {"debit": 0, "credit": 100, "closing_balance": 100},
        {"debit": 20, "credit": 0, "closing_balance": 80},
    ])
    projection = pd.DataFrame(
        [
            {"opening_balance": 100, "expected_receipts": 40, "other_inflows": 0, "expected_payments": 20, "other_outflows": 0, "closing_balance": 120}
        ]
    )

    controls = run_plan_controls(sales, purchases, bank, projection, "FY2026 Approved Budget", date(2026, 7, 11))

    assert set(controls.loc[controls["control"] != "One-year plan coverage", "status"]) == {"pass"}
    assert controls.loc[controls["control"] == "One-year plan coverage", "status"].iloc[0] == "fail"
