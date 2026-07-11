from __future__ import annotations

from datetime import date

import pandas as pd


def _numeric(frame: pd.DataFrame, column: str) -> pd.Series:
    return pd.to_numeric(frame.get(column, pd.Series(0.0, index=frame.index)), errors="coerce").fillna(0.0)


def build_aging_report(
    frame: pd.DataFrame,
    party_column: str,
    due_date_column: str,
    amount_column: str,
    as_of_date: date,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    if frame.empty:
        return pd.DataFrame(), pd.DataFrame()
    detail = frame.copy()
    detail["due_date"] = pd.to_datetime(detail[due_date_column], errors="coerce")
    detail["outstanding_amount"] = _numeric(detail, amount_column)
    detail["days_overdue"] = (pd.Timestamp(as_of_date) - detail["due_date"]).dt.days.fillna(0).clip(lower=0).astype(int)
    detail["aging_bucket"] = pd.cut(
        detail["days_overdue"],
        bins=[-1, 0, 30, 60, 90, float("inf")],
        labels=["Current", "1-30", "31-60", "61-90", "90+"],
    )
    detail["party"] = detail[party_column].astype(str)
    summary = detail.groupby(["party", "aging_bucket"], observed=False)["outstanding_amount"].sum().unstack(fill_value=0).reset_index()
    summary["total_outstanding"] = summary.drop(columns=["party"]).sum(axis=1)
    summary = summary.sort_values("total_outstanding", ascending=False).reset_index(drop=True)
    return detail, summary


def build_concentration_report(frame: pd.DataFrame, party_column: str, amount_column: str, label: str) -> pd.DataFrame:
    if frame.empty:
        return pd.DataFrame(columns=[label, "exposure", "exposure_pct", "risk_flag"])
    prepared = frame.copy()
    prepared["exposure"] = _numeric(prepared, amount_column)
    grouped = prepared.groupby(party_column, dropna=False)["exposure"].sum().reset_index()
    grouped = grouped.rename(columns={party_column: label}).sort_values("exposure", ascending=False).reset_index(drop=True)
    total = float(grouped["exposure"].sum())
    grouped["exposure_pct"] = grouped["exposure"].div(total if total else 1.0).mul(100).round(2)
    grouped["risk_flag"] = grouped["exposure_pct"].ge(20).map({True: "High concentration", False: "Monitor"})
    return grouped


def apply_cash_stress(projection: pd.DataFrame, receipt_delay_days: int = 0, payment_factor: float = 1.0, receipt_factor: float = 1.0) -> pd.DataFrame:
    if projection.empty:
        return projection.copy()
    stressed = projection.copy()
    stressed["expected_receipts"] = _numeric(stressed, "expected_receipts") * float(receipt_factor)
    stressed["expected_payments"] = _numeric(stressed, "expected_payments") * float(payment_factor)
    if receipt_delay_days > 0:
        stressed["expected_receipts"] = stressed["expected_receipts"].shift(int(receipt_delay_days), fill_value=0.0)
    running = float(stressed.iloc[0].get("opening_balance", 0.0))
    for index in stressed.index:
        stressed.at[index, "opening_balance"] = round(running, 2)
        closing = running + float(stressed.at[index, "expected_receipts"]) + float(stressed.at[index, "other_inflows"]) - float(stressed.at[index, "expected_payments"]) - float(stressed.at[index, "other_outflows"])
        stressed.at[index, "closing_balance"] = round(closing, 2)
        running = closing
    return stressed


def build_sensitivity_matrix(projection: pd.DataFrame, minimum_cash_buffer: float) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    for delay in [0, 7, 15, 30]:
        for payment_inflation in [0.00, 0.05, 0.10, 0.20]:
            stressed = apply_cash_stress(projection, delay, 1.0 + payment_inflation)
            minimum = float(stressed["closing_balance"].min()) if not stressed.empty else 0.0
            rows.append({"receipt_delay_days": delay, "payment_inflation_pct": payment_inflation * 100, "minimum_cash": round(minimum, 2), "funding_gap": round(max(float(minimum_cash_buffer) - minimum, 0.0), 2), "status": "breach" if minimum < float(minimum_cash_buffer) else "within buffer"})
    return pd.DataFrame(rows)


def build_reverse_stress_test(projection: pd.DataFrame, minimum_cash_buffer: float, maximum_delay_days: int = 90) -> dict[str, object]:
    for delay in range(0, maximum_delay_days + 1):
        stressed = apply_cash_stress(projection, receipt_delay_days=delay)
        minimum = float(stressed["closing_balance"].min()) if not stressed.empty else 0.0
        if minimum < float(minimum_cash_buffer):
            return {"first_breach_delay_days": delay, "minimum_cash_at_breach": round(minimum, 2), "status": "breach found"}
    return {"first_breach_delay_days": None, "minimum_cash_at_breach": None, "status": "no breach within tested delay range"}


def calculate_cash_runway(projection: pd.DataFrame, minimum_cash_buffer: float) -> int | None:
    if projection.empty:
        return None
    breaches = projection.index[_numeric(projection, "closing_balance") < float(minimum_cash_buffer)].tolist()
    return int(breaches[0]) if breaches else len(projection.index)


def build_risk_register(
    projection: pd.DataFrame,
    minimum_cash_buffer: float,
    funding_need: float,
    manufacturing_plan: pd.DataFrame,
    covenants: pd.DataFrame,
    customer_concentration: pd.DataFrame,
    supplier_concentration: pd.DataFrame,
) -> pd.DataFrame:
    risks: list[dict[str, object]] = []
    minimum_cash = float(_numeric(projection, "closing_balance").min()) if not projection.empty else 0.0
    if minimum_cash < float(minimum_cash_buffer):
        risks.append({"risk": "Liquidity buffer breach", "severity": "high", "exposure": max(float(minimum_cash_buffer) - minimum_cash, 0.0), "owner": "Treasury", "mitigation": "Execute approved funding waterfall"})
    if funding_need > 0:
        risks.append({"risk": "Unfunded liquidity gap", "severity": "high", "exposure": funding_need, "owner": "CFO", "mitigation": "Approve facility or working-capital actions"})
    if not manufacturing_plan.empty and float(manufacturing_plan["capacity_shortfall_units"].sum()) > 0:
        risks.append({"risk": "Production capacity shortfall", "severity": "high", "exposure": float(manufacturing_plan["capacity_shortfall_units"].sum()), "owner": "Operations", "mitigation": "Review overtime, subcontracting, or demand timing"})
    if not covenants.empty and (covenants["status"] == "breach").any():
        risks.append({"risk": "Covenant headroom breach", "severity": "high", "exposure": int((covenants["status"] == "breach").sum()), "owner": "Treasury", "mitigation": "Reforecast debt and negotiate headroom"})
    for concentration, owner in [(customer_concentration, "Sales"), (supplier_concentration, "Procurement")]:
        if not concentration.empty and (concentration["risk_flag"] == "High concentration").any():
            risks.append({"risk": "Counterparty concentration", "severity": "medium", "exposure": float(concentration.iloc[0]["exposure_pct"]), "owner": owner, "mitigation": "Diversify exposure and monitor payment behavior"})
    if not risks:
        risks.append({"risk": "No material modeled exception", "severity": "low", "exposure": 0.0, "owner": "Finance", "mitigation": "Continue monitoring on the next forecast cycle"})
    return pd.DataFrame(risks)


def build_management_recommendations(risks: pd.DataFrame, sensitivity: pd.DataFrame) -> pd.DataFrame:
    recommendations: list[dict[str, object]] = []
    if not risks.empty:
        for row in risks.head(5).to_dict("records"):
            recommendations.append({"priority": row["severity"], "decision": row["mitigation"], "owner": row["owner"], "why_now": row["risk"], "expected_outcome": row["exposure"]})
    if not sensitivity.empty and (sensitivity["status"] == "breach").any():
        worst = sensitivity.loc[sensitivity["funding_gap"].idxmax()]
        recommendations.append({"priority": "high", "decision": "Approve downside liquidity contingency", "owner": "CFO", "why_now": f"{int(worst['receipt_delay_days'])}-day delay / {float(worst['payment_inflation_pct']):.0f}% payment inflation breaches buffer", "expected_outcome": float(worst["funding_gap"])})
    return pd.DataFrame(recommendations).drop_duplicates(subset=["decision"]) if recommendations else pd.DataFrame(columns=["priority", "decision", "owner", "why_now", "expected_outcome"])
