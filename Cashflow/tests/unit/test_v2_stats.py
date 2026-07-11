from __future__ import annotations

from datetime import date
from decimal import Decimal

import pandas as pd

from msme_cashflow_app_v2.stats.advanced import build_extended_statistical_suite, build_statistical_projection


def _monthly_inputs() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    months = pd.date_range("2025-01-01", periods=18, freq="MS")
    sales = pd.DataFrame(
        {
            "invoice_date": months,
            "invoice_amount": [1000 + index * 25 for index in range(18)],
        }
    )
    purchases = pd.DataFrame(
        {
            "bill_date": months,
            "bill_amount": [500 + index * 10 for index in range(18)],
        }
    )
    assumptions = pd.DataFrame(
        {
            "date": months,
            "amount": [200 + index * 5 for index in range(18)],
            "category": ["rent"] * 18,
            "cash_flow_type": ["outflow"] * 18,
        }
    )
    return sales, purchases, assumptions


def test_extended_suite_covers_purchases_fixed_costs_and_seasonality() -> None:
    sales, purchases, assumptions = _monthly_inputs()

    suite = build_extended_statistical_suite(sales, purchases, assumptions, forecast_months=3)

    assert set(suite) == {"sales", "purchases", "fixed_cost_growth", "seasonal_cashflow"}
    assert suite["purchases"][0].metric_name == "purchases"
    assert suite["fixed_cost_growth"][0].metric_name == "fixed_cost_growth"
    assert suite["seasonal_cashflow"][0].history_points == 18
    assert all(bundle.confidence_level in {"low", "medium", "high"} for bundles in suite.values() for bundle in bundles)


def test_statistical_projection_returns_horizon_rows_and_selected_models() -> None:
    sales, purchases, assumptions = _monthly_inputs()
    suite = build_extended_statistical_suite(sales, purchases, assumptions, forecast_months=3)

    projection, selected_models = build_statistical_projection(Decimal("10000.00"), date(2026, 7, 1), 30, suite)

    assert len(projection.index) == 30
    assert projection.iloc[0]["opening_balance"] == Decimal("10000.00")
    assert set(selected_models) == {"sales", "purchases", "fixed_cost_growth", "seasonal_cashflow"}
    assert selected_models["sales"] != "none"
