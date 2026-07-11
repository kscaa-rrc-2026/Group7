from __future__ import annotations

import pandas as pd

from msme_cashflow_app.stats.exponential_smoothing import exponential_smoothing_forecast


def test_exponential_smoothing_returns_low_confidence_when_data_is_insufficient() -> None:
    monthly_series = pd.DataFrame(
        [
            {"date": pd.Timestamp("2026-01-01"), "amount": 100},
            {"date": pd.Timestamp("2026-02-01"), "amount": 120},
            {"date": pd.Timestamp("2026-03-01"), "amount": 130},
        ]
    )

    result = exponential_smoothing_forecast(monthly_series, forecast_periods=2, trend="add", seasonal=None, seasonal_periods=12)

    assert result.forecast.empty
    assert result.confidence_level == "low"


def test_exponential_smoothing_returns_forecast_and_error_metrics() -> None:
    monthly_series = pd.DataFrame(
        [
            {"date": pd.Timestamp("2025-01-01"), "amount": 100},
            {"date": pd.Timestamp("2025-02-01"), "amount": 105},
            {"date": pd.Timestamp("2025-03-01"), "amount": 110},
            {"date": pd.Timestamp("2025-04-01"), "amount": 120},
            {"date": pd.Timestamp("2025-05-01"), "amount": 125},
            {"date": pd.Timestamp("2025-06-01"), "amount": 130},
            {"date": pd.Timestamp("2025-07-01"), "amount": 140},
            {"date": pd.Timestamp("2025-08-01"), "amount": 145},
        ]
    )

    result = exponential_smoothing_forecast(monthly_series, forecast_periods=2, trend="add", seasonal=None, seasonal_periods=12)

    assert len(result.forecast.index) == 2
    assert result.mae is not None
    assert result.rmse is not None
