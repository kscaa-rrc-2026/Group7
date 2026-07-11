from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

import pandas as pd


TWOPLACES = Decimal("0.01")


@dataclass(slots=True)
class BaseForecastSummary:
    opening_balance: Decimal
    closing_balance_day_30: Decimal
    closing_balance_day_60: Decimal
    closing_balance_day_90: Decimal
    lowest_balance: Decimal
    first_negative_cash_date: date | None
    total_expected_receipts: Decimal
    total_expected_payments: Decimal


def _to_decimal(value: object) -> Decimal:
    return Decimal(str(value or 0)).quantize(TWOPLACES)


def _build_projection_frame(start_date: date, horizon_days: int) -> pd.DataFrame:
    dates = [start_date + timedelta(days=offset) for offset in range(horizon_days)]
    return pd.DataFrame(
        {
            "date": dates,
            "expected_receipts": [Decimal("0.00")] * horizon_days,
            "other_inflows": [Decimal("0.00")] * horizon_days,
            "expected_payments": [Decimal("0.00")] * horizon_days,
            "other_outflows": [Decimal("0.00")] * horizon_days,
        }
    )


def _apply_daily_amounts(projection: pd.DataFrame, cash_flows: pd.DataFrame, date_column: str, amount_column: str, target_column: str) -> None:
    if cash_flows.empty:
        return

    grouped = cash_flows.groupby(date_column, dropna=True)[amount_column].sum()
    amount_lookup = {pd.Timestamp(key).date(): _to_decimal(value) for key, value in grouped.items()}
    projection[target_column] = projection["date"].map(lambda current_date: amount_lookup.get(current_date, Decimal("0.00")))


def prepare_receipts_schedule(sales_register: pd.DataFrame) -> pd.DataFrame:
    if sales_register.empty:
        return pd.DataFrame(columns=["date", "amount", "reference"])

    prepared = sales_register.copy()
    prepared["date"] = pd.to_datetime(prepared["due_date"]).dt.date
    prepared["amount"] = prepared["outstanding_amount"].apply(_to_decimal)
    prepared["reference"] = prepared["invoice_number"].astype(str)
    return prepared.loc[prepared["amount"] > 0, ["date", "amount", "reference"]]


def prepare_payments_schedule(purchase_register: pd.DataFrame) -> pd.DataFrame:
    if purchase_register.empty:
        return pd.DataFrame(columns=["date", "amount", "reference"])

    prepared = purchase_register.copy()
    prepared["date"] = pd.to_datetime(prepared["due_date"]).dt.date
    prepared["amount"] = prepared["outstanding_amount"].apply(_to_decimal)
    prepared["reference"] = prepared["bill_number"].astype(str)
    return prepared.loc[prepared["amount"] > 0, ["date", "amount", "reference"]]


def build_daily_cashflow_projection(
    opening_balance: Decimal | int | float | str,
    start_date: date,
    horizon_days: int,
    receipts_schedule: pd.DataFrame | None = None,
    payments_schedule: pd.DataFrame | None = None,
    other_inflows: pd.DataFrame | None = None,
    other_outflows: pd.DataFrame | None = None,
) -> pd.DataFrame:
    projection = _build_projection_frame(start_date=start_date, horizon_days=horizon_days)
    projection["opening_balance"] = [Decimal("0.00")] * horizon_days
    projection["closing_balance"] = [Decimal("0.00")] * horizon_days

    receipts = receipts_schedule if receipts_schedule is not None else pd.DataFrame(columns=["date", "amount"])
    payments = payments_schedule if payments_schedule is not None else pd.DataFrame(columns=["date", "amount"])
    inflows = other_inflows if other_inflows is not None else pd.DataFrame(columns=["date", "amount"])
    outflows = other_outflows if other_outflows is not None else pd.DataFrame(columns=["date", "amount"])

    _apply_daily_amounts(projection, receipts, "date", "amount", "expected_receipts")
    _apply_daily_amounts(projection, payments, "date", "amount", "expected_payments")
    _apply_daily_amounts(projection, inflows, "date", "amount", "other_inflows")
    _apply_daily_amounts(projection, outflows, "date", "amount", "other_outflows")

    running_balance = _to_decimal(opening_balance)
    for index in projection.index:
        projection.at[index, "opening_balance"] = running_balance
        closing_balance = (
            running_balance
            + projection.at[index, "expected_receipts"]
            + projection.at[index, "other_inflows"]
            - projection.at[index, "expected_payments"]
            - projection.at[index, "other_outflows"]
        ).quantize(TWOPLACES)
        projection.at[index, "closing_balance"] = closing_balance
        running_balance = closing_balance

    return projection[
        [
            "date",
            "opening_balance",
            "expected_receipts",
            "other_inflows",
            "expected_payments",
            "other_outflows",
            "closing_balance",
        ]
    ]


def summarize_projection(projection: pd.DataFrame, opening_balance: Decimal | int | float | str) -> BaseForecastSummary:
    lowest_row = projection.loc[projection["closing_balance"].idxmin()]
    negative_rows = projection.loc[projection["closing_balance"] < 0]

    def balance_on_day(day_number: int) -> Decimal:
        if len(projection.index) >= day_number:
            return projection.iloc[day_number - 1]["closing_balance"]
        return projection.iloc[-1]["closing_balance"]

    return BaseForecastSummary(
        opening_balance=_to_decimal(opening_balance),
        closing_balance_day_30=balance_on_day(30),
        closing_balance_day_60=balance_on_day(60),
        closing_balance_day_90=balance_on_day(90),
        lowest_balance=lowest_row["closing_balance"],
        first_negative_cash_date=None if negative_rows.empty else negative_rows.iloc[0]["date"],
        total_expected_receipts=sum(projection["expected_receipts"], start=Decimal("0.00")).quantize(TWOPLACES),
        total_expected_payments=sum(projection["expected_payments"], start=Decimal("0.00")).quantize(TWOPLACES),
    )
