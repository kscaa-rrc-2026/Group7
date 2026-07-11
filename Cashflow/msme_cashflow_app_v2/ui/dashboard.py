from __future__ import annotations

from dataclasses import asdict
from datetime import date, timedelta
from decimal import Decimal

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from database import SessionLocal
from msme_cashflow_app.actions.recommendations import recommend_payment_deferrals, recommend_receipt_actions
from msme_cashflow_app.assumptions.engine import expand_assumptions_to_daily_schedule, split_assumption_schedules
from msme_cashflow_app.db.repository import (
    list_forecast_runs,
    load_forecast_results,
    persist_bank_statement,
    persist_customer_payment_patterns,
    persist_forecast_assumptions,
    persist_forecast_run,
    persist_forecast_scenarios,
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
from msme_cashflow_app.stats.payment_patterns import analyze_customer_payment_patterns, analyze_vendor_payment_patterns
from msme_cashflow_app_v2.actions.workflow import (
    CashGapActionRecord,
    actions_to_frame,
    apply_cash_gap_actions,
    frame_to_actions,
    make_action_record,
    summarize_cash_impact,
)
from msme_cashflow_app_v2.db.repository import list_cash_gap_actions, persist_cash_gap_actions
from msme_cashflow_app_v2.stats.advanced import build_extended_statistical_suite, build_statistical_projection
from msme_cashflow_app.ui.theme import action_required, render_product_hero, section_intro


TWOPLACES = Decimal("0.01")
DEFAULT_ASSUMPTION_COLUMNS = [
    "name",
    "category",
    "amount",
    "start_date",
    "end_date",
    "frequency",
    "cash_flow_type",
    "probability",
    "confidence_level",
    "scenario",
    "notes",
]


def _to_decimal(value: object) -> Decimal:
    return Decimal(str(value or 0)).quantize(TWOPLACES)


def _initialize_action_state() -> None:
    if "v2_actions" not in st.session_state:
        st.session_state["v2_actions"] = []


def _sample_sales_register() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {"invoice_number": "INV-1001", "invoice_date": "2026-01-05", "customer_name": "Apex Retail", "invoice_amount": 118000, "due_date": "2026-01-20", "amount_received": 118000, "outstanding_amount": 0},
            {"invoice_number": "INV-1002", "invoice_date": "2026-02-06", "customer_name": "Metro Foods", "invoice_amount": 124000, "due_date": "2026-02-22", "amount_received": 124000, "outstanding_amount": 0},
            {"invoice_number": "INV-1003", "invoice_date": "2026-03-08", "customer_name": "Apex Retail", "invoice_amount": 129500, "due_date": "2026-03-24", "amount_received": 129500, "outstanding_amount": 0},
            {"invoice_number": "INV-1004", "invoice_date": "2026-04-04", "customer_name": "Summit Stores", "invoice_amount": 132000, "due_date": "2026-04-19", "amount_received": 132000, "outstanding_amount": 0},
            {"invoice_number": "INV-1005", "invoice_date": "2026-05-09", "customer_name": "Metro Foods", "invoice_amount": 140000, "due_date": "2026-05-25", "amount_received": 140000, "outstanding_amount": 0},
            {"invoice_number": "INV-1006", "invoice_date": "2026-06-10", "customer_name": "Orbit Traders", "invoice_amount": 146500, "due_date": "2026-06-25", "amount_received": 136500, "outstanding_amount": 10000},
            {"invoice_number": "INV-1007", "invoice_date": "2026-07-02", "customer_name": "Apex Retail", "invoice_amount": 153000, "due_date": "2026-07-17", "amount_received": 23000, "outstanding_amount": 130000},
            {"invoice_number": "INV-1008", "invoice_date": "2026-07-06", "customer_name": "Metro Foods", "invoice_amount": 98000, "due_date": "2026-07-24", "amount_received": 0, "outstanding_amount": 98000},
        ]
    )


def _sample_purchase_register() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {"bill_number": "BILL-2001", "bill_date": "2026-01-03", "vendor_name": "Steel Suppliers", "bill_amount": 76000, "due_date": "2026-01-18", "amount_paid": 76000, "outstanding_amount": 0, "vendor_criticality": "critical", "category": "raw_material"},
            {"bill_number": "BILL-2002", "bill_date": "2026-02-04", "vendor_name": "Packaging Co", "bill_amount": 34500, "due_date": "2026-02-20", "amount_paid": 34500, "outstanding_amount": 0, "vendor_criticality": "medium", "category": "non_critical_expense"},
            {"bill_number": "BILL-2003", "bill_date": "2026-03-05", "vendor_name": "Freight Partners", "bill_amount": 26500, "due_date": "2026-03-22", "amount_paid": 26500, "outstanding_amount": 0, "vendor_criticality": "medium", "category": "logistics"},
            {"bill_number": "BILL-2004", "bill_date": "2026-04-06", "vendor_name": "Steel Suppliers", "bill_amount": 81000, "due_date": "2026-04-21", "amount_paid": 81000, "outstanding_amount": 0, "vendor_criticality": "critical", "category": "raw_material"},
            {"bill_number": "BILL-2005", "bill_date": "2026-05-07", "vendor_name": "Packaging Co", "bill_amount": 38250, "due_date": "2026-05-24", "amount_paid": 38250, "outstanding_amount": 0, "vendor_criticality": "medium", "category": "non_critical_expense"},
            {"bill_number": "BILL-2006", "bill_date": "2026-06-08", "vendor_name": "Utilities Board", "bill_amount": 22000, "due_date": "2026-06-20", "amount_paid": 22000, "outstanding_amount": 0, "vendor_criticality": "low", "category": "utilities"},
            {"bill_number": "BILL-2007", "bill_date": "2026-07-03", "vendor_name": "Steel Suppliers", "bill_amount": 67000, "due_date": "2026-07-18", "amount_paid": 12000, "outstanding_amount": 55000, "vendor_criticality": "critical", "category": "raw_material"},
            {"bill_number": "BILL-2008", "bill_date": "2026-07-09", "vendor_name": "Packaging Co", "bill_amount": 30000, "due_date": "2026-07-26", "amount_paid": 0, "outstanding_amount": 30000, "vendor_criticality": "medium", "category": "non_critical_expense"},
        ]
    )


def _sample_assumptions() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {"name": "Monthly Rent", "category": "rent", "amount": 45000, "start_date": "2026-07-10", "end_date": "2026-09-10", "frequency": "monthly", "cash_flow_type": "outflow", "probability": 100, "confidence_level": "high", "scenario": "expected", "notes": "Mandatory fixed cost"},
            {"name": "Utilities", "category": "utilities", "amount": 18000, "start_date": "2026-07-12", "end_date": "2026-09-12", "frequency": "monthly", "cash_flow_type": "outflow", "probability": 100, "confidence_level": "high", "scenario": "expected", "notes": "Recurring utility bill"},
            {"name": "Salary Run", "category": "salary", "amount": 72000, "start_date": "2026-07-28", "end_date": "2026-09-28", "frequency": "monthly", "cash_flow_type": "outflow", "probability": 100, "confidence_level": "high", "scenario": "expected", "notes": "Protected payroll"},
            {"name": "Insurance Premium", "category": "insurance", "amount": 12000, "start_date": "2026-08-15", "end_date": "2026-08-15", "frequency": "one_time", "cash_flow_type": "outflow", "probability": 100, "confidence_level": "medium", "scenario": "expected", "notes": "Annual policy payment"},
            {"name": "Future Order Alpha", "category": "future_order", "amount": 150000, "start_date": "2026-08-05", "end_date": "2026-08-05", "frequency": "one_time", "cash_flow_type": "inflow", "probability": 70, "confidence_level": "medium", "scenario": "expected", "notes": "Negotiated but not billed"},
            {"name": "Future Order Beta", "category": "future_order", "amount": 125000, "start_date": "2026-09-01", "end_date": "2026-09-01", "frequency": "one_time", "cash_flow_type": "inflow", "probability": 55, "confidence_level": "low", "scenario": "expected", "notes": "Pipeline opportunity"},
            {"name": "Capex Cutter", "category": "capital_expenditure", "amount": 85000, "start_date": "2026-08-20", "end_date": "2026-08-20", "frequency": "one_time", "cash_flow_type": "outflow", "probability": 100, "confidence_level": "medium", "scenario": "expected", "notes": "Can postpone"},
            {"name": "Marketing Campaign", "category": "non_critical_expense", "amount": 30000, "start_date": "2026-07-22", "end_date": "2026-07-22", "frequency": "one_time", "cash_flow_type": "outflow", "probability": 100, "confidence_level": "medium", "scenario": "expected", "notes": "Deferrable expense"},
        ]
    )


def _sample_scenarios() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {"name": "expected", "description": "Historical behavior and weighted orders", "receipt_delay_days": 0, "order_probability_adjustment": 100, "include_non_critical_deferrals": False, "is_default": True},
            {"name": "conservative", "description": "Delayed receipts and lower order probability", "receipt_delay_days": 10, "order_probability_adjustment": 75, "include_non_critical_deferrals": False, "is_default": False},
            {"name": "optimistic", "description": "Earlier receipts and approved non-critical deferrals", "receipt_delay_days": -5, "order_probability_adjustment": 110, "include_non_critical_deferrals": True, "is_default": False},
        ]
    )


def _sample_bank_statement() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {"transaction_date": "2026-07-01", "description": "Opening Balance", "debit": 0, "credit": 250000, "closing_balance": 250000},
            {"transaction_date": "2026-07-05", "description": "Customer Receipt", "debit": 0, "credit": 23000, "closing_balance": 273000},
            {"transaction_date": "2026-07-08", "description": "Vendor Payment", "debit": 12000, "credit": 0, "closing_balance": 261000},
        ]
    )


def _upload_and_validate(label: str, key: str, loader):
    uploaded_file = st.file_uploader(label, type=["csv", "xlsx", "xls"], key=key)
    if uploaded_file is None:
        return None, None
    return loader(uploaded_file)


def _editable_assumptions(default_assumptions: pd.DataFrame) -> pd.DataFrame:
    edited = st.data_editor(
        default_assumptions,
        num_rows="dynamic",
        use_container_width=True,
        key="v2_assumptions_editor",
    )
    for column in DEFAULT_ASSUMPTION_COLUMNS:
        if column not in edited.columns:
            edited[column] = ""
    return edited[DEFAULT_ASSUMPTION_COLUMNS].copy()


def _stage_action(action: CashGapActionRecord) -> None:
    st.session_state["v2_actions"].append(asdict(action))


def _action_reference_options(frame: pd.DataFrame, number_column: str, date_column: str, amount_column: str) -> pd.DataFrame:
    if frame.empty:
        return pd.DataFrame(columns=["reference_number", "reference_date", "reference_amount"])
    return frame.rename(
        columns={
            number_column: "reference_number",
            date_column: "reference_date",
            amount_column: "reference_amount",
        }
    )[["reference_number", "reference_date", "reference_amount"]].copy()


def _assumption_reference_options(assumptions: pd.DataFrame, categories: set[str], cash_flow_type: str) -> pd.DataFrame:
    if assumptions.empty:
        return pd.DataFrame(columns=["reference_number", "reference_date", "reference_amount"])
    filtered = assumptions.loc[
        assumptions["category"].astype(str).str.lower().isin(categories)
        & (assumptions["cash_flow_type"].astype(str).str.lower() == cash_flow_type)
    ].copy()
    if filtered.empty:
        return pd.DataFrame(columns=["reference_number", "reference_date", "reference_amount"])
    return filtered.rename(
        columns={
            "name": "reference_number",
            "start_date": "reference_date",
            "amount": "reference_amount",
        }
    )[["reference_number", "reference_date", "reference_amount"]].copy()


def _show_validation_result(label: str, result) -> None:
    if result is None:
        return
    if result.is_valid:
        st.success(f"{label} validation passed.")
    else:
        st.error(f"{label} validation failed.")
        st.dataframe(pd.DataFrame([issue.__dict__ if hasattr(issue, "__dict__") else issue.__slots__ for issue in result.issues]))


def _record_issues_frame(result) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    for issue in result.issues:
        rows.append({slot: getattr(issue, slot) for slot in issue.__slots__})
    return pd.DataFrame(rows)


def _render_action_forms(
    sales_register: pd.DataFrame,
    purchase_register: pd.DataFrame,
    assumptions: pd.DataFrame,
    scenario_name: str,
) -> None:
    receipt_options = _action_reference_options(sales_register, "invoice_number", "due_date", "outstanding_amount")
    payment_options = _action_reference_options(purchase_register, "bill_number", "due_date", "outstanding_amount")
    future_order_options = _assumption_reference_options(assumptions, {"future_order", "future_orders", "future_sales"}, "inflow")
    expense_options = _assumption_reference_options(assumptions, {"capital_expenditure", "non_critical_expense", "rent", "utilities", "insurance"}, "outflow")

    receipt_tab, payment_tab, funding_tab = st.tabs(["Receipt Actions", "Payment Actions", "Funding Actions"])

    with receipt_tab:
        action_type = st.selectbox(
            "Receipt action type",
            [
                "collect_invoice_earlier",
                "collect_partial_invoice_earlier",
                "add_early_payment_discount",
                "request_customer_advance",
                "advance_future_order_billing",
                "change_billing_milestones",
            ],
            key="v2_receipt_action_type",
        )
        if action_type in {"advance_future_order_billing", "change_billing_milestones"}:
            options = future_order_options
            reference_type = "assumption"
        elif action_type == "request_customer_advance":
            options = pd.DataFrame(columns=["reference_number", "reference_date", "reference_amount"])
            reference_type = "customer"
        else:
            options = receipt_options
            reference_type = "invoice"

        reference_number = ""
        original_date = date.today()
        original_amount = Decimal("0.00")
        if options.empty:
            if action_type == "request_customer_advance":
                reference_number = st.text_input("Customer or advance label", value="Customer Advance", key="v2_receipt_free_ref")
            else:
                st.info("No eligible reference is available for this receipt action.")
        else:
            reference_number = st.selectbox("Reference", options["reference_number"].tolist(), key="v2_receipt_reference")
            selected = options.loc[options["reference_number"] == reference_number].iloc[0]
            original_date = pd.Timestamp(selected["reference_date"]).date()
            original_amount = _to_decimal(selected["reference_amount"])

        revised_date = st.date_input("Revised receipt date", value=original_date, key="v2_receipt_revised_date")
        revised_amount = Decimal(str(st.number_input("Revised receipt amount", value=float(original_amount), step=1000.0, key="v2_receipt_revised_amount")))
        discount = Decimal(str(st.number_input("Discount / adjustment", value=0.0, step=500.0, key="v2_receipt_discount")))
        reason = st.text_input("Reason", value="Improve near-term liquidity", key="v2_receipt_reason")
        if st.button("Stage receipt action", key="v2_stage_receipt") and reference_number:
            final_amount = revised_amount - discount if action_type == "add_early_payment_discount" else revised_amount
            _stage_action(
                make_action_record(
                    action_type=action_type,
                    reference_type=reference_type,
                    reference_number=reference_number,
                    original_date=original_date,
                    revised_date=revised_date,
                    original_amount=original_amount,
                    revised_amount=final_amount,
                    discount_or_penalty=discount,
                    reason=reason,
                    scenario=scenario_name,
                )
            )
            st.success("Receipt action staged.")

    with payment_tab:
        action_type = st.selectbox(
            "Payment action type",
            [
                "delay_vendor_payment",
                "part_pay_vendor",
                "extend_vendor_credit",
                "postpone_capex",
                "delay_non_critical_expense",
                "split_purchase_instalments",
            ],
            key="v2_payment_action_type",
        )
        if action_type in {"postpone_capex", "delay_non_critical_expense"}:
            options = expense_options
            reference_type = "assumption"
        else:
            options = payment_options
            reference_type = "bill"

        if options.empty:
            st.info("No eligible reference is available for this payment action.")
            reference_number = ""
            original_date = date.today()
            original_amount = Decimal("0.00")
        else:
            reference_number = st.selectbox("Reference", options["reference_number"].tolist(), key="v2_payment_reference")
            selected = options.loc[options["reference_number"] == reference_number].iloc[0]
            original_date = pd.Timestamp(selected["reference_date"]).date()
            original_amount = _to_decimal(selected["reference_amount"])

        revised_date = st.date_input("Revised payment date", value=original_date, key="v2_payment_revised_date")
        revised_amount = Decimal(str(st.number_input("Revised payment amount", value=float(original_amount), step=1000.0, key="v2_payment_revised_amount")))
        penalty = Decimal(str(st.number_input("Penalty / adjustment", value=0.0, step=500.0, key="v2_payment_penalty")))
        reason = st.text_input("Reason", value="Reduce short-term cash pressure", key="v2_payment_reason")
        if st.button("Stage payment action", key="v2_stage_payment") and reference_number:
            final_amount = revised_amount + penalty if action_type in {"delay_vendor_payment", "extend_vendor_credit"} else revised_amount
            _stage_action(
                make_action_record(
                    action_type=action_type,
                    reference_type=reference_type,
                    reference_number=reference_number,
                    original_date=original_date,
                    revised_date=revised_date,
                    original_amount=original_amount,
                    revised_amount=final_amount,
                    discount_or_penalty=penalty,
                    reason=reason,
                    scenario=scenario_name,
                )
            )
            st.success("Payment action staged.")

    with funding_tab:
        action_type = st.selectbox(
            "Funding action type",
            [
                "add_promoter_funding",
                "add_overdraft",
                "add_working_capital_loan",
                "add_invoice_discounting",
                "add_customer_advance",
            ],
            key="v2_funding_action_type",
        )
        reference_number = st.text_input("Funding reference", value=action_type.upper(), key="v2_funding_reference")
        revised_date = st.date_input("Funding date", value=date.today(), key="v2_funding_date")
        revised_amount = Decimal(str(st.number_input("Funding amount", value=50000.0, step=1000.0, key="v2_funding_amount")))
        reason = st.text_input("Funding reason", value="Bridge projected cash gap", key="v2_funding_reason")
        if st.button("Stage funding action", key="v2_stage_funding") and reference_number:
            _stage_action(
                make_action_record(
                    action_type=action_type,
                    reference_type="funding",
                    reference_number=reference_number,
                    original_date=revised_date,
                    revised_date=revised_date,
                    original_amount=0,
                    revised_amount=revised_amount,
                    discount_or_penalty=0,
                    reason=reason,
                    scenario=scenario_name,
                )
            )
            st.success("Funding action staged.")


def _chart_projection(
    base_projection: pd.DataFrame,
    assumption_projection: pd.DataFrame,
    adjusted_projection: pd.DataFrame,
    statistical_projection: pd.DataFrame,
) -> go.Figure:
    chart = go.Figure()
    chart.add_trace(go.Scatter(x=base_projection["date"], y=base_projection["closing_balance"], mode="lines", name="Base forecast"))
    chart.add_trace(go.Scatter(x=assumption_projection["date"], y=assumption_projection["closing_balance"], mode="lines", name="Forecast including assumptions"))
    chart.add_trace(go.Scatter(x=adjusted_projection["date"], y=adjusted_projection["closing_balance"], mode="lines", name="Action-adjusted forecast"))
    chart.add_trace(go.Scatter(x=statistical_projection["date"], y=statistical_projection["closing_balance"], mode="lines", name="Statistical forecast"))
    colors = ["#6f7f7c", "#0b6b61", "#e89b2c", "#235789"]
    for trace, color in zip(chart.data, colors):
        trace.update(line={"color": color, "width": 2.6}, hovertemplate="%{x|%d %b %Y}<br>Cash %{y:,.0f}<extra>%{fullData.name}</extra>")
    chart.update_layout(title=None, xaxis_title=None, yaxis_title="Closing cash", legend={"orientation": "h", "y": 1.08}, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(255,255,255,.72)", hovermode="x unified", margin={"l": 16, "r": 16, "t": 55, "b": 16})
    chart.update_xaxes(showgrid=False)
    chart.update_yaxes(gridcolor="#dce6e1", tickformat=",")
    return chart


def render_dashboard() -> None:
    _initialize_action_state()
    st.sidebar.markdown("### Cash Decisions V2")
    st.sidebar.caption("Configure once, then stage and evaluate management actions.")
    with st.sidebar.expander("1. Data and company", expanded=True):
        use_sample_data = st.toggle("Use sample data", value=True, key="v2_use_sample_data", help="Use the built-in history for a guided demo, or switch off to upload operational registers.")
        company_name = st.text_input("Company name", value="Demo MSME", key="v2_company_name", help="Used to identify persisted plans, actions and statistical outputs.")
    with st.sidebar.expander("2. Forecast assumptions", expanded=True):
        scenario_name = st.selectbox("Scenario", ["expected", "conservative", "optimistic"], index=0, key="v2_scenario_name", help="Controls receipt timing and probability adjustments before approved actions are applied.")
        opening_balance = Decimal(str(st.number_input("Opening bank balance", value=250000.0, step=1000.0, key="v2_opening_balance", help="Unrestricted cash available at the projection start.")))
        start_date = st.date_input("Projection start date", value=date.today(), key="v2_start_date", help="First day of the daily cash forecast.")
        horizon_days = st.slider("Projection horizon (days)", min_value=30, max_value=120, value=90, step=30, key="v2_horizon_days", help="Number of daily periods modeled in each comparison line.")

    render_product_hero(
        "V2",
        "Action-adjusted cash forecasting",
        "Turn a projected cash gap into an owned action.",
        "Compare the base outlook, operating assumptions, approved interventions and statistical view without losing the original forecast.",
        [company_name, scenario_name.title(), f"{len(st.session_state['v2_actions'])} staged actions"],
    )

    if use_sample_data:
        sales_register = _sample_sales_register()
        purchase_register = _sample_purchase_register()
        bank_statement = _sample_bank_statement()
        default_assumptions = _sample_assumptions()
        scenario_table = _sample_scenarios()
        st.info("Guided sample data is active. Switch it off in Data and company to upload validated registers.")
    else:
        action_required("Input needed", "Upload the three source registers once. Every V2 workspace reuses the validated data.")
        with st.expander("Upload source registers", expanded=True):
            sales_register, sales_result = _upload_and_validate("Sales register", "v2_sales_register", load_and_validate_sales_register)
            purchase_register, purchase_result = _upload_and_validate("Purchase register", "v2_purchase_register", load_and_validate_purchase_register)
            bank_statement, bank_result = _upload_and_validate("Bank statement", "v2_bank_statement", load_and_validate_bank_statement)
        default_assumptions = _sample_assumptions()
        scenario_table = _sample_scenarios()
        if sales_result is not None:
            if sales_result.is_valid:
                st.success("Sales register validation passed.")
            else:
                st.error("Sales register validation failed.")
                st.dataframe(_record_issues_frame(sales_result), use_container_width=True)
        if purchase_result is not None:
            if purchase_result.is_valid:
                st.success("Purchase register validation passed.")
            else:
                st.error("Purchase register validation failed.")
                st.dataframe(_record_issues_frame(purchase_result), use_container_width=True)
        if bank_result is not None:
            if bank_result.is_valid:
                st.success("Bank statement validation passed.")
            else:
                st.error("Bank statement validation failed.")
                st.dataframe(_record_issues_frame(bank_result), use_container_width=True)
        results = [result for result in [sales_result, purchase_result, bank_result] if result is not None]
        if any(not result.is_valid for result in results):
            action_required("Validation action required", "Correct the listed source-file errors before running the forecast.")
            return
        if sales_register is None or purchase_register is None:
            st.warning("Upload at least the sales and purchase registers.")
            return
        if st.button("Persist validated imports to SQLite", key="v2_persist_imports"):
            session = SessionLocal()
            try:
                persist_sales_register(session, company_name, "v2_sales_register_upload", sales_register)
                persist_purchase_register(session, company_name, "v2_purchase_register_upload", purchase_register)
                if bank_statement is not None:
                    persist_bank_statement(session, company_name, "v2_bank_statement_upload", bank_statement)
            finally:
                session.close()
            st.success("Validated v2 imports were persisted.")

    with st.expander("Editable operating assumptions", expanded=False):
        assumptions = _editable_assumptions(default_assumptions)

    projection_end_date = start_date + timedelta(days=horizon_days - 1)
    adjusted_assumptions = apply_scenario_to_assumptions(assumptions, scenario_name=scenario_name)
    assumption_schedule = expand_assumptions_to_daily_schedule(adjusted_assumptions, start_date, projection_end_date, scenario_name="expected")
    assumption_inflows, assumption_outflows = split_assumption_schedules(assumption_schedule)

    base_receipts = prepare_receipts_schedule(sales_register)
    scenario_receipts = apply_scenario_to_receipts(base_receipts, scenario_name=scenario_name)
    base_payments = prepare_payments_schedule(purchase_register)

    base_projection = build_daily_cashflow_projection(
        opening_balance=opening_balance,
        start_date=start_date,
        horizon_days=horizon_days,
        receipts_schedule=base_receipts,
        payments_schedule=base_payments,
    )
    assumption_projection = build_daily_cashflow_projection(
        opening_balance=opening_balance,
        start_date=start_date,
        horizon_days=horizon_days,
        receipts_schedule=scenario_receipts,
        payments_schedule=base_payments,
        other_inflows=assumption_inflows,
        other_outflows=assumption_outflows,
    )

    tab_labels = ["Actions", "Overview", "Statistical models", "Saved runs"]
    requested_view = str(st.query_params.get("view", "Overview"))
    actions_tab, overview_tab, stats_tab, saved_runs_tab = st.tabs(tab_labels, default=requested_view if requested_view in tab_labels else "Overview", key="v2_workspace_tabs")
    with actions_tab:
        section_intro("Decision workflow", "Cash-gap actions", "Stage, approve and persist interventions while retaining the unadjusted baseline.")
        action_required("Action input", "Use the forms below only for a collection, supplier-payment or funding intervention requiring approval.")
        _render_action_forms(sales_register, purchase_register, adjusted_assumptions, scenario_name)

        current_actions_frame = pd.DataFrame(st.session_state["v2_actions"])
        if current_actions_frame.empty:
            current_actions_frame = actions_to_frame([])
        edited_actions_frame = st.data_editor(
            current_actions_frame,
            num_rows="dynamic",
            use_container_width=True,
            key="v2_actions_editor",
        )
        st.session_state["v2_actions"] = edited_actions_frame.to_dict("records")
        current_actions = frame_to_actions(edited_actions_frame)

        if st.button("Clear staged actions", key="v2_clear_actions"):
            st.session_state["v2_actions"] = []
            st.rerun()
    current_actions = frame_to_actions(pd.DataFrame(st.session_state["v2_actions"]))

    adjusted_receipts, adjusted_payments, adjusted_assumption_schedule = apply_cash_gap_actions(
        scenario_receipts,
        base_payments,
        assumption_schedule,
        current_actions,
    )
    adjusted_inflows, adjusted_outflows = split_assumption_schedules(adjusted_assumption_schedule)
    adjusted_projection = build_daily_cashflow_projection(
        opening_balance=opening_balance,
        start_date=start_date,
        horizon_days=horizon_days,
        receipts_schedule=adjusted_receipts[["date", "amount"]],
        payments_schedule=adjusted_payments[["date", "amount"]],
        other_inflows=adjusted_inflows,
        other_outflows=adjusted_outflows,
    )

    customer_patterns = analyze_customer_payment_patterns(
        sales_register.assign(payment_date=pd.to_datetime(sales_register["due_date"]) + pd.to_timedelta(5, unit="D"))
    )
    vendor_patterns = analyze_vendor_payment_patterns(
        purchase_register.assign(payment_date=pd.to_datetime(purchase_register["due_date"]) + pd.to_timedelta(3, unit="D"))
    )
    statistical_suite = build_extended_statistical_suite(sales_register, purchase_register, assumption_schedule)
    statistical_projection, selected_models = build_statistical_projection(opening_balance, start_date, horizon_days, statistical_suite)

    base_summary = summarize_projection(base_projection, opening_balance=opening_balance)
    assumption_summary = summarize_projection(assumption_projection, opening_balance=opening_balance)
    adjusted_summary = summarize_projection(adjusted_projection, opening_balance=opening_balance)
    base_gap = analyze_cash_gap(base_projection)
    assumption_gap = analyze_cash_gap(assumption_projection)
    adjusted_gap = analyze_cash_gap(adjusted_projection)
    action_cash_impact = summarize_cash_impact(current_actions)

    with overview_tab:
        section_intro("Cash outlook", "Forecast comparison", "See the direct cash effect of approved actions against the base and assumption-adjusted views.")
        metric_columns = st.columns(6)
        metric_columns[0].metric("Current cash", f"{opening_balance:,.2f}", help="Opening unrestricted bank balance.")
        metric_columns[1].metric("30-day cash", f"{assumption_summary.closing_balance_day_30:,.2f}", help="Assumption-adjusted closing cash on day 30.")
        metric_columns[2].metric("60-day cash", f"{assumption_summary.closing_balance_day_60:,.2f}", help="Assumption-adjusted closing cash on day 60.")
        metric_columns[3].metric("90-day cash", f"{assumption_summary.closing_balance_day_90:,.2f}", help="Assumption-adjusted closing cash on day 90.")
        metric_columns[4].metric("Funding requirement", f"{adjusted_gap.total_funding_requirement:,.2f}", help="Cash required to prevent the action-adjusted balance falling below zero.")
        metric_columns[5].metric("Approved action impact", f"{action_cash_impact:,.2f}", help="Net modeled cash impact of action-register rows marked approved.")

        secondary_columns = st.columns(4)
        secondary_columns[0].metric("Base lowest balance", f"{base_summary.lowest_balance:,.2f}")
        secondary_columns[1].metric("Assumption lowest balance", f"{assumption_summary.lowest_balance:,.2f}")
        secondary_columns[2].metric("Adjusted lowest balance", f"{adjusted_summary.lowest_balance:,.2f}")
        secondary_columns[3].metric("Cash improvement", f"{(adjusted_summary.lowest_balance - assumption_summary.lowest_balance).quantize(TWOPLACES):,.2f}")

        if adjusted_gap.first_negative_cash_date is not None:
            action_required("Residual funding decision", f"The adjusted forecast turns negative on {adjusted_gap.first_negative_cash_date}. Funding need is {adjusted_gap.total_funding_requirement:,.2f} across {adjusted_gap.negative_cash_days} negative-cash days.")
        else:
            st.success("Adjusted forecast stays non-negative across the selected horizon.")

        chart = _chart_projection(base_projection, assumption_projection, adjusted_projection, statistical_projection)
        st.plotly_chart(chart, width="stretch")
        st.caption(
            "Selected statistical models: "
            + ", ".join(f"{metric}={model}" for metric, model in selected_models.items())
        )

        with st.expander("Projection exports", expanded=False):
            st.download_button(
                label="Download adjusted projection as CSV",
                data=projection_to_csv_bytes(adjusted_projection),
                file_name="cashflow_projection_v2_adjusted.csv",
                mime="text/csv",
            )
            st.download_button(
                label="Download adjusted projection as Excel",
                data=projection_to_excel_bytes(adjusted_projection),
                file_name="cashflow_projection_v2_adjusted.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
            st.dataframe(adjusted_projection, use_container_width=True)

        persist_columns = st.columns(3)
        if persist_columns[0].button("Persist assumptions and scenarios", key="v2_persist_assumptions"):
            session = SessionLocal()
            try:
                persist_forecast_assumptions(session, company_name, assumptions)
                persist_forecast_scenarios(session, company_name, scenario_table)
            finally:
                session.close()
            st.success("V2 assumptions and scenarios were persisted.")
        if persist_columns[1].button("Persist approved actions", key="v2_persist_actions"):
            approved_actions = edited_actions_frame.loc[edited_actions_frame["approval_status"].astype(str).str.lower() == "approved"].copy()
            session = SessionLocal()
            try:
                result = persist_cash_gap_actions(session, company_name, approved_actions)
            finally:
                session.close()
            st.success(f"Persisted {result.stored_rows} approved actions.")
        if persist_columns[2].button("Persist adjusted forecast run", key="v2_persist_adjusted_run"):
            session = SessionLocal()
            try:
                run_id = persist_forecast_run(
                    session,
                    company_name,
                    scenario_name,
                    adjusted_projection,
                    opening_balance,
                    run_type="v2_action_adjusted",
                )
            finally:
                session.close()
            st.success(f"Saved v2 adjusted forecast run #{run_id}.")

    with stats_tab:
        section_intro("Model evidence", "Extended statistical forecasting", "Sales, purchases, fixed-cost growth and seasonal cash patterns are reported with validation metrics and confidence reasons.")
        for metric_name, bundles in statistical_suite.items():
            st.markdown(f"**{metric_name.replace('_', ' ').title()}**")
            for bundle in bundles:
                st.caption(
                    f"{bundle.model_name}: confidence={bundle.confidence_level}; "
                    f"history={bundle.history_points}; validation={bundle.validation_points}; "
                    f"MAE={bundle.mae}; RMSE={bundle.rmse}; MAPE={bundle.mape}. {bundle.confidence_reason}"
                )
                if not bundle.forecast.empty:
                    st.dataframe(bundle.forecast, use_container_width=True)
            st.divider()

        analytics_columns = st.columns(2)
        with analytics_columns[0]:
            st.write("Customer payment patterns")
            if customer_patterns.summary.empty:
                st.caption(customer_patterns.confidence_reason)
            else:
                st.caption(f"Confidence: {customer_patterns.confidence_level}. {customer_patterns.confidence_reason}")
                st.dataframe(customer_patterns.summary, use_container_width=True)
        with analytics_columns[1]:
            st.write("Vendor payment patterns")
            if vendor_patterns.summary.empty:
                st.caption(vendor_patterns.confidence_reason)
            else:
                st.caption(f"Confidence: {vendor_patterns.confidence_level}. {vendor_patterns.confidence_reason}")
                st.dataframe(vendor_patterns.summary, use_container_width=True)

        if st.button("Persist statistical outputs and analytics", key="v2_persist_stats"):
            session = SessionLocal()
            try:
                for metric_name, bundles in statistical_suite.items():
                    for bundle in bundles:
                        if not bundle.forecast.empty:
                            persist_statistical_forecasts(
                                session,
                                company_name,
                                metric_name,
                                bundle.model_name,
                                bundle.forecast,
                                bundle.confidence_level,
                                bundle.confidence_reason,
                                bundle.mae,
                                bundle.rmse,
                                bundle.mape,
                            )
                if not customer_patterns.summary.empty:
                    persist_customer_payment_patterns(session, company_name, customer_patterns.summary)
                if not vendor_patterns.summary.empty:
                    persist_vendor_payment_patterns(session, company_name, vendor_patterns.summary)
            finally:
                session.close()
            st.success("Persisted v2 statistical outputs and analytics.")

    with saved_runs_tab:
        section_intro("History", "Saved V2 data", "Reopen prior forecasts and persisted actions for review and audit support.")
        run_session = SessionLocal()
        try:
            saved_runs = list_forecast_runs(run_session, company_name)
            saved_actions = list_cash_gap_actions(run_session, company_name)
        finally:
            run_session.close()

        st.write("Forecast runs")
        if saved_runs.empty:
            st.info("No forecast runs saved yet.")
        else:
            st.dataframe(saved_runs, use_container_width=True)
            selected_run_id = st.selectbox("Saved run", saved_runs["run_id"].tolist(), key="v2_saved_run_id")
            run_session = SessionLocal()
            try:
                saved_projection = load_forecast_results(run_session, int(selected_run_id))
            finally:
                run_session.close()
            if not saved_projection.empty:
                summary = build_forecast_run_summary(saved_projection)
                st.caption(
                    f"Days={summary['days']}, Min balance={summary['min_balance']}, "
                    f"Negative days={summary['negative_days']}, Total receipts={summary['total_receipts']}, "
                    f"Total payments={summary['total_payments']}"
                )
                st.dataframe(saved_projection, use_container_width=True)

        st.write("Persisted cash-gap actions")
        if saved_actions.empty:
            st.info("No actions persisted yet.")
        else:
            st.dataframe(saved_actions, use_container_width=True)
