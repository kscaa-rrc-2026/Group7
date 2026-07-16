from __future__ import annotations

from datetime import date

import pandas as pd

from msme_cashflow_app_v3.manufacturing.engine import ManufacturingDrivers, build_manufacturing_plan
from msme_cashflow_app_v3.planning.calendar import PlanningCalendar
from msme_cashflow_app_v3.planning.model import build_integrated_financial_model, build_plan_version_comparison
from msme_cashflow_app_v3.planning.working_capital import build_working_capital_projection


def test_planning_calendar_has_three_time_horizons() -> None:
    calendar = PlanningCalendar(date(2026, 7, 11))

    assert len(calendar.daily_dates()) == 60
    assert len(calendar.weekly_dates()) == 13
    assert len(calendar.monthly_dates()) == 12


def test_manufacturing_plan_exposes_capacity_shortfall_and_cost() -> None:
    demand = pd.DataFrame({"month": pd.date_range("2026-07-01", periods=2, freq="MS"), "demand_units": [1500, 400]})
    plan = build_manufacturing_plan(demand, ManufacturingDrivers(monthly_capacity_units=1000, opening_inventory_units=100, safety_stock_units=50))

    assert len(plan.index) == 2
    assert plan.iloc[0]["capacity_shortfall_units"] > 0
    assert plan.iloc[0]["total_production_cost"] > 0


def test_integrated_financial_model_builds_profit_and_cash_columns() -> None:
    projection = pd.DataFrame(
        [
            {"date": date(2026, 7, 11), "opening_balance": 1000, "expected_receipts": 500, "other_inflows": 0, "expected_payments": 200, "other_outflows": 100, "closing_balance": 1200},
            {"date": date(2026, 8, 1), "opening_balance": 1200, "expected_receipts": 600, "other_inflows": 0, "expected_payments": 250, "other_outflows": 100, "closing_balance": 1450},
        ]
    )
    model = build_integrated_financial_model(
        projection,
        revenue_schedule=pd.DataFrame({"date": [date(2026, 7, 11), date(2026, 8, 1)], "amount": [800, 900]}),
        cogs_schedule=pd.DataFrame({"date": [date(2026, 7, 11), date(2026, 8, 1)], "amount": [400, 450]}),
        operating_expense_schedule=pd.DataFrame({"date": [date(2026, 7, 11), date(2026, 8, 1)], "amount": [150, 150]}),
    )

    assert model["gross_profit"].tolist() == [400.0, 450.0]
    assert "ebitda" in model.columns
    assert "cash_after_tax_and_capex" in model.columns


def test_version_comparison_calculates_variance() -> None:
    months = pd.date_range("2026-07-01", periods=2, freq="MS")
    frame_a = pd.DataFrame({"month": months, "closing_balance": [100, 200]})
    frame_b = pd.DataFrame({"month": months, "closing_balance": [120, 180]})

    comparison = build_plan_version_comparison({"approved_budget": frame_a, "latest_estimate": frame_b})

    assert comparison["latest_estimate_variance"].tolist() == [20, -20]


def test_working_capital_projection_calculates_cash_release() -> None:
    months = pd.date_range("2026-07-01", periods=2, freq="MS")
    projection = build_working_capital_projection(months, pd.Series([1000, 1200]), pd.Series([600, 700]), 45, 30, 30, 20)

    assert projection.iloc[0]["cash_conversion_cycle_days"] == 45
    assert "cash_release_vs_prior_month" in projection.columns
