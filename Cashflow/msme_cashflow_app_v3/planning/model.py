from __future__ import annotations

from datetime import date
from decimal import Decimal

import pandas as pd


TWOPLACES = Decimal("0.01")
PLAN_VERSION_TYPES = {"actual", "approved_budget", "latest_estimate", "statistical_baseline", "scenario"}


def _monthly_amount(frame: pd.DataFrame | None, date_column: str, amount_column: str, months: pd.DatetimeIndex) -> pd.Series:
    if frame is None or frame.empty or date_column not in frame.columns or amount_column not in frame.columns:
        return pd.Series(0.0, index=months)
    prepared = frame.copy()
    prepared[date_column] = pd.to_datetime(prepared[date_column], errors="coerce")
    prepared[amount_column] = pd.to_numeric(prepared[amount_column], errors="coerce").fillna(0.0)
    prepared = prepared.dropna(subset=[date_column])
    prepared["month"] = prepared[date_column].dt.to_period("M").dt.to_timestamp()
    return prepared.groupby("month")[amount_column].sum().reindex(months, fill_value=0.0)


def monthlyize_projection(projection: pd.DataFrame) -> pd.DataFrame:
    if projection.empty:
        return pd.DataFrame(
            columns=[
                "month",
                "expected_receipts",
                "other_inflows",
                "expected_payments",
                "other_outflows",
                "net_cash_movement",
                "closing_balance",
            ]
        )
    prepared = projection.copy()
    prepared["date"] = pd.to_datetime(prepared["date"])
    prepared["month"] = prepared["date"].dt.to_period("M").dt.to_timestamp()
    numeric_columns = ["expected_receipts", "other_inflows", "expected_payments", "other_outflows", "closing_balance"]
    for column in numeric_columns:
        prepared[column] = pd.to_numeric(prepared.get(column, 0), errors="coerce").fillna(0.0)
    monthly = prepared.groupby("month")[numeric_columns[:-1]].sum()
    monthly["net_cash_movement"] = (
        monthly["expected_receipts"]
        + monthly["other_inflows"]
        - monthly["expected_payments"]
        - monthly["other_outflows"]
    )
    monthly["closing_balance"] = prepared.groupby("month")["closing_balance"].last()
    return monthly.reset_index()


def build_integrated_financial_model(
    projection: pd.DataFrame,
    revenue_schedule: pd.DataFrame | None = None,
    cogs_schedule: pd.DataFrame | None = None,
    operating_expense_schedule: pd.DataFrame | None = None,
    capex_schedule: pd.DataFrame | None = None,
    debt_service_schedule: pd.DataFrame | None = None,
    tax_rate: Decimal = Decimal("0.25"),
) -> pd.DataFrame:
    """Build a transparent monthly P&L, working-capital bridge, and cash view."""
    monthly_cash = monthlyize_projection(projection)
    if monthly_cash.empty:
        return monthly_cash
    months = pd.DatetimeIndex(monthly_cash["month"])
    revenue = _monthly_amount(revenue_schedule, "date", "amount", months)
    cogs = _monthly_amount(cogs_schedule, "date", "amount", months)
    operating_expenses = _monthly_amount(operating_expense_schedule, "date", "amount", months)
    capex = _monthly_amount(capex_schedule, "date", "amount", months)
    debt_service = _monthly_amount(debt_service_schedule, "date", "amount", months)

    model = monthly_cash.set_index("month").copy()
    model["revenue"] = revenue
    model["cogs"] = cogs
    model["gross_profit"] = model["revenue"] - model["cogs"]
    revenue_denominator = model["revenue"].astype(float).where(model["revenue"].astype(float) != 0.0)
    model["gross_margin_pct"] = model["gross_profit"].astype(float).div(revenue_denominator).mul(100).fillna(0.0).round(2)
    model["operating_expenses"] = operating_expenses
    model["ebitda"] = model["gross_profit"] - model["operating_expenses"]
    model["tax_provision"] = model["ebitda"].clip(lower=0.0) * float(tax_rate)
    model["capex"] = capex
    model["debt_service"] = debt_service
    model["cash_before_funding"] = model["closing_balance"]
    model["cash_after_tax_and_capex"] = (
        model["cash_before_funding"] - model["tax_provision"] - model["capex"] - model["debt_service"]
    ).round(2)
    model["ebitda_margin_pct"] = model["ebitda"].astype(float).div(revenue_denominator).mul(100).fillna(0.0).round(2)
    return model.reset_index()


def build_plan_version_comparison(version_frames: dict[str, pd.DataFrame], value_column: str = "closing_balance") -> pd.DataFrame:
    """Align plan versions by month for management variance review."""
    output: pd.DataFrame | None = None
    for version_name, frame in version_frames.items():
        if frame.empty or "month" not in frame.columns or value_column not in frame.columns:
            continue
        current = frame[["month", value_column]].copy()
        current["month"] = pd.to_datetime(current["month"])
        current = current.rename(columns={value_column: version_name})
        output = current if output is None else output.merge(current, on="month", how="outer")
    if output is None:
        return pd.DataFrame(columns=["month"])
    numeric_columns = [column for column in output.columns if column != "month"]
    for column in numeric_columns:
        output[column] = pd.to_numeric(output[column], errors="coerce").fillna(0.0)
    if "approved_budget" in output.columns and "latest_estimate" in output.columns:
        output["latest_estimate_variance"] = output["latest_estimate"] - output["approved_budget"]
    if "actual" in output.columns and "approved_budget" in output.columns:
        output["actual_variance"] = output["actual"] - output["approved_budget"]
    return output.sort_values("month").reset_index(drop=True)
