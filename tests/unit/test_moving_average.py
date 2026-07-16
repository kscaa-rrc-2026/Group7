from __future__ import annotations

from decimal import Decimal

import pandas as pd

from msme_cashflow_app.stats.moving_average import moving_average_forecast, prepare_monthly_series


def test_prepare_monthly_series_groups_amounts_by_month() -> None:
    frame = pd.DataFrame(
        [
            {"invoice_date": "2026-01-05", "invoice_amount": 100},
            {"invoice_date": "2026-01-20", "invoice_amount": 150},
            {"invoice_date": "2026-02-10", "invoice_amount": 200},
        ]
    )

    result = prepare_monthly_series(frame, "invoice_date", "invoice_amount")

    assert result.to_dict("records") == [
        {"date": pd.Timestamp("2026-01-01"), "amount": 250},
        {"date": pd.Timestamp("2026-02-01"), "amount": 200},
    ]


def test_moving_average_forecast_returns_forecast_and_error_metrics() -> None:
    monthly_series = pd.DataFrame(
        [
            {"date": pd.Timestamp("2026-01-01"), "amount": 100},
            {"date": pd.Timestamp("2026-02-01"), "amount": 120},
            {"date": pd.Timestamp("2026-03-01"), "amount": 140},
            {"date": pd.Timestamp("2026-04-01"), "amount": 160},
            {"date": pd.Timestamp("2026-05-01"), "amount": 180},
            {"date": pd.Timestamp("2026-06-01"), "amount": 200},
        ]
    )

    result = moving_average_forecast(monthly_series, window=3, forecast_periods=2)

    assert result.forecast.to_dict("records") == [
        {"date": pd.Timestamp("2026-07-01").date(), "forecast_amount": 180.0},
        {"date": pd.Timestamp("2026-08-01").date(), "forecast_amount": 186.67},
    ]
    assert result.mae == Decimal("40.0")
    assert result.rmse == Decimal("40.0")
    assert result.mape == Decimal("22.4074")
