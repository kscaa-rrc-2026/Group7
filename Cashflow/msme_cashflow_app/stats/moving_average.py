from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from math import sqrt

import pandas as pd


@dataclass(slots=True)
class MovingAverageForecastResult:
    forecast: pd.DataFrame
    mae: Decimal | None
    rmse: Decimal | None
    mape: Decimal | None
    confidence_level: str
    confidence_reason: str


def _to_decimal(value: float | int | None) -> Decimal | None:
    if value is None or pd.isna(value):
        return None
    return Decimal(str(round(float(value), 4)))


def _confidence(history_points: int) -> tuple[str, str]:
    if history_points >= 24:
        return "high", "At least 24 historical monthly points are available."
    if history_points >= 12:
        return "medium", "Between 12 and 23 historical monthly points are available."
    return "low", "Fewer than 12 historical monthly points are available."


def prepare_monthly_series(frame: pd.DataFrame, date_column: str, amount_column: str) -> pd.DataFrame:
    prepared = frame.copy()
    prepared[date_column] = pd.to_datetime(prepared[date_column], errors="coerce")
    prepared[amount_column] = pd.to_numeric(prepared[amount_column], errors="coerce")
    prepared = prepared.dropna(subset=[date_column, amount_column])
    prepared["period"] = prepared[date_column].dt.to_period("M").dt.to_timestamp()
    monthly = prepared.groupby("period")[amount_column].sum().reset_index()
    return monthly.rename(columns={"period": "date", amount_column: "amount"})


def moving_average_forecast(
    monthly_series: pd.DataFrame,
    window: int,
    forecast_periods: int,
) -> MovingAverageForecastResult:
    if window not in {3, 6, 12}:
        raise ValueError("Moving average window must be one of 3, 6, or 12 months.")
    if monthly_series.empty or len(monthly_series.index) < window:
        confidence_level, confidence_reason = _confidence(len(monthly_series.index))
        return MovingAverageForecastResult(
            forecast=pd.DataFrame(),
            mae=None,
            rmse=None,
            mape=None,
            confidence_level="low",
            confidence_reason=f"Insufficient data for a {window}-month moving average. {confidence_reason}",
        )

    ordered = monthly_series.sort_values("date").reset_index(drop=True).copy()
    ordered["rolling_forecast"] = ordered["amount"].rolling(window=window).mean().shift(1)

    validation = ordered.dropna(subset=["rolling_forecast"]).copy()
    if validation.empty:
        mae = rmse = mape = None
    else:
        errors = validation["amount"] - validation["rolling_forecast"]
        mae = _to_decimal(errors.abs().mean())
        rmse = _to_decimal(sqrt((errors.pow(2).mean())))
        non_zero_actuals = validation.loc[validation["amount"] != 0].copy()
        if non_zero_actuals.empty:
            mape = None
        else:
            mape = _to_decimal(((non_zero_actuals["amount"] - non_zero_actuals["rolling_forecast"]).abs() / non_zero_actuals["amount"]).mean() * 100)

    history = ordered["amount"].tolist()
    future_rows: list[dict[str, object]] = []
    next_date = pd.Timestamp(ordered.iloc[-1]["date"]) + pd.offsets.MonthBegin(1)
    for _ in range(forecast_periods):
        next_value = sum(history[-window:]) / window
        future_rows.append({"date": next_date.date(), "forecast_amount": round(float(next_value), 2)})
        history.append(next_value)
        next_date = next_date + pd.offsets.MonthBegin(1)

    confidence_level, confidence_reason = _confidence(len(ordered.index))
    return MovingAverageForecastResult(
        forecast=pd.DataFrame(future_rows),
        mae=mae,
        rmse=rmse,
        mape=mape,
        confidence_level=confidence_level,
        confidence_reason=confidence_reason,
    )
