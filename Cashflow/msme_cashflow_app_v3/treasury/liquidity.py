from __future__ import annotations

from datetime import date

import pandas as pd


def build_weekly_liquidity_forecast(
    daily_projection: pd.DataFrame,
    minimum_cash_buffer: float,
    available_facility: float,
) -> pd.DataFrame:
    if daily_projection.empty:
        return pd.DataFrame()
    prepared = daily_projection.copy()
    prepared["date"] = pd.to_datetime(prepared["date"])
    for column in ["expected_receipts", "other_inflows", "expected_payments", "other_outflows", "closing_balance"]:
        prepared[column] = pd.to_numeric(prepared.get(column, 0), errors="coerce").fillna(0.0)
    prepared["week"] = prepared["date"].dt.to_period("W-SUN").apply(lambda period: period.start_time)
    weekly = prepared.groupby("week").agg(
        receipts=("expected_receipts", "sum"),
        other_inflows=("other_inflows", "sum"),
        payments=("expected_payments", "sum"),
        other_outflows=("other_outflows", "sum"),
        closing_balance=("closing_balance", "last"),
    ).reset_index()
    weekly["net_cash_movement"] = weekly["receipts"] + weekly["other_inflows"] - weekly["payments"] - weekly["other_outflows"]
    weekly["minimum_cash_buffer"] = float(minimum_cash_buffer)
    weekly["liquidity_gap"] = (weekly["minimum_cash_buffer"] - weekly["closing_balance"]).clip(lower=0.0)
    weekly["facility_available"] = float(available_facility)
    weekly["unfunded_gap"] = (weekly["liquidity_gap"] - weekly["facility_available"]).clip(lower=0.0)
    weekly["status"] = weekly.apply(lambda row: "breach" if row["unfunded_gap"] > 0 else ("draw facility" if row["liquidity_gap"] > 0 else "within buffer"), axis=1)
    return weekly.round(2)


def build_funding_waterfall(total_need: float, sources: pd.DataFrame) -> pd.DataFrame:
    if sources.empty:
        return pd.DataFrame(columns=["source", "available", "draw", "remaining_need", "cost_pct", "approval_status"])
    prepared = sources.copy()
    prepared["available"] = pd.to_numeric(prepared["available"], errors="coerce").fillna(0.0).clip(lower=0.0)
    prepared["cost_pct"] = pd.to_numeric(prepared.get("cost_pct", 0), errors="coerce").fillna(0.0)
    prepared["priority"] = pd.to_numeric(prepared.get("priority", 999), errors="coerce").fillna(999)
    prepared = prepared.sort_values(["priority", "cost_pct"]).reset_index(drop=True)
    remaining = max(float(total_need), 0.0)
    rows: list[dict[str, object]] = []
    for row in prepared.to_dict("records"):
        draw = min(float(row["available"]), remaining)
        remaining -= draw
        rows.append(
            {
                "source": row.get("source", "Unnamed source"),
                "available": round(float(row["available"]), 2),
                "draw": round(draw, 2),
                "remaining_need": round(remaining, 2),
                "cost_pct": round(float(row["cost_pct"]), 2),
                "approval_status": row.get("approval_status", "pending"),
            }
        )
    return pd.DataFrame(rows)


def build_debt_schedule(
    start_date: date,
    months: pd.DatetimeIndex,
    opening_principal: float,
    annual_interest_rate_pct: float,
    monthly_repayment: float,
    additional_draw: float = 0.0,
) -> pd.DataFrame:
    principal = max(float(opening_principal), 0.0)
    monthly_rate = max(float(annual_interest_rate_pct), 0.0) / 100.0 / 12.0
    rows: list[dict[str, object]] = []
    for index, month in enumerate(months):
        draw = float(additional_draw) if index == 0 else 0.0
        interest = (principal + draw) * monthly_rate
        repayment = min(principal + draw, max(float(monthly_repayment), 0.0))
        closing = principal + draw - repayment
        rows.append(
            {
                "month": month,
                "opening_principal": round(principal, 2),
                "additional_draw": round(draw, 2),
                "interest_expense": round(interest, 2),
                "principal_repayment": round(repayment, 2),
                "closing_principal": round(closing, 2),
            }
        )
        principal = closing
    return pd.DataFrame(rows)


def evaluate_covenants(
    monthly_financials: pd.DataFrame,
    debt_schedule: pd.DataFrame,
    minimum_cash: float,
    maximum_leverage: float,
    minimum_interest_cover: float,
) -> pd.DataFrame:
    if monthly_financials.empty:
        return pd.DataFrame()
    output = monthly_financials[["month", "ebitda", "closing_balance"]].copy()
    debt = debt_schedule[["month", "closing_principal", "interest_expense"]] if not debt_schedule.empty else pd.DataFrame({"month": output["month"], "closing_principal": 0.0, "interest_expense": 0.0})
    output = output.merge(debt, on="month", how="left").fillna(0.0)
    output["leverage"] = output["closing_principal"] / output["ebitda"].clip(lower=1.0)
    output["interest_cover"] = output["ebitda"] / output["interest_expense"].clip(lower=1.0)
    output["cash_test"] = output["closing_balance"] >= float(minimum_cash)
    output["leverage_test"] = output["leverage"] <= float(maximum_leverage)
    output["interest_cover_test"] = output["interest_cover"] >= float(minimum_interest_cover)
    output["status"] = output[["cash_test", "leverage_test", "interest_cover_test"]].all(axis=1).map({True: "pass", False: "breach"})
    return output.round(2)
