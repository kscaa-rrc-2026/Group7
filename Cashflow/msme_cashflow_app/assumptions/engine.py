from __future__ import annotations

from datetime import date
from decimal import Decimal

import pandas as pd
from dateutil.relativedelta import relativedelta


TWOPLACES = Decimal("0.01")


def _to_decimal(value: object) -> Decimal:
    return Decimal(str(value or 0)).quantize(TWOPLACES)


def _normalize_probability(value: object) -> Decimal:
    probability = Decimal(str(value or 100))
    return (probability / Decimal("100")).quantize(Decimal("0.0001"))


def _generate_occurrence_dates(start_date: date, end_date: date, frequency: str) -> list[date]:
    if end_date < start_date:
        return []

    normalized_frequency = str(frequency).strip().lower()
    current = start_date
    dates: list[date] = []

    while current <= end_date:
        dates.append(current)
        if normalized_frequency == "one_time":
            break
        if normalized_frequency == "daily":
            current += relativedelta(days=1)
        elif normalized_frequency == "weekly":
            current += relativedelta(weeks=1)
        elif normalized_frequency == "monthly":
            current += relativedelta(months=1)
        elif normalized_frequency == "quarterly":
            current += relativedelta(months=3)
        elif normalized_frequency == "annual":
            current += relativedelta(years=1)
        else:
            raise ValueError(f"Unsupported frequency: {frequency}")

    return dates


def expand_assumptions_to_daily_schedule(
    assumptions: pd.DataFrame,
    projection_start_date: date,
    projection_end_date: date,
    scenario_name: str = "expected",
) -> pd.DataFrame:
    if assumptions.empty:
        return pd.DataFrame(columns=["date", "amount", "name", "category", "cash_flow_type"])

    rows: list[dict[str, object]] = []
    for assumption in assumptions.to_dict("records"):
        assumption_scenario = str(assumption.get("scenario", "expected")).strip().lower()
        if assumption_scenario not in {scenario_name.lower(), "all", ""}:
            continue

        start_date = max(pd.Timestamp(assumption["start_date"]).date(), projection_start_date)
        raw_end_date = assumption.get("end_date")
        end_date = projection_end_date if pd.isna(raw_end_date) else min(pd.Timestamp(raw_end_date).date(), projection_end_date)
        amount = _to_decimal(assumption["amount"])
        probability = _normalize_probability(assumption.get("probability", 100))
        cash_flow_type = str(assumption["cash_flow_type"]).strip().lower()

        if cash_flow_type not in {"inflow", "outflow"}:
            raise ValueError(f"Unsupported cash flow type: {cash_flow_type}")

        effective_amount = amount
        if str(assumption.get("category", "")).strip().lower() in {"future_order", "future_orders", "future_sales"}:
            effective_amount = (amount * probability).quantize(TWOPLACES)

        for occurrence_date in _generate_occurrence_dates(start_date, end_date, assumption["frequency"]):
            rows.append(
                {
                    "date": occurrence_date,
                    "amount": effective_amount,
                    "name": assumption["name"],
                    "category": assumption["category"],
                    "cash_flow_type": cash_flow_type,
                }
            )

    return pd.DataFrame(rows, columns=["date", "amount", "name", "category", "cash_flow_type"])


def build_capex_schedule(capex_items: pd.DataFrame, projection_start_date: date, projection_end_date: date) -> pd.DataFrame:
    if capex_items.empty:
        return pd.DataFrame(columns=["date", "amount", "name", "category", "cash_flow_type"])

    rows: list[dict[str, object]] = []
    for item in capex_items.to_dict("records"):
        payment_date = pd.Timestamp(item["expected_payment_date"]).date()
        if projection_start_date <= payment_date <= projection_end_date:
            rows.append(
                {
                    "date": payment_date,
                    "amount": _to_decimal(item["amount"]),
                    "name": item["asset_name"],
                    "category": "capital_expenditure",
                    "cash_flow_type": "outflow",
                }
            )

    return pd.DataFrame(rows, columns=["date", "amount", "name", "category", "cash_flow_type"])


def split_assumption_schedules(schedule: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    if schedule.empty:
        empty = pd.DataFrame(columns=["date", "amount"])
        return empty, empty

    inflows = schedule.loc[schedule["cash_flow_type"] == "inflow", ["date", "amount"]].copy()
    outflows = schedule.loc[schedule["cash_flow_type"] == "outflow", ["date", "amount"]].copy()
    return inflows, outflows
