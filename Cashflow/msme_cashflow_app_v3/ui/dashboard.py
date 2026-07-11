from __future__ import annotations

import os
from dataclasses import asdict
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from msme_cashflow_app.assumptions.engine import expand_assumptions_to_daily_schedule, split_assumption_schedules
from msme_cashflow_app.forecast.base_forecast import build_daily_cashflow_projection, prepare_payments_schedule, prepare_receipts_schedule
from msme_cashflow_app.imports.loaders import load_and_validate_bank_statement, load_and_validate_purchase_register, load_and_validate_sales_register
from msme_cashflow_app_v2.actions.workflow import CashGapActionRecord, actions_to_frame, frame_to_actions, make_action_record, summarize_cash_impact
from msme_cashflow_app_v2.stats.advanced import build_extended_statistical_suite, build_statistical_projection, select_best_bundle
from msme_cashflow_app_v3.db.repository import approve_plan_version, freeze_plan_version, list_plan_versions, record_governance_event, save_plan_version
from msme_cashflow_app_v3.governance.controls import build_variance_table, run_plan_controls
from msme_cashflow_app_v3.governance.enterprise import (
    build_aging_report,
    build_concentration_report,
    build_management_recommendations,
    build_reverse_stress_test,
    build_risk_register,
    build_sensitivity_matrix,
    calculate_cash_runway,
)
from msme_cashflow_app_v3.manufacturing.engine import ManufacturingDrivers, build_manufacturing_plan
from msme_cashflow_app_v3.planning.calendar import PlanningCalendar
from msme_cashflow_app_v3.planning.model import build_integrated_financial_model, monthlyize_projection
from msme_cashflow_app_v3.planning.working_capital import build_working_capital_projection, calculate_working_capital_metrics
from msme_cashflow_app_v3.treasury.liquidity import build_debt_schedule, build_funding_waterfall, build_weekly_liquidity_forecast, evaluate_covenants
from msme_cashflow_app_v3.ui.theme import action_required, render_hero, section_intro


TWOPLACES = Decimal("0.01")
FIXED_COST_CATEGORIES = {"rent", "utilities", "insurance", "salary", "salaries", "fixed_cost", "fixed_operating_cost"}


def _store_path() -> Path:
    return Path(os.environ.get("MSME_CASHFLOW_V3_STORE", Path("data") / "msme_cashflow_v3.db"))


def _sample_path(filename: str) -> Path:
    return Path(__file__).resolve().parents[2] / "sample_data_v2" / filename


def _load_source(filename: str, loader):
    path = _sample_path(filename)
    if path.exists():
        frame, result = loader(path)
        if result.is_valid:
            return frame, result
    return pd.DataFrame(), None


def _load_inputs() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, list[str]]:
    with st.sidebar.expander("1. Data source", expanded=True):
        source_mode = st.radio(
            "Input source",
            ["Validated sample set", "Upload registers"],
            key="v3_source_mode",
            help="Use the sample set for a guided demo, or upload all three operational registers for a live planning run.",
        )
    if source_mode == "Validated sample set":
        sales, sales_result = _load_source("Sales_Register_Sample_60.xlsx", load_and_validate_sales_register)
        purchases, purchase_result = _load_source("Purchase_Register_Sample_60.xlsx", load_and_validate_purchase_register)
        bank, bank_result = _load_source("Bank_Statement_Sample_60.xlsx", load_and_validate_bank_statement)
        if sales.empty or purchases.empty or bank.empty:
            action_required("Input needed", "The bundled files are unavailable. Select Upload registers and provide all three source files.")
            return pd.DataFrame(), pd.DataFrame(), pd.DataFrame(), []
        return sales, purchases, bank, ["Bundled sales register", "Bundled purchase register", "Bundled bank statement"]

    with st.sidebar.expander("Upload source files", expanded=True):
        st.caption("Upload once. The same validated data drives every workspace.")
        sales_file = st.file_uploader("Sales register", type=["xlsx", "xls", "csv"], key="v3_sales_upload", help="Open invoices and collection dates used for receipts, AR ageing and customer concentration.")
        purchase_file = st.file_uploader("Purchase register", type=["xlsx", "xls", "csv"], key="v3_purchase_upload", help="Open supplier bills and payment dates used for outflows, AP ageing and supplier concentration.")
        bank_file = st.file_uploader("Bank statement", type=["xlsx", "xls", "csv"], key="v3_bank_upload", help="Transaction history and closing balance used to establish opening liquidity and validate the cash roll-forward.")
    if not sales_file or not purchase_file or not bank_file:
        action_required("Three files required", "Upload the sales register, purchase register and bank statement once to unlock the full planning workspace.")
        return pd.DataFrame(), pd.DataFrame(), pd.DataFrame(), []
    sales, sales_result = load_and_validate_sales_register(sales_file)
    purchases, purchase_result = load_and_validate_purchase_register(purchase_file)
    bank, bank_result = load_and_validate_bank_statement(bank_file)
    issues: list[str] = []
    for label, result in [("Sales", sales_result), ("Purchase", purchase_result), ("Bank", bank_result)]:
        if not result.is_valid:
            issues.append(f"{label} validation failed: {len(result.issues)} issue(s)")
    if issues:
        st.error("Uploaded registers failed validation. Correct the files before running the plan.")
        for issue in issues:
            st.warning(issue)
        return pd.DataFrame(), pd.DataFrame(), pd.DataFrame(), issues
    return sales, purchases, bank, ["Uploaded sales, purchase, and bank registers"]


def _default_assumptions(as_of_date: date) -> pd.DataFrame:
    end_date = as_of_date + timedelta(days=364)
    rows = [
        {"name": "Factory rent", "category": "rent", "amount": 45000, "start_date": as_of_date, "end_date": end_date, "frequency": "monthly", "cash_flow_type": "outflow", "probability": 100, "confidence_level": "high", "scenario": "expected", "notes": "Mandatory fixed cost"},
        {"name": "Factory utilities", "category": "utilities", "amount": 22000, "start_date": as_of_date, "end_date": end_date, "frequency": "monthly", "cash_flow_type": "outflow", "probability": 100, "confidence_level": "medium", "scenario": "expected", "notes": "Energy-sensitive operating cost"},
        {"name": "Salary run", "category": "salary", "amount": 90000, "start_date": as_of_date, "end_date": end_date, "frequency": "monthly", "cash_flow_type": "outflow", "probability": 100, "confidence_level": "high", "scenario": "expected", "notes": "Protected payroll"},
        {"name": "Tax provision", "category": "tax", "amount": 35000, "start_date": as_of_date + timedelta(days=20), "end_date": end_date, "frequency": "quarterly", "cash_flow_type": "outflow", "probability": 100, "confidence_level": "medium", "scenario": "expected", "notes": "Review against tax calendar"},
        {"name": "Maintenance capex", "category": "capital_expenditure", "amount": 120000, "start_date": as_of_date + timedelta(days=75), "end_date": as_of_date + timedelta(days=75), "frequency": "one_time", "cash_flow_type": "outflow", "probability": 100, "confidence_level": "medium", "scenario": "expected", "notes": "Approval-controlled"},
        {"name": "Customer deposits", "category": "future_order", "amount": 160000, "start_date": as_of_date + timedelta(days=45), "end_date": end_date, "frequency": "quarterly", "cash_flow_type": "inflow", "probability": 60, "confidence_level": "low", "scenario": "expected", "notes": "Pipeline only"},
    ]
    return pd.DataFrame(rows)


def _apply_flow_adjustments(projection: pd.DataFrame, inflows: pd.DataFrame, outflows: pd.DataFrame) -> pd.DataFrame:
    adjusted = projection.copy()
    for schedule, column in [(inflows, "other_inflows"), (outflows, "other_outflows")]:
        if schedule.empty:
            continue
        prepared = schedule.copy()
        prepared["date"] = pd.to_datetime(prepared["date"]).dt.date
        prepared["amount"] = pd.to_numeric(prepared["amount"], errors="coerce").fillna(0.0)
        grouped = prepared.groupby("date")["amount"].sum().to_dict()
        adjusted[column] = adjusted.apply(lambda row: float(row[column]) + float(grouped.get(row["date"], 0.0)), axis=1)
    running = float(adjusted.iloc[0]["opening_balance"])
    for index in adjusted.index:
        adjusted.at[index, "opening_balance"] = round(running, 2)
        closing = running + float(adjusted.at[index, "expected_receipts"]) + float(adjusted.at[index, "other_inflows"]) - float(adjusted.at[index, "expected_payments"]) - float(adjusted.at[index, "other_outflows"])
        adjusted.at[index, "closing_balance"] = round(closing, 2)
        running = closing
    return adjusted


def _apply_scenario_shocks(projection: pd.DataFrame, receipt_factor: float, payment_factor: float, delay_days: int) -> pd.DataFrame:
    adjusted = projection.copy()
    adjusted["expected_receipts"] = pd.to_numeric(adjusted["expected_receipts"], errors="coerce").fillna(0.0) * receipt_factor
    adjusted["expected_payments"] = pd.to_numeric(adjusted["expected_payments"], errors="coerce").fillna(0.0) * payment_factor
    if delay_days:
        shifted = adjusted["expected_receipts"].shift(delay_days, fill_value=0.0) if delay_days > 0 else adjusted["expected_receipts"].shift(delay_days, fill_value=0.0)
        adjusted["expected_receipts"] = shifted
    running = float(adjusted.iloc[0]["opening_balance"])
    for index in adjusted.index:
        adjusted.at[index, "opening_balance"] = round(running, 2)
        closing = running + float(adjusted.at[index, "expected_receipts"]) + float(adjusted.at[index, "other_inflows"]) - float(adjusted.at[index, "expected_payments"]) - float(adjusted.at[index, "other_outflows"])
        adjusted.at[index, "closing_balance"] = round(closing, 2)
        running = closing
    return adjusted


def _schedule_from_bundle(bundle) -> pd.DataFrame:
    if bundle is None or bundle.forecast.empty:
        return pd.DataFrame(columns=["date", "amount"])
    return bundle.forecast.rename(columns={"expected_value": "amount"})[["date", "amount"]].copy()


def _chart_projections(frames: dict[str, pd.DataFrame]) -> go.Figure:
    figure = go.Figure()
    colors = {"Statistical baseline": "#137c8b", "Approved budget": "#235789", "Latest estimate": "#f08a24", "Downside scenario": "#b23a48"}
    for name, frame in frames.items():
        if frame.empty:
            continue
        figure.add_trace(go.Scatter(x=frame["date"], y=frame["closing_balance"], mode="lines", name=name, line={"color": colors.get(name), "width": 2.6}, hovertemplate=f"{name}<br>%{{x|%d %b %Y}}<br>Cash %{{y:,.0f}}<extra></extra>"))
    figure.update_layout(
        height=420,
        xaxis_title=None,
        yaxis_title="Cash balance",
        legend={"orientation": "h", "yanchor": "bottom", "y": 1.02, "xanchor": "left", "x": 0},
        margin={"l": 16, "r": 16, "t": 54, "b": 16},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(255,255,255,.72)",
        hovermode="x unified",
    )
    figure.update_xaxes(showgrid=False)
    figure.update_yaxes(gridcolor="#dce6e1", tickformat=",")
    return figure


def _render_action_workflow(sales: pd.DataFrame, purchases: pd.DataFrame) -> list[CashGapActionRecord]:
    if "v3_actions" not in st.session_state:
        st.session_state["v3_actions"] = []
    section_intro("Decision workflow", "Cash-gap action register", "Stage, approve and persist interventions without overwriting the approved budget.")
    action_frame = pd.DataFrame(st.session_state["v3_actions"])
    if action_frame.empty:
        action_frame = actions_to_frame([])
    for column, default in [("owner", "Finance"), ("due_date", date.today()), ("risk_if_not_executed", "Cash protection action not executed")]:
        if column not in action_frame.columns:
            action_frame[column] = default
    edited = st.data_editor(action_frame, num_rows="dynamic", width="stretch", hide_index=True, key="v3_action_editor")
    st.session_state["v3_actions"] = edited.to_dict("records")
    action_required("Action input", "Use the form below only when a new collection, payment or funding intervention needs management review.")
    with st.expander("Create a cash action", expanded=action_frame.empty):
      with st.form("v3_stage_action"):
        action_type = st.selectbox("Action type", ["collect_invoice_earlier", "collect_partial_invoice_earlier", "delay_vendor_payment", "part_pay_vendor", "add_overdraft", "add_working_capital_loan", "add_invoice_discounting", "add_promoter_funding"], help="The intervention category determines whether the action changes receipts, supplier payments or funding.")
        references = sales["invoice_number"].astype(str).tolist() if "invoice" in action_type else purchases["bill_number"].astype(str).tolist()
        reference = st.selectbox("Reference", references or [action_type], help="The invoice, bill or facility identifier affected by this action.")
        entry_left, entry_right = st.columns(2)
        revised_date = entry_left.date_input("Revised date", value=date.today(), help="The date on which the revised cash movement is expected.")
        revised_amount = Decimal(str(entry_right.number_input("Revised amount", value=50000.0, min_value=0.0, step=1000.0, help="The cash amount expected after applying the action.")))
        reason = st.text_input("Business reason", value="Approved cash protection action", help="Short rationale retained in the governance trail.")
        owner_col, due_col = st.columns(2)
        owner = owner_col.text_input("Action owner", value="Finance", help="Person or function accountable for execution.")
        due_date = due_col.date_input("Decision due date", value=date.today(), help="Latest date by which management must approve or reject the action.")
        risk_if_not_executed = st.text_input("Risk if not executed", value="Liquidity plan remains exposed", help="Expected consequence if the intervention is not completed.")
        if st.form_submit_button("Stage action for approval", type="primary", width="stretch"):
            source_frame = sales if "invoice" in action_type else purchases
            number_column = "invoice_number" if "invoice" in action_type else "bill_number"
            amount_column = "outstanding_amount"
            source_row = source_frame.loc[source_frame[number_column].astype(str) == reference]
            original_amount = source_row.iloc[0][amount_column] if not source_row.empty else revised_amount
            original_date = source_row.iloc[0]["due_date"] if not source_row.empty else revised_date
            action = make_action_record(action_type, "invoice" if "invoice" in action_type else "bill", reference, original_date, revised_date, original_amount, revised_amount, 0, reason)
            action_data = asdict(action)
            action_data.update({"owner": owner, "due_date": due_date, "risk_if_not_executed": risk_if_not_executed})
            st.session_state["v3_actions"].append(action_data)
            st.rerun()
    return frame_to_actions(pd.DataFrame(st.session_state["v3_actions"]))


def render_dashboard() -> None:
    st.sidebar.markdown("### CFO Planning V3")
    st.sidebar.caption("Configure once. Review every decision workspace from the same source data.")
    as_of_date = st.sidebar.date_input(
        "Planning as-of date",
        value=date.today(),
        key="v3_as_of_date",
        help="The cut-off date for actuals and the first date of the forward-looking forecast.",
    )
    calendar = PlanningCalendar(as_of_date)
    st.sidebar.caption(f"Horizon · {calendar.daily_horizon_days} daily / {calendar.weekly_horizon_weeks} weekly / {calendar.monthly_horizon_months} monthly")
    sales, purchases, bank, input_notes = _load_inputs()
    if sales.empty or purchases.empty or bank.empty:
        return
    source_name = "; ".join(input_notes) or "Uploaded registers"

    with st.sidebar.expander("2. Plan identity", expanded=True):
        plan_version = st.text_input("Plan version", value="FY2026 Latest Estimate", key="v3_plan_version", help="A unique management label used for saving, approval and audit history.")
        fiscal_year = st.selectbox("Fiscal year", ["FY2026", "FY2027", "FY2028"], key="v3_fiscal_year", help="The reporting year associated with this planning run.")
        plan_type = st.selectbox("Version type", ["approved_budget", "latest_estimate", "statistical_baseline", "scenario"], key="v3_plan_type", help="Approved budget is the governance baseline; latest estimate is management's current view; scenario is a what-if case.")

    with st.sidebar.expander("3. Liquidity assumptions", expanded=True):
        st.caption("These inputs apply once across forecast, treasury and cockpit views.")
        receipt_factor = st.slider("Collection realization", 0.60, 1.20, 1.00, 0.05, key="v3_receipt_factor", help="Multiplier applied to expected customer receipts. 0.90 means only 90% of forecast collections are realized.")
        payment_factor = st.slider("Supplier cost factor", 0.80, 1.50, 1.00, 0.05, key="v3_payment_factor", help="Multiplier applied to expected supplier payments. 1.10 models a 10% increase in cash outflows.")
        receipt_delay = st.slider("Collection delay (days)", 0, 45, 0, 5, key="v3_receipt_delay", help="Shifts expected receipts later to test customer-payment slippage.")
        minimum_cash_buffer = st.number_input("Minimum cash buffer", value=250000.0, min_value=0.0, step=25000.0, key="v3_min_cash", help="Management's minimum unrestricted cash policy. Falling below this level creates a liquidity breach.")
        available_facility = st.number_input("Committed facility available", value=500000.0, min_value=0.0, step=25000.0, key="v3_facility", help="Undrawn committed funding currently available to cover a forecast cash gap.")

    default_assumptions = _default_assumptions(as_of_date)
    if st.session_state.get("v3_assumptions_as_of") != str(as_of_date) or "v3_assumptions" not in st.session_state:
        st.session_state["v3_assumptions"] = default_assumptions.to_dict("records")
        st.session_state["v3_assumptions_as_of"] = str(as_of_date)
    assumptions = pd.DataFrame(st.session_state["v3_assumptions"])
    st.sidebar.caption("Operating assumptions are maintained once in Operations.")
    expected_end = as_of_date + timedelta(days=364)
    assumption_schedule = expand_assumptions_to_daily_schedule(assumptions, as_of_date, expected_end)
    assumption_inflows, assumption_outflows = split_assumption_schedules(assumption_schedule)

    opening_balance = Decimal(str(pd.to_numeric(bank["closing_balance"], errors="coerce").iloc[-1])).quantize(TWOPLACES)
    statistical_suite = build_extended_statistical_suite(sales, purchases, assumption_schedule, forecast_months=12)
    statistical_projection, selected_models = build_statistical_projection(opening_balance, as_of_date, 365, statistical_suite)
    supplemental = assumptions.loc[~assumptions["category"].astype(str).str.lower().isin(FIXED_COST_CATEGORIES)].copy()
    supplemental_schedule = expand_assumptions_to_daily_schedule(supplemental, as_of_date, expected_end)
    supplemental_inflows, supplemental_outflows = split_assumption_schedules(supplemental_schedule)
    statistical_projection = _apply_flow_adjustments(statistical_projection, supplemental_inflows, supplemental_outflows)
    latest_estimate = _apply_scenario_shocks(statistical_projection, receipt_factor, payment_factor, receipt_delay)
    downside_projection = _apply_scenario_shocks(statistical_projection, max(receipt_factor - 0.20, 0.40), payment_factor + 0.15, receipt_delay + 15)
    approved_budget = statistical_projection.copy()

    sales_bundle = select_best_bundle(statistical_suite.get("sales", []))
    purchase_bundle = select_best_bundle(statistical_suite.get("purchases", []))
    fixed_bundle = select_best_bundle(statistical_suite.get("fixed_cost_growth", []))
    revenue_schedule = _schedule_from_bundle(sales_bundle)
    cogs_schedule = _schedule_from_bundle(purchase_bundle)
    fixed_cost_schedule = _schedule_from_bundle(fixed_bundle)
    integrated_financials = build_integrated_financial_model(statistical_projection, revenue_schedule, cogs_schedule, fixed_cost_schedule)

    demand_schedule = revenue_schedule.rename(columns={"date": "month"}).copy()
    if demand_schedule.empty:
        demand_schedule = pd.DataFrame(columns=["month", "amount"])
    demand_schedule["demand_units"] = pd.to_numeric(demand_schedule.get("amount", 0), errors="coerce").fillna(0.0) / 100.0
    with st.sidebar.expander("4. Manufacturing drivers", expanded=False):
        st.caption("Shared once across capacity, inventory and working-capital calculations.")
        opening_inventory_units = st.number_input("Opening inventory units", value=250.0, min_value=0.0, key="v3_opening_inventory", help="Good units physically available at the planning cut-off date.")
        safety_stock_units = st.number_input("Safety stock units", value=100.0, min_value=0.0, key="v3_safety_stock", help="Minimum inventory reserve management intends to retain after demand fulfillment.")
        monthly_capacity_units = st.number_input("Monthly capacity units", value=1200.0, min_value=1.0, key="v3_capacity", help="Maximum gross units that can be produced each month before yield losses.")
        yield_pct = st.slider("Manufacturing yield %", 50.0, 100.0, 96.0, 0.5, key="v3_yield", help="Good output as a percentage of gross production. Lower yield increases required production and unit cash cost.")
        material_cost_per_unit = st.number_input("Material cost per unit", value=42.0, min_value=0.0, key="v3_material_cost", help="Direct material cash cost per gross production unit.")
        labour_cost_per_good_unit = st.number_input("Labour cost per good unit", value=18.0, min_value=0.0, key="v3_labour_cost", help="Direct labour cash cost allocated to each good unit produced.")
        overhead_cost_per_good_unit = st.number_input("Overhead per good unit", value=12.0, min_value=0.0, key="v3_overhead_cost", help="Manufacturing overhead cash cost allocated to each good unit produced.")
    manufacturing_drivers = ManufacturingDrivers(
        opening_inventory_units=opening_inventory_units,
        safety_stock_units=safety_stock_units,
        monthly_capacity_units=monthly_capacity_units,
        yield_pct=yield_pct,
        material_cost_per_unit=material_cost_per_unit,
        labour_cost_per_good_unit=labour_cost_per_good_unit,
        overhead_cost_per_good_unit=overhead_cost_per_good_unit,
    )
    manufacturing_plan = build_manufacturing_plan(demand_schedule[["month", "demand_units"]], manufacturing_drivers)
    working_capital = calculate_working_capital_metrics(sales, purchases, manufacturing_plan, as_of_date)
    monthly_wc = build_working_capital_projection(pd.DatetimeIndex(integrated_financials["month"]), integrated_financials["revenue"], integrated_financials["cogs"], working_capital["dso_days"], working_capital["dio_days"], working_capital["dpo_days"], manufacturing_drivers.material_cost_per_unit)
    weekly_liquidity = build_weekly_liquidity_forecast(latest_estimate.head(91), minimum_cash_buffer, available_facility)
    debt_schedule = build_debt_schedule(as_of_date, pd.DatetimeIndex(integrated_financials["month"]), 750000, 12.0, 50000)
    covenants = evaluate_covenants(integrated_financials, debt_schedule, minimum_cash_buffer, 4.0, 2.0)
    funding_need = float(weekly_liquidity["unfunded_gap"].max()) if not weekly_liquidity.empty else 0.0
    sources = pd.DataFrame([
        {"source": "Internal cash release", "available": max(working_capital["accounts_receivable"] * 0.10, 0.0), "priority": 1, "cost_pct": 0, "approval_status": "approved"},
        {"source": "Overdraft", "available": available_facility, "priority": 2, "cost_pct": 14, "approval_status": "pending"},
        {"source": "Working-capital loan", "available": 750000, "priority": 3, "cost_pct": 12, "approval_status": "pending"},
        {"source": "Promoter funding", "available": 1000000, "priority": 4, "cost_pct": 0, "approval_status": "pending"},
    ])
    funding_waterfall = build_funding_waterfall(funding_need, sources)
    actual_monthly = bank.assign(month=pd.to_datetime(bank["transaction_date"]).dt.to_period("M").dt.to_timestamp()).groupby("month", as_index=False)["closing_balance"].last()
    actual_monthly = actual_monthly.rename(columns={"closing_balance": "closing_balance"})
    budget_monthly = monthlyize_projection(approved_budget)
    latest_monthly = monthlyize_projection(latest_estimate)
    variance = build_variance_table(actual_monthly, budget_monthly, latest_monthly)
    controls = run_plan_controls(sales, purchases, bank, latest_estimate, plan_version, as_of_date, source_name=source_name)
    _, ar_aging = build_aging_report(sales, "customer_name", "due_date", "outstanding_amount", as_of_date)
    _, ap_aging = build_aging_report(purchases, "vendor_name", "due_date", "outstanding_amount", as_of_date)
    customer_concentration = build_concentration_report(sales, "customer_name", "outstanding_amount", "customer")
    supplier_concentration = build_concentration_report(purchases, "vendor_name", "outstanding_amount", "supplier")
    sensitivity = build_sensitivity_matrix(latest_estimate, minimum_cash_buffer)
    reverse_stress = build_reverse_stress_test(latest_estimate, minimum_cash_buffer)
    risk_register = build_risk_register(latest_estimate, minimum_cash_buffer, funding_need, manufacturing_plan, covenants, customer_concentration, supplier_concentration)
    recommendations = build_management_recommendations(risk_register, sensitivity)
    cash_runway = calculate_cash_runway(latest_estimate, minimum_cash_buffer)
    confidence_levels = [bundle.confidence_level for bundles in statistical_suite.values() for bundle in bundles if not bundle.forecast.empty]
    confidence_rank = {"low": 1, "medium": 2, "high": 3}
    overall_confidence = min(confidence_levels, key=lambda level: confidence_rank.get(level, 0)) if confidence_levels else "low"
    covenant_headroom = float(covenants["interest_cover"].min() - 2.0) if not covenants.empty else 0.0

    render_hero(as_of_date, fiscal_year, "Sample data" if "Bundled" in source_name else "Uploaded data")
    tab_labels = ["CFO cockpit", "Forecast", "Treasury", "Operations", "Actions", "Governance"]
    requested_view = str(st.query_params.get("view", "CFO cockpit"))
    default_view = requested_view if requested_view in tab_labels else "CFO cockpit"
    executive_tab, plan_tab, treasury_tab, operating_tab, action_tab, governance_tab = st.tabs(tab_labels, default=default_view, key="v3_workspace_tabs")
    with executive_tab:
        section_intro("Executive view", "What needs attention now", "Decision signals first; detailed schedules remain available in the specialist workspaces.")
        primary_metrics = st.columns(4)
        primary_metrics[0].metric("Current cash", f"{float(opening_balance):,.0f}", help="Closing bank balance at the planning cut-off date.")
        primary_metrics[1].metric("Lowest forecast cash", f"{float(latest_estimate['closing_balance'].min()):,.0f}", help="Lowest daily closing cash balance in the latest estimate over the 12-month horizon.")
        primary_metrics[2].metric("Funding gap", f"{funding_need:,.0f}", help="Maximum liquidity shortfall remaining after considering the minimum cash buffer and committed facility.")
        primary_metrics[3].metric("12-month closing cash", f"{float(latest_estimate.iloc[-1]['closing_balance']):,.0f}", help="Expected cash balance at the end of the 365-day latest estimate.")
        secondary_metrics = st.columns(4)
        secondary_metrics[0].metric("Cash runway", f"{cash_runway} days" if cash_runway is not None else "No breach", help="Forecast days before cash first falls below management's minimum cash buffer.")
        secondary_metrics[1].metric("Cash conversion cycle", f"{working_capital['cash_conversion_cycle_days']:.1f} days", help="DSO plus DIO minus DPO: the estimated number of days cash is tied up in operations.")
        secondary_metrics[2].metric("Covenant headroom", f"{covenant_headroom:,.2f}x", help="Minimum forecast interest cover less the configured 2.0x covenant threshold.")
        secondary_metrics[3].metric("Forecast confidence", overall_confidence.title(), help="The weakest confidence rating across the selected sales, purchase and fixed-cost forecasting models.")
        if risk_register.empty or (risk_register["severity"] == "low").all():
            st.success("No high-severity modeled risks are currently flagged.")
        else:
            action_required("Management decision required", f"{int((risk_register['severity'] == 'high').sum())} high-severity modeled risk(s) need an owner and response in the Actions workspace.")
        st.plotly_chart(_chart_projections({"Statistical baseline": statistical_projection, "Approved budget": approved_budget, "Latest estimate": latest_estimate, "Downside scenario": downside_projection}), width="stretch")
        cockpit_left, cockpit_right = st.columns(2)
        with cockpit_left:
            st.subheader("Recommended responses", help="Prioritized management responses generated from the current risk register and sensitivity results.")
            if recommendations.empty:
                st.info("No management action recommendations are currently generated.")
            else:
                st.dataframe(recommendations, width="stretch", hide_index=True)
        with cockpit_right:
            st.subheader("Top modeled risks", help="Highest-impact cash, capacity, covenant and concentration risks detected in this planning run.")
            st.dataframe(risk_register.head(5), width="stretch", hide_index=True)

    with plan_tab:
        section_intro("Planning", "Forecast and version comparison", "Compare the approved baseline, latest management view and downside case without overwriting history.")
        st.plotly_chart(_chart_projections({"Approved budget": approved_budget, "Latest estimate": latest_estimate, "Downside scenario": downside_projection}), width="stretch")
        with st.expander("Budget, actual and latest-estimate variance", expanded=True):
            st.caption("Variance shows where actual or updated cash outcomes differ from the approved plan.")
            st.dataframe(variance, width="stretch", hide_index=True)
        with st.expander("Integrated monthly financial view"):
            st.caption("Revenue, cost, operating result and cash are aligned to the same monthly planning calendar.")
            st.dataframe(integrated_financials, width="stretch", hide_index=True)

    with action_tab:
        actions = _render_action_workflow(sales, purchases)
        st.metric("Approved action cash impact", f"{summarize_cash_impact(actions):,.2f}", help="Net cash benefit or cost from action-register rows marked approved.")
        if st.button("Persist approved actions", key="v3_persist_actions", type="primary"):
            approved = pd.DataFrame([row for row in st.session_state["v3_actions"] if str(row.get("approval_status", "pending")).lower() == "approved"])
            if not approved.empty:
                record_governance_event(_store_path(), plan_version, "approved_actions", "CFO", {"rows": len(approved.index), "cash_impact": str(summarize_cash_impact(actions)), "action_register": approved.to_dict("records")})
            st.success(f"Recorded {len(approved.index)} approved action(s) in the V3 governance store.")

    with operating_tab:
        section_intro("Operating drivers", "Operations and working capital", "Maintain operating assumptions once, then review their capacity, inventory and cash consequences.")
        action_required("Editable assumptions", "Amber denotes management input. Changes recalculate the latest estimate but do not alter a frozen approved budget.")
        with st.expander("One-year operating assumptions", expanded=True):
            edited_assumptions = st.data_editor(assumptions, num_rows="dynamic", width="stretch", hide_index=True, key="v3_assumptions_editor")
            st.session_state["v3_assumptions"] = edited_assumptions.to_dict("records")
            st.caption("Use probability for uncertain items and confidence for the quality of supporting evidence.")
            if st.button("Apply assumption changes", key="v3_apply_assumptions", type="primary"):
                st.rerun()
        st.subheader("Manufacturing demand and capacity", help="Converts statistical demand into required production after inventory, safety stock, monthly capacity and yield.")
        if manufacturing_plan.empty:
            st.info("No statistical sales forecast is available for the manufacturing plan.")
        else:
            capacity_metrics = st.columns(2)
            capacity_metrics[0].metric("Peak capacity utilization", f"{float(manufacturing_plan['capacity_utilization_pct'].max()):,.1f}%", help="Highest monthly required gross production as a percentage of available capacity.")
            capacity_metrics[1].metric("Capacity shortfall", f"{float(manufacturing_plan['capacity_shortfall_units'].sum()):,.1f} units", help="Total demand-equivalent units that cannot be produced within configured capacity.")
            with st.expander("Manufacturing schedule"):
                st.dataframe(manufacturing_plan, width="stretch", hide_index=True)
        ageing_left, ageing_right = st.columns(2)
        with ageing_left:
            st.subheader("Receivables ageing", help="Outstanding customer balances grouped by days past due.")
            st.dataframe(ar_aging, width="stretch", hide_index=True)
        with ageing_right:
            st.subheader("Payables ageing", help="Outstanding supplier balances grouped by days past due.")
            st.dataframe(ap_aging, width="stretch", hide_index=True)
        with st.expander("Counterparty concentration"):
            st.caption("Concentration highlights dependency on individual customers or suppliers.")
            concentration_left, concentration_right = st.columns(2)
            concentration_left.dataframe(customer_concentration, width="stretch", hide_index=True)
            concentration_right.dataframe(supplier_concentration, width="stretch", hide_index=True)
        with st.expander("Forecast model confidence"):
            st.caption("Model confidence reflects history length and validation error; it is not a guarantee of future results.")
            st.write("Selected models", selected_models)
            for metric_name, bundles in statistical_suite.items():
                st.markdown(f"**{metric_name.replace('_', ' ').title()}**")
                st.dataframe(pd.DataFrame([{"model": bundle.model_name, "confidence": bundle.confidence_level, "history_points": bundle.history_points, "validation_points": bundle.validation_points, "mae": bundle.mae, "rmse": bundle.rmse, "mape": bundle.mape, "reason": bundle.confidence_reason} for bundle in bundles]), width="stretch", hide_index=True)

    with treasury_tab:
        section_intro("Liquidity", "Treasury and funding", "See the 13-week cash position, available funding sequence and resilience under stress.")
        treasury_metrics = st.columns(3)
        treasury_metrics[0].metric("Maximum unfunded gap", f"{funding_need:,.0f}", help="Largest remaining weekly liquidity deficit after the committed facility.")
        treasury_metrics[1].metric("Committed facility", f"{available_facility:,.0f}", help="Undrawn committed liquidity entered in the control rail.")
        treasury_metrics[2].metric("Minimum cash policy", f"{minimum_cash_buffer:,.0f}", help="Management's required minimum unrestricted cash balance.")
        if funding_need > 0:
            action_required("Funding action needed", "Review the funding waterfall and stage an approved facility action before the first projected breach.")
        with st.expander("13-week liquidity schedule", expanded=True):
            st.dataframe(weekly_liquidity, width="stretch", hide_index=True)
        with st.expander("Funding waterfall", expanded=funding_need > 0):
            st.caption("Sources are consumed in priority order to cover the maximum forecast funding need.")
            st.dataframe(funding_waterfall, width="stretch", hide_index=True)
        with st.expander("Debt schedule and covenant tests"):
            st.caption("Covenant headroom measures the buffer before a modeled lending threshold is breached.")
            st.dataframe(debt_schedule, width="stretch", hide_index=True)
            st.dataframe(covenants, width="stretch", hide_index=True)
        st.subheader("Working-capital bridge", help="Shows the cash tied up in receivables and inventory, partly offset by supplier credit.")
        wc_metrics = st.columns(7)
        for column, label in zip(wc_metrics, ["AR", "Inventory", "AP", "DSO", "DIO", "DPO", "CCC"]):
            key = {"AR": "accounts_receivable", "Inventory": "inventory_value", "AP": "accounts_payable", "DSO": "dso_days", "DIO": "dio_days", "DPO": "dpo_days", "CCC": "cash_conversion_cycle_days"}[label]
            help_text = {"AR": "Accounts receivable", "Inventory": "Modeled inventory value", "AP": "Accounts payable", "DSO": "Days sales outstanding", "DIO": "Days inventory outstanding", "DPO": "Days payables outstanding", "CCC": "Cash conversion cycle: DSO + DIO - DPO"}[label]
            column.metric(label, f"{working_capital[key]:,.1f}", help=help_text)
        with st.expander("Working-capital schedule"):
            st.dataframe(monthly_wc, width="stretch", hide_index=True)
        stress_left, stress_right = st.columns([1.5, 1])
        with stress_left:
            st.subheader("Sensitivity analysis", help="Shows how collection delays and changes in receipt or payment values affect minimum cash.")
            st.dataframe(sensitivity, width="stretch", hide_index=True)
        with stress_right:
            st.subheader("Reverse stress test", help="Estimates the deterioration required to breach the minimum cash policy.")
            for key, value in reverse_stress.items():
                st.metric(key.replace("_", " ").title(), value)

    with governance_tab:
        section_intro("Governance", "Controls, versions and approvals", "Run a traceable review cycle from draft through approval and locked plan baseline.")
        failed_controls = int((controls["status"] == "fail").sum())
        if failed_controls:
            action_required("Control remediation required", f"{failed_controls} control(s) failed. Resolve or document them before approval and freeze.")
        else:
            st.success("All configured planning controls passed for this run.")
        st.dataframe(controls, width="stretch", hide_index=True)
        if st.button("Save draft with control results", key="v3_save_version", type="primary"):
            version_id = save_plan_version(_store_path(), plan_version, plan_type, as_of_date, 12, status="draft", owner="CFO", source=source_name, notes="V3 integrated annual planning run")
            record_governance_event(_store_path(), plan_version, "control_run", "CFO", {"version_id": version_id, "failed_controls": int((controls["status"] == "fail").sum())})
            st.success(f"Saved plan version #{version_id} with control results.")
        st.subheader("Saved plan versions", help="Approval records management acceptance; freeze locks the selected version as an immutable baseline.")
        versions = list_plan_versions(_store_path())
        st.dataframe(versions, width="stretch", hide_index=True)
        if not versions.empty:
            action_required("Approval step", "Select a saved draft below. Approve it after review; freeze only when it becomes the formal baseline.")
            selected_version_id = st.selectbox("Saved version", versions["id"].astype(int).tolist(), key="v3_selected_version_id", help="Database identifier of the plan version to approve or freeze.")
            approval_columns = st.columns(2)
            if approval_columns[0].button("Approve selected version", key="v3_approve_version", type="primary", width="stretch"):
                approve_plan_version(_store_path(), int(selected_version_id), "CFO")
                st.success("Plan version approved.")
                st.rerun()
            if approval_columns[1].button("Freeze selected version", key="v3_freeze_version", width="stretch"):
                freeze_plan_version(_store_path(), int(selected_version_id), "CFO")
                st.success("Plan version frozen and locked.")
                st.rerun()
