from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from math import sqrt

import pandas as pd
from statsmodels.tsa.holtwinters import ExponentialSmoothing


@dataclass(slots=True)
class ExponentialSmoothingForecastResult:
    forecast: pd.DataFrame
    mae: Decimal | None
    rmse: Decimal | None
    mape: Decimal | None
    confidence_level: str
    confidence_reason: str


def _to_decimal(value: float | None) -> Decimal | None:
    if value is None or pd.isna(value):
        return None
    return Decimal(str(round(float(value), 4)))


def _confidence(history_points: int, seasonal_periods: int) -> tuple[str, str]:
    if history_points >= seasonal_periods * 3:
        return "high", f"At least three full seasonal cycles ({seasonal_periods} periods) are available."
    if history_points >= seasonal_periods * 2:
        return "medium", f"At least two full seasonal cycles ({seasonal_periods} periods) are available."
    return "low", f"Fewer than two seasonal cycles ({seasonal_periods} periods) are available."


def exponential_smoothing_forecast(
    monthly_series: pd.DataFrame,
    forecast_periods: int,
    trend: str | None = "add",
    seasonal: str | None = None,
    seasonal_periods: int = 12,
) -> ExponentialSmoothingForecastResult:
    ordered = monthly_series.sort_values("date").reset_index(drop=True).copy()
    ordered["date"] = pd.to_datetime(ordered["date"])
    history_points = len(ordered.index)
    confidence_level, confidence_reason = _confidence(history_points, seasonal_periods)

    minimum_points = max(6, seasonal_periods * 2 if seasonal else 6)
    if ordered.empty or history_points < minimum_points:
        return ExponentialSmoothingForecastResult(
            forecast=pd.DataFrame(),
            mae=None,
            rmse=None,
            mape=None,
            confidence_level="low",
            confidence_reason=f"Insufficient data for exponential smoothing. {confidence_reason}",
        )

    series = ordered.set_index("date")["amount"].astype(float)
    series = series.asfreq("MS")
    model = ExponentialSmoothing(
        series,
        trend=trend,
        seasonal=seasonal,
        seasonal_periods=seasonal_periods if seasonal else None,
        initialization_method="estimated",
    )
    fit = model.fit(optimized=True)

    fitted_values = fit.fittedvalues
    aligned_actuals = series.loc[fitted_values.index]
    errors = aligned_actuals - fitted_values
    mae = _to_decimal(errors.abs().mean())
    rmse = _to_decimal(sqrt((errors.pow(2).mean())))
    non_zero_actuals = aligned_actuals[aligned_actuals != 0]
    if non_zero_actuals.empty:
        mape = None
    else:
        mape = _to_decimal(((aligned_actuals.loc[non_zero_actuals.index] - fitted_values.loc[non_zero_actuals.index]).abs() / non_zero_actuals).mean() * 100)

    forecast_values = fit.forecast(forecast_periods)
    next_dates = pd.date_range(start=ordered.iloc[-1]["date"] + pd.offsets.MonthBegin(1), periods=forecast_periods, freq="MS")
    forecast = pd.DataFrame(
        {
            "date": [timestamp.date() for timestamp in next_dates],
            "forecast_amount": [round(float(value), 2) for value in forecast_values],
        }
    )

    return ExponentialSmoothingForecastResult(
        forecast=forecast,
        mae=mae,
        rmse=rmse,
        mape=mape,
        confidence_level=confidence_level,
        confidence_reason=confidence_reason,
    )
