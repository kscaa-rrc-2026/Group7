from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from math import sqrt

import pandas as pd

from msme_cashflow_app.forecast.base_forecast import build_daily_cashflow_projection
from msme_cashflow_app.stats.exponential_smoothing import exponential_smoothing_forecast
from msme_cashflow_app.stats.moving_average import moving_average_forecast, prepare_monthly_series


TWOPLACES = Decimal("0.01")
FIXED_COST_CATEGORIES = {"rent", "utilities", "insurance", "salary", "salaries", "fixed_cost", "fixed_operating_cost"}


@dataclass(slots=True)
class AdvancedForecastBundle:
    metric_name: str
    model_name: str
    forecast: pd.DataFrame
    mae: Decimal | None
    rmse: Decimal | None
    mape: Decimal | None
    history_points: int
    validation_points: int
    confidence_level: str
    confidence_reason: str


def _to_decimal(value: object) -> Decimal | None:
    if value is None or pd.isna(value):
        return None
    return Decimal(str(round(float(value), 4)))


def _confidence_reason(
    history_points: int,
    validation_points: int,
    missing_ratio: float,
    coefficient_of_variation: float,
    mape: Decimal | None,
) -> tuple[str, str]:
    level = "high"
    reasons: list[str] = [f"{history_points} monthly points", f"{validation_points} validation points"]
    if history_points < 12 or validation_points < 3:
        level = "low"
        reasons.append("limited history for validation")
    elif history_points < 24 or validation_points < 6:
        level = "medium"
        reasons.append("moderate history depth")
    if missing_ratio > 0.10:
        level = "low"
        reasons.append(f"missing-data ratio {missing_ratio:.0%}")
    if coefficient_of_variation > 0.50 and level == "high":
        level = "medium"
        reasons.append("volatile history")
    if mape is not None:
        if mape > Decimal("25"):
            level = "low"
            reasons.append(f"MAPE {mape}%")
        elif mape > Decimal("15") and level == "high":
            level = "medium"
            reasons.append(f"MAPE {mape}%")
    return level, ", ".join(reasons) + "."


def _add_prediction_bands(forecast: pd.DataFrame, rmse: Decimal | None) -> pd.DataFrame:
    if forecast.empty:
        return forecast
    band = float(rmse) if rmse is not None else 0.1
    prepared = forecast.copy()
    prepared["expected_value"] = prepared["forecast_amount"].astype(float).round(2)
    prepared["lower_estimate"] = (prepared["expected_value"] - band).clip(lower=0).round(2)
    prepared["upper_estimate"] = (prepared["expected_value"] + band).round(2)
    return prepared


def _bundle_from_forecast_result(
    metric_name: str,
    model_name: str,
    monthly_series: pd.DataFrame,
    result,
    validation_points: int,
) -> AdvancedForecastBundle:
    missing_ratio = 0.0
    if not monthly_series.empty:
        ordered = monthly_series.sort_values("date").copy()
        expected_range = pd.date_range(ordered["date"].min(), ordered["date"].max(), freq="MS")
        missing_ratio = 1 - (len(ordered.index) / max(len(expected_range), 1))
        coefficient_of_variation = float(ordered["amount"].std(ddof=0) / ordered["amount"].mean()) if float(ordered["amount"].mean()) != 0 else 0.0
    else:
        coefficient_of_variation = 0.0

    confidence_level, confidence_reason = _confidence_reason(
        history_points=len(monthly_series.index),
        validation_points=validation_points,
        missing_ratio=missing_ratio,
        coefficient_of_variation=coefficient_of_variation,
        mape=result.mape,
    )
    return AdvancedForecastBundle(
        metric_name=metric_name,
        model_name=model_name,
        forecast=_add_prediction_bands(result.forecast, result.rmse),
        mae=result.mae,
        rmse=result.rmse,
        mape=result.mape,
        history_points=len(monthly_series.index),
        validation_points=validation_points,
        confidence_level=confidence_level if not result.forecast.empty else "low",
        confidence_reason=result.confidence_reason + " " + confidence_reason,
    )


def prepare_fixed_cost_series(assumption_schedule: pd.DataFrame) -> pd.DataFrame:
    if assumption_schedule.empty:
        return pd.DataFrame(columns=["date", "amount"])
    fixed_rows = assumption_schedule.loc[
        (assumption_schedule["cash_flow_type"].astype(str).str.lower() == "outflow")
        & assumption_schedule["category"].astype(str).str.lower().isin(FIXED_COST_CATEGORIES)
    ].copy()
    if fixed_rows.empty:
        return pd.DataFrame(columns=["date", "amount"])
    fixed_rows["date"] = pd.to_datetime(fixed_rows["date"])
    fixed_rows["amount"] = pd.to_numeric(fixed_rows["amount"], errors="coerce")
    fixed_rows["period"] = fixed_rows["date"].dt.to_period("M").dt.to_timestamp()
    monthly = fixed_rows.groupby("period")["amount"].sum().reset_index()
    return monthly.rename(columns={"period": "date"})


def _seasonal_naive_forecast(monthly_series: pd.DataFrame, forecast_periods: int) -> AdvancedForecastBundle:
    ordered = monthly_series.sort_values("date").reset_index(drop=True).copy()
    if ordered.empty or len(ordered.index) < 12:
        return AdvancedForecastBundle(
            metric_name="seasonal_cashflow",
            model_name="seasonal_naive",
            forecast=pd.DataFrame(),
            mae=None,
            rmse=None,
            mape=None,
            history_points=len(ordered.index),
            validation_points=0,
            confidence_level="low",
            confidence_reason="Insufficient history for seasonal cash-flow forecasting.",
        )

    ordered["date"] = pd.to_datetime(ordered["date"])
    ordered["month"] = ordered["date"].dt.month
    month_averages = ordered.groupby("month")["amount"].mean()
    validation = ordered.iloc[12:].copy()
    validation["seasonal_prediction"] = validation["month"].map(month_averages)
    errors = validation["amount"] - validation["seasonal_prediction"]
    mae = _to_decimal(errors.abs().mean())
    rmse = _to_decimal(sqrt((errors.pow(2).mean())))
    non_zero_actuals = validation.loc[validation["amount"] != 0]
    mape = None if non_zero_actuals.empty else _to_decimal(((non_zero_actuals["amount"] - non_zero_actuals["seasonal_prediction"]).abs() / non_zero_actuals["amount"]).mean() * 100)

    next_dates = pd.date_range(start=ordered.iloc[-1]["date"] + pd.offsets.MonthBegin(1), periods=forecast_periods, freq="MS")
    forecast = pd.DataFrame(
        {
            "date": [timestamp.date() for timestamp in next_dates],
            "forecast_amount": [round(float(month_averages.get(timestamp.month, ordered["amount"].mean())), 2) for timestamp in next_dates],
        }
    )
    confidence_level, confidence_reason = _confidence_reason(len(ordered.index), len(validation.index), 0.0, float(ordered["amount"].std(ddof=0) / ordered["amount"].mean()) if float(ordered["amount"].mean()) != 0 else 0.0, mape)
    return AdvancedForecastBundle(
        metric_name="seasonal_cashflow",
        model_name="seasonal_naive",
        forecast=_add_prediction_bands(forecast, rmse),
        mae=mae,
        rmse=rmse,
        mape=mape,
        history_points=len(ordered.index),
        validation_points=len(validation.index),
        confidence_level=confidence_level,
        confidence_reason="Seasonal month-of-year forecast. " + confidence_reason,
    )


def build_extended_statistical_suite(
    sales_register: pd.DataFrame,
    purchase_register: pd.DataFrame,
    assumption_schedule: pd.DataFrame,
    forecast_months: int = 3,
) -> dict[str, list[AdvancedForecastBundle]]:
    sales_monthly = prepare_monthly_series(sales_register, "invoice_date", "invoice_amount")
    purchase_monthly = prepare_monthly_series(purchase_register, "bill_date", "bill_amount")
    fixed_cost_monthly = prepare_fixed_cost_series(assumption_schedule)

    sales_ma = moving_average_forecast(sales_monthly, window=3, forecast_periods=forecast_months)
    sales_es = exponential_smoothing_forecast(sales_monthly, forecast_periods=forecast_months, trend="add", seasonal=None, seasonal_periods=12)
    purchase_ma = moving_average_forecast(purchase_monthly, window=3, forecast_periods=forecast_months)
    purchase_es = exponential_smoothing_forecast(purchase_monthly, forecast_periods=forecast_months, trend="add", seasonal=None, seasonal_periods=12)
    fixed_cost_ma = moving_average_forecast(fixed_cost_monthly, window=3, forecast_periods=forecast_months)

    monthly_net_cash = sales_monthly.rename(columns={"amount": "sales"}).merge(
        purchase_monthly.rename(columns={"amount": "purchases"}),
        on="date",
        how="outer",
    ).merge(
        fixed_cost_monthly.rename(columns={"amount": "fixed_costs"}),
        on="date",
        how="outer",
    ).fillna(0.0)
    monthly_net_cash["amount"] = monthly_net_cash["sales"] - monthly_net_cash["purchases"] - monthly_net_cash["fixed_costs"]
    seasonal_bundle = _seasonal_naive_forecast(monthly_net_cash[["date", "amount"]], forecast_months)

    return {
        "sales": [
            _bundle_from_forecast_result("sales", "moving_average_3m", sales_monthly, sales_ma, max(len(sales_monthly.index) - 3, 0)),
            _bundle_from_forecast_result("sales", "exponential_smoothing", sales_monthly, sales_es, max(len(sales_monthly.index) - 6, 0)),
        ],
        "purchases": [
            _bundle_from_forecast_result("purchases", "moving_average_3m", purchase_monthly, purchase_ma, max(len(purchase_monthly.index) - 3, 0)),
            _bundle_from_forecast_result("purchases", "exponential_smoothing", purchase_monthly, purchase_es, max(len(purchase_monthly.index) - 6, 0)),
        ],
        "fixed_cost_growth": [
            _bundle_from_forecast_result("fixed_cost_growth", "moving_average_3m", fixed_cost_monthly, fixed_cost_ma, max(len(fixed_cost_monthly.index) - 3, 0)),
        ],
        "seasonal_cashflow": [seasonal_bundle],
    }


def select_best_bundle(bundles: list[AdvancedForecastBundle]) -> AdvancedForecastBundle | None:
    available = [bundle for bundle in bundles if not bundle.forecast.empty]
    if not available:
        return None
    return min(available, key=lambda bundle: (float(bundle.mape) if bundle.mape is not None else 9999.0, float(bundle.rmse) if bundle.rmse is not None else 9999.0))


def _monthly_forecast_to_daily_schedule(forecast: pd.DataFrame, amount_column: str, category: str, reference_prefix: str) -> pd.DataFrame:
    if forecast.empty:
        return pd.DataFrame(columns=["date", "amount", "reference", "category"])

    rows: list[dict[str, object]] = []
    for row in forecast.to_dict("records"):
        month_start = pd.Timestamp(row["date"])
        days_in_month = month_start.days_in_month
        daily_amount = Decimal(str(row[amount_column])) / Decimal(str(days_in_month))
        for offset in range(days_in_month):
            rows.append(
                {
                    "date": (month_start + pd.Timedelta(days=offset)).date(),
                    "amount": daily_amount.quantize(TWOPLACES),
                    "reference": f"{reference_prefix}_{month_start.strftime('%Y%m')}",
                    "category": category,
                }
            )
    return pd.DataFrame(rows)


def build_statistical_projection(
    opening_balance: Decimal,
    start_date: date,
    horizon_days: int,
    suite: dict[str, list[AdvancedForecastBundle]],
) -> tuple[pd.DataFrame, dict[str, str]]:
    selected_sales = select_best_bundle(suite.get("sales", []))
    selected_purchases = select_best_bundle(suite.get("purchases", []))
    selected_fixed_costs = select_best_bundle(suite.get("fixed_cost_growth", []))
    selected_seasonal = select_best_bundle(suite.get("seasonal_cashflow", []))

    receipts = _monthly_forecast_to_daily_schedule(
        selected_sales.forecast if selected_sales is not None else pd.DataFrame(),
        "expected_value",
        "statistical_sales",
        "stat_sales",
    )
    purchase_payments = _monthly_forecast_to_daily_schedule(
        selected_purchases.forecast if selected_purchases is not None else pd.DataFrame(),
        "expected_value",
        "statistical_purchases",
        "stat_purchase",
    )
    fixed_cost_payments = _monthly_forecast_to_daily_schedule(
        selected_fixed_costs.forecast if selected_fixed_costs is not None else pd.DataFrame(),
        "expected_value",
        "statistical_fixed_costs",
        "stat_fixed",
    )
    payments = pd.concat([purchase_payments, fixed_cost_payments], ignore_index=True) if not purchase_payments.empty or not fixed_cost_payments.empty else pd.DataFrame(columns=["date", "amount"])

    seasonal_inflows = pd.DataFrame(columns=["date", "amount"])
    seasonal_outflows = pd.DataFrame(columns=["date", "amount"])
    if selected_seasonal is not None and not selected_seasonal.forecast.empty:
        seasonal_schedule = _monthly_forecast_to_daily_schedule(selected_seasonal.forecast, "expected_value", "seasonal_cashflow", "seasonal")
        positive = seasonal_schedule.loc[seasonal_schedule["amount"] > 0, ["date", "amount"]].copy()
        negative = seasonal_schedule.loc[seasonal_schedule["amount"] < 0, ["date", "amount"]].copy()
        positive["amount"] = positive["amount"].abs()
        negative["amount"] = negative["amount"].abs()
        seasonal_inflows = positive
        seasonal_outflows = negative

    projection = build_daily_cashflow_projection(
        opening_balance=opening_balance,
        start_date=start_date,
        horizon_days=horizon_days,
        receipts_schedule=receipts[["date", "amount"]] if not receipts.empty else pd.DataFrame(columns=["date", "amount"]),
        payments_schedule=payments[["date", "amount"]] if not payments.empty else pd.DataFrame(columns=["date", "amount"]),
        other_inflows=seasonal_inflows,
        other_outflows=seasonal_outflows,
    )
    selected_models = {
        "sales": "none" if selected_sales is None else selected_sales.model_name,
        "purchases": "none" if selected_purchases is None else selected_purchases.model_name,
        "fixed_cost_growth": "none" if selected_fixed_costs is None else selected_fixed_costs.model_name,
        "seasonal_cashflow": "none" if selected_seasonal is None else selected_seasonal.model_name,
    }
    return projection, selected_models
