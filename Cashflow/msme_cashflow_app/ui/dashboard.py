from __future__ import annotations

from dataclasses import asdict, is_dataclass
from datetime import date, timedelta
from decimal import Decimal

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from msme_cashflow_app.actions.recommendations import recommend_payment_deferrals, recommend_receipt_actions
from database import SessionLocal
from msme_cashflow_app.assumptions.engine import expand_assumptions_to_daily_schedule, split_assumption_schedules
from msme_cashflow_app.db.repository import (
    list_forecast_runs,
    load_forecast_results,
    persist_bank_statement,
    persist_customer_payment_patterns,
    persist_forecast_run,
    persist_forecast_scenarios,
    persist_forecast_assumptions,
    persist_purchase_register,
    persist_sales_register,
    persist_statistical_forecasts,
    persist_vendor_payment_patterns,
)
from msme_cashflow_app.forecast.base_forecast import (
    build_daily_cashflow_projection,
    prepare_payments_schedule,
    prepare_receipts_schedule,
    summarize_projection,
)
from msme_cashflow_app.imports.loaders import (
    load_and_validate_bank_statement,
    load_and_validate_purchase_register,
    load_and_validate_sales_register,
)
from msme_cashflow_app.reporting.exporters import projection_to_csv_bytes, projection_to_excel_bytes
from msme_cashflow_app.reporting.summary import build_forecast_run_summary
from msme_cashflow_app.scenarios.engine import apply_scenario_to_assumptions, apply_scenario_to_receipts
from msme_cashflow_app.simulator.cash_gap import analyze_cash_gap
from msme_cashflow_app.stats.exponential_smoothing import exponential_smoothing_forecast
from msme_cashflow_app.stats.moving_average import moving_average_forecast, prepare_monthly_series
from msme_cashflow_app.stats.payment_patterns import analyze_customer_payment_patterns, analyze_vendor_payment_patterns
from msme_cashflow_app.ui.theme import action_required, render_product_hero, section_intro


def _records_from_items(items: list[object]) -> list[dict[str, object]]:
    records: list[dict[str, object]] = []
    for item in items:
        if is_dataclass(item):
            records.append(asdict(item))
        else:
            records.append(vars(item))
    return records


def _sample_sales_register() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {"invoice_number": "INV-1001", "invoice_date": "2026-07-01", "customer_name": "Apex Retail", "invoice_amount": 120000, "due_date": "2026-07-15", "amount_received": 20000, "outstanding_amount": 100000},
            {"invoice_number": "INV-1002", "invoice_date": "2026-07-04", "customer_name": "Metro Foods", "invoice_amount": 90000, "due_date": "2026-07-22", "amount_received": 0, "outstanding_amount": 90000},
        ]
    )


def _sample_purchase_register() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {"bill_number": "BILL-2001", "bill_date": "2026-07-03", "vendor_name": "Steel Suppliers", "bill_amount": 65000, "due_date": "2026-07-18", "amount_paid": 10000, "outstanding_amount": 55000},
            {"bill_number": "BILL-2002", "bill_date": "2026-07-07", "vendor_name": "Packaging Co", "bill_amount": 30000, "due_date": "2026-07-25", "amount_paid": 0, "outstanding_amount": 30000},
        ]
    )


def _sample_assumptions() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {"name": "Monthly Rent", "category": "rent", "amount": 45000, "start_date": "2026-07-10", "end_date": "2026-09-10", "frequency": "monthly", "cash_flow_type": "outflow", "probability": 100, "scenario": "expected"},
            {"name": "Future Order Alpha", "category": "future_order", "amount": 150000, "start_date": "2026-08-05", "end_date": "2026-08-05", "frequency": "one_time", "cash_flow_type": "inflow", "probability": 70, "scenario": "expected"},
        ]
    )


def _sample_scenarios() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {"name": "expected", "description": "Historical behavior and weighted orders", "receipt_delay_days": 0, "order_probability_adjustment": 100, "include_non_critical_deferrals": False, "is_default": True},
            {"name": "conservative", "description": "Delayed receipts and lower order probability", "receipt_delay_days": 10, "order_probability_adjustment": 75, "include_non_critical_deferrals": False, "is_default": False},
            {"name": "optimistic", "description": "Earlier receipts and some non-critical deferrals", "receipt_delay_days": -5, "order_probability_adjustment": 110, "include_non_critical_deferrals": True, "is_default": False},
        ]
    )


def _upload_and_validate(label: str, key: str, loader):
    uploaded_file = st.file_uploader(label, type=["csv", "xlsx", "xls"], key=key)
    if uploaded_file is None:
        return None, None
    frame, result = loader(uploaded_file)
    return frame, result


def render_dashboard() -> None:
    st.sidebar.markdown("### Cash Forecast V1")
    st.sidebar.caption("Configure the forecast once, then review each decision workspace.")
    with st.sidebar.expander("1. Data and company", expanded=True):
        use_sample_data = st.toggle("Use sample data", value=True, help="Use the built-in records for a guided demonstration, or switch off to upload operational registers.")
        company_name = st.text_input("Company name", value="Demo MSME", help="Used to identify persisted imports and forecast runs.")
    with st.sidebar.expander("2. Forecast assumptions", expanded=True):
        scenario_name = st.selectbox("Scenario", ["expected", "conservative", "optimistic"], index=0, help="Expected uses base timing; conservative delays receipts; optimistic accelerates receipts and permits selected deferrals.")
        opening_balance = Decimal(str(st.number_input("Opening bank balance", value=250000.0, step=1000.0, help="Unrestricted cash available at the start of the projection.")))
        start_date = st.date_input("Projection start date", value=date.today(), help="First day of the daily cash-flow projection.")
        horizon_days = st.slider("Projection horizon (days)", min_value=30, max_value=120, value=90, step=30, help="Number of daily periods included in the forecast.")
    render_product_hero(
        "V1",
        "Validated cash forecasting",
        "See the cash position before it becomes a problem.",
        "A focused daily projection built from receivables, payables, assumptions and scenario timing.",
        [company_name, scenario_name.title(), f"{horizon_days}-day horizon"],
    )
    tab_labels = ["Forecast models", "Recommendations", "Analytics", "Saved runs"]
    requested_view = str(st.query_params.get("view", "Forecast models"))
    tabs = st.tabs(tab_labels, default=requested_view if requested_view in tab_labels else "Forecast models", key="v1_workspace_tabs")

    if use_sample_data:
        sales_register = _sample_sales_register()
        purchase_register = _sample_purchase_register()
        assumptions = _sample_assumptions()
        scenario_table = _sample_scenarios()
        st.info("Guided sample data is active. Switch it off in Data and company to validate uploaded registers.")
    else:
        action_required("Input needed", "Upload each source register once. The validated data is reused across forecasting, recommendations, analytics and persistence.")
        with st.expander("Upload source registers", expanded=True):
            sales_register, sales_result = _upload_and_validate("Sales register", "sales_register", load_and_validate_sales_register)
            purchase_register, purchase_result = _upload_and_validate("Purchase register", "purchase_register", load_and_validate_purchase_register)
            bank_statement, bank_result = _upload_and_validate("Bank statement", "bank_statement", load_and_validate_bank_statement)
        assumptions = pd.DataFrame(columns=["name", "category", "amount", "start_date", "end_date", "frequency", "cash_flow_type", "probability", "scenario"])
        scenario_table = _sample_scenarios()
        if sales_result is not None:
            if sales_result.is_valid:
                st.success("Sales register validation passed.")
            else:
                st.error("Sales register validation failed.")
                st.dataframe(pd.DataFrame(_records_from_items(sales_result.issues)))
        if purchase_result is not None:
            if purchase_result.is_valid:
                st.success("Purchase register validation passed.")
            else:
                st.error("Purchase register validation failed.")
                st.dataframe(pd.DataFrame(_records_from_items(purchase_result.issues)))
        if bank_result is not None:
            if bank_result.is_valid:
                st.success("Bank statement validation passed.")
            else:
                st.error("Bank statement validation failed.")
                st.dataframe(pd.DataFrame(_records_from_items(bank_result.issues)))

        validation_results = [result for result in [sales_result, purchase_result, bank_result] if result is not None]
        if any(not result.is_valid for result in validation_results):
            action_required("Validation action required", "Correct the listed source-file errors before running the forecast.")
            return

        if sales_register is None or purchase_register is None:
            action_required("Required files missing", "Upload at least the sales and purchase registers, or reactivate sample data.")
            return
        if st.button("Persist validated imports", type="primary"):
            if sales_result and purchase_result and bank_result and sales_result.is_valid and purchase_result.is_valid and bank_result.is_valid:
                session = SessionLocal()
                try:
                    persist_sales_register(session, company_name, "sales_register_upload", sales_register)
                    persist_purchase_register(session, company_name, "purchase_register_upload", purchase_register)
                    persist_bank_statement(session, company_name, "bank_statement_upload", bank_statement)
                finally:
                    session.close()
                st.success("Validated imports were persisted to SQLite.")
            else:
                st.error("Only fully valid uploaded datasets can be persisted.")

    projection_end_date = start_date + timedelta(days=horizon_days - 1)
    adjusted_assumptions = apply_scenario_to_assumptions(assumptions, scenario_name=scenario_name)
    assumption_schedule = expand_assumptions_to_daily_schedule(adjusted_assumptions, start_date, projection_end_date, scenario_name="expected")
    assumption_inflows, assumption_outflows = split_assumption_schedules(assumption_schedule)

    base_receipts = prepare_receipts_schedule(sales_register)
    scenario_receipts = apply_scenario_to_receipts(base_receipts, scenario_name=scenario_name)
    base_payments = prepare_payments_schedule(purchase_register)

    projection = build_daily_cashflow_projection(
        opening_balance=opening_balance,
        start_date=start_date,
        horizon_days=horizon_days,
        receipts_schedule=scenario_receipts,
        payments_schedule=base_payments,
        other_inflows=assumption_inflows,
        other_outflows=assumption_outflows,
    )
    summary = summarize_projection(projection, opening_balance=opening_balance)
    cash_gap = analyze_cash_gap(projection)
    if st.sidebar.button("Save forecast run", type="primary", width="stretch"):
        session = SessionLocal()
        try:
            run_id = persist_forecast_run(session, company_name, scenario_name, projection, opening_balance)
        finally:
            session.close()
        st.sidebar.success(f"Saved forecast run #{run_id}")

    section_intro("Cash outlook", "Forecast at a glance", "Decision signals first; schedules and calculations remain available below.")
    metric_columns = st.columns(6)
    metric_columns[0].metric("Current cash", f"{opening_balance:,.2f}", help="Opening unrestricted bank balance.")
    metric_columns[1].metric("30-day cash", f"{summary.closing_balance_day_30:,.2f}", help="Projected closing cash on day 30.")
    metric_columns[2].metric("60-day cash", f"{summary.closing_balance_day_60:,.2f}", help="Projected closing cash on day 60.")
    metric_columns[3].metric("90-day cash", f"{summary.closing_balance_day_90:,.2f}", help="Projected closing cash on day 90, or the last available day for a shorter horizon.")
    metric_columns[4].metric("Lowest cash", f"{summary.lowest_balance:,.2f}", help="Minimum projected daily closing balance across the selected horizon.")
    metric_columns[5].metric("Funding requirement", f"{cash_gap.total_funding_requirement:,.2f}", help="Cash needed to prevent the forecast balance from falling below zero.")

    secondary_columns = st.columns(4)
    secondary_columns[0].metric("First negative cash date", str(cash_gap.first_negative_cash_date or "None"))
    secondary_columns[1].metric("Negative-cash days", cash_gap.negative_cash_days)
    secondary_columns[2].metric("Expected receipts", f"{summary.total_expected_receipts:,.2f}")
    secondary_columns[3].metric("Expected payments", f"{summary.total_expected_payments:,.2f}")

    chart = go.Figure()
    chart.add_trace(go.Scatter(x=projection["date"], y=projection["closing_balance"], mode="lines", name="Forecast including assumptions"))
    chart.add_trace(go.Scatter(x=projection["date"], y=projection["opening_balance"], mode="lines", name="Base opening balance path", line={"dash": "dot"}))
    chart.update_traces(line={"width": 2.7}, hovertemplate="%{x|%d %b %Y}<br>Cash %{y:,.0f}<extra>%{fullData.name}</extra>")
    chart.update_layout(title=None, xaxis_title=None, yaxis_title="Cash balance", legend={"orientation": "h", "y": 1.08}, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(255,255,255,.72)", hovermode="x unified", margin={"l": 16, "r": 16, "t": 55, "b": 16})
    chart.update_xaxes(showgrid=False)
    chart.update_yaxes(gridcolor="#dce6e1", tickformat=",")
    st.plotly_chart(chart, width="stretch")

    with st.expander("Projection details", expanded=False):
        st.dataframe(projection, use_container_width=True)
        st.download_button(
            label="Download projection as CSV",
            data=projection_to_csv_bytes(projection),
            file_name="cashflow_projection.csv",
            mime="text/csv",
        )
        st.download_button(
            label="Download projection as Excel",
            data=projection_to_excel_bytes(projection),
            file_name="cashflow_projection.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )

    monthly_sales = prepare_monthly_series(
        pd.concat(
            [
                sales_register.assign(invoice_date=pd.to_datetime(sales_register["invoice_date"], errors="coerce")),
                pd.DataFrame(
                    [
                        {"invoice_date": pd.Timestamp("2026-04-01"), "invoice_amount": 80000},
                        {"invoice_date": pd.Timestamp("2026-05-01"), "invoice_amount": 85000},
                        {"invoice_date": pd.Timestamp("2026-06-01"), "invoice_amount": 95000},
                    ]
                ),
            ],
            ignore_index=True,
        ),
        date_column="invoice_date",
        amount_column="invoice_amount",
    )
    moving_average_result = moving_average_forecast(monthly_sales, window=3, forecast_periods=3)
    exponential_smoothing_result = exponential_smoothing_forecast(
        monthly_sales,
        forecast_periods=3,
        trend="add",
        seasonal=None,
        seasonal_periods=12,
    )
    customer_patterns = analyze_customer_payment_patterns(
        sales_register.assign(payment_date=pd.to_datetime(sales_register["due_date"]) + pd.to_timedelta(5, unit="D"))
    )
    vendor_patterns = analyze_vendor_payment_patterns(
        purchase_register.assign(payment_date=pd.to_datetime(purchase_register["due_date"]) + pd.to_timedelta(3, unit="D"))
    )
    with tabs[0]:
        section_intro("Model view", "Statistical forecast", "Use model confidence and error measures as decision support, not as a guarantee of future cash.")
        if moving_average_result.forecast.empty:
            st.warning(moving_average_result.confidence_reason)
        else:
            st.caption(
                f"3-month moving average. Confidence: {moving_average_result.confidence_level}. "
                f"{moving_average_result.confidence_reason} "
                f"MAE={moving_average_result.mae}, RMSE={moving_average_result.rmse}, MAPE={moving_average_result.mape}"
            )
            st.dataframe(moving_average_result.forecast, use_container_width=True)
        if exponential_smoothing_result.forecast.empty:
            st.caption(f"Exponential smoothing unavailable: {exponential_smoothing_result.confidence_reason}")
        else:
            st.caption(
                f"Exponential smoothing. Confidence: {exponential_smoothing_result.confidence_level}. "
                f"{exponential_smoothing_result.confidence_reason} "
                f"MAE={exponential_smoothing_result.mae}, RMSE={exponential_smoothing_result.rmse}, MAPE={exponential_smoothing_result.mape}"
            )
            st.dataframe(exponential_smoothing_result.forecast, use_container_width=True)
        if st.button("Persist assumptions, scenarios, and statistical forecasts"):
            session = SessionLocal()
            try:
                persist_forecast_assumptions(session, company_name, assumptions)
                persist_forecast_scenarios(session, company_name, scenario_table)
                if not moving_average_result.forecast.empty:
                    persist_statistical_forecasts(
                        session,
                        company_name,
                        "sales",
                        "moving_average_3m",
                        moving_average_result.forecast,
                        moving_average_result.confidence_level,
                        moving_average_result.confidence_reason,
                        moving_average_result.mae,
                        moving_average_result.rmse,
                        moving_average_result.mape,
                    )
                if not exponential_smoothing_result.forecast.empty:
                    persist_statistical_forecasts(
                        session,
                        company_name,
                        "sales",
                        "exponential_smoothing",
                        exponential_smoothing_result.forecast,
                        exponential_smoothing_result.confidence_level,
                        exponential_smoothing_result.confidence_reason,
                        exponential_smoothing_result.mae,
                        exponential_smoothing_result.rmse,
                        exponential_smoothing_result.mape,
                    )
            finally:
                session.close()
            st.success("Assumptions, scenarios, and available statistical forecasts were persisted.")

    with tabs[1]:
        section_intro("Decision support", "Cash-gap recommendations", "Ranked collection and payment options are advisory and never applied automatically.")
        receipt_recommendations = recommend_receipt_actions(sales_register, customer_patterns.summary)
        payment_recommendations = recommend_payment_deferrals(purchase_register, vendor_patterns.summary)
        st.caption("Recommendations are ranked only. Nothing is applied automatically.")
        if receipt_recommendations:
            st.write("Receipt actions")
            st.dataframe(pd.DataFrame(_records_from_items(receipt_recommendations)), use_container_width=True)
        if payment_recommendations:
            st.write("Payment actions")
            st.dataframe(pd.DataFrame(_records_from_items(payment_recommendations)), use_container_width=True)
        if not receipt_recommendations and not payment_recommendations:
            st.info("No safe recommendations are available for the current inputs.")

    with tabs[2]:
        section_intro("Payment behavior", "Customer and vendor analytics", "Observed payment timing supports more realistic receipt and payment assumptions.")
        st.write("Customer payment patterns")
        if customer_patterns.summary.empty:
            st.caption(customer_patterns.confidence_reason)
        else:
            st.caption(f"Confidence: {customer_patterns.confidence_level}. {customer_patterns.confidence_reason}")
            st.dataframe(customer_patterns.summary, use_container_width=True)
        st.write("Vendor payment patterns")
        if vendor_patterns.summary.empty:
            st.caption(vendor_patterns.confidence_reason)
        else:
            st.caption(f"Confidence: {vendor_patterns.confidence_level}. {vendor_patterns.confidence_reason}")
            st.dataframe(vendor_patterns.summary, use_container_width=True)
        if st.button("Persist payment behavior analytics"):
            session = SessionLocal()
            try:
                if not customer_patterns.summary.empty:
                    persist_customer_payment_patterns(session, company_name, customer_patterns.summary)
                if not vendor_patterns.summary.empty:
                    persist_vendor_payment_patterns(session, company_name, vendor_patterns.summary)
            finally:
                session.close()
            st.success("Payment pattern analytics were persisted.")

    with tabs[3]:
        section_intro("History", "Saved forecast runs", "Reopen prior projections for comparison and audit support.")
        session = SessionLocal()
        try:
            saved_runs = list_forecast_runs(session, company_name)
        finally:
            session.close()
        if saved_runs.empty:
            st.info("No saved forecast runs yet for this company.")
        else:
            st.dataframe(saved_runs, use_container_width=True)
            selected_run_id = st.selectbox("Saved run", saved_runs["run_id"].tolist(), key="saved_run_id")
            session = SessionLocal()
            try:
                saved_projection = load_forecast_results(session, int(selected_run_id))
            finally:
                session.close()
            if not saved_projection.empty:
                summary = build_forecast_run_summary(saved_projection)
                st.caption(
                    f"Days={summary['days']}, Min balance={summary['min_balance']}, "
                    f"Negative days={summary['negative_days']}, Total receipts={summary['total_receipts']}, "
                    f"Total payments={summary['total_payments']}"
                )
                st.dataframe(saved_projection, use_container_width=True)
