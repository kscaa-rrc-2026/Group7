from __future__ import annotations

from datetime import date

import pandas as pd


def _control(name: str, passed: bool, evidence: str, severity: str = "error") -> dict[str, str]:
    return {"control": name, "status": "pass" if passed else "fail", "severity": severity if not passed else "info", "evidence": evidence}


def run_plan_controls(
    sales_register: pd.DataFrame,
    purchase_register: pd.DataFrame,
    bank_statement: pd.DataFrame,
    projection: pd.DataFrame,
    plan_version: str,
    as_of_date: date,
    source_name: str = "register uploads",
) -> pd.DataFrame:
    checks: list[dict[str, str]] = []
    sales_amount = pd.to_numeric(sales_register.get("invoice_amount", 0), errors="coerce").fillna(0.0)
    sales_received = pd.to_numeric(sales_register.get("amount_received", 0), errors="coerce").fillna(0.0)
    sales_outstanding = pd.to_numeric(sales_register.get("outstanding_amount", 0), errors="coerce").fillna(0.0)
    sales_ok = bool(((sales_amount - sales_received - sales_outstanding).abs() <= 0.01).all())
    checks.append(_control("Sales register reconciliation", sales_ok, f"Rows checked: {len(sales_register.index)}"))

    purchase_amount = pd.to_numeric(purchase_register.get("bill_amount", 0), errors="coerce").fillna(0.0)
    purchase_paid = pd.to_numeric(purchase_register.get("amount_paid", 0), errors="coerce").fillna(0.0)
    purchase_outstanding = pd.to_numeric(purchase_register.get("outstanding_amount", 0), errors="coerce").fillna(0.0)
    purchase_ok = bool(((purchase_amount - purchase_paid - purchase_outstanding).abs() <= 0.01).all())
    checks.append(_control("Purchase register reconciliation", purchase_ok, f"Rows checked: {len(purchase_register.index)}"))

    bank_ok = True
    if not bank_statement.empty:
        debit = pd.to_numeric(bank_statement.get("debit", 0), errors="coerce").fillna(0.0)
        credit = pd.to_numeric(bank_statement.get("credit", 0), errors="coerce").fillna(0.0)
        bank_ok = bool(((debit == 0) | (credit == 0)).all())
    checks.append(_control("Bank debit-credit exclusivity", bank_ok, f"Rows checked: {len(bank_statement.index)}"))

    bank_rollforward_ok = True
    if len(bank_statement.index) > 1:
        bank = bank_statement.copy()
        bank["debit"] = pd.to_numeric(bank.get("debit", 0), errors="coerce").fillna(0.0)
        bank["credit"] = pd.to_numeric(bank.get("credit", 0), errors="coerce").fillna(0.0)
        bank["closing_balance"] = pd.to_numeric(bank.get("closing_balance", 0), errors="coerce").fillna(0.0)
        expected = bank["closing_balance"].shift(1) + bank["credit"] - bank["debit"]
        bank_rollforward_ok = bool((expected.iloc[1:] - bank["closing_balance"].iloc[1:]).abs().le(0.02).all())
    checks.append(_control("Bank closing-balance roll-forward", bank_rollforward_ok, f"Rows checked: {len(bank_statement.index)}"))

    projection_ok = True
    if not projection.empty:
        prepared = projection.copy()
        for column in ["opening_balance", "expected_receipts", "other_inflows", "expected_payments", "other_outflows", "closing_balance"]:
            prepared[column] = pd.to_numeric(prepared.get(column, 0), errors="coerce").fillna(0.0)
        expected_closing = prepared["opening_balance"] + prepared["expected_receipts"] + prepared["other_inflows"] - prepared["expected_payments"] - prepared["other_outflows"]
        projection_ok = bool((expected_closing - prepared["closing_balance"]).abs().le(0.02).all())
    checks.append(_control("Cash projection roll-forward", projection_ok, f"Projection rows checked: {len(projection.index)}"))
    checks.append(_control("Planning version present", bool(str(plan_version).strip()), f"Version: {plan_version or 'blank'}"))
    checks.append(_control("Source lineage present", bool(str(source_name).strip()), f"Source: {source_name or 'blank'}"))
    coverage_days = len(projection.index)
    checks.append(_control("One-year plan coverage", coverage_days >= 365, f"As of {as_of_date}; forecast days: {coverage_days}", severity="warning"))
    return pd.DataFrame(checks)


def build_variance_table(
    actual: pd.DataFrame,
    budget: pd.DataFrame,
    latest_estimate: pd.DataFrame,
    value_column: str = "closing_balance",
) -> pd.DataFrame:
    frames: list[pd.DataFrame] = []
    for name, frame in [("actual", actual), ("approved_budget", budget), ("latest_estimate", latest_estimate)]:
        if frame.empty or "month" not in frame.columns or value_column not in frame.columns:
            continue
        current = frame[["month", value_column]].copy()
        current["month"] = pd.to_datetime(current["month"])
        frames.append(current.rename(columns={value_column: name}))
    if not frames:
        return pd.DataFrame(columns=["month"])
    output = frames[0]
    for frame in frames[1:]:
        output = output.merge(frame, on="month", how="outer")
    for column in output.columns:
        if column != "month":
            output[column] = pd.to_numeric(output[column], errors="coerce").fillna(0.0)
    if "actual" in output and "approved_budget" in output:
        output["actual_vs_budget"] = output["actual"] - output["approved_budget"]
    if "latest_estimate" in output and "approved_budget" in output:
        output["latest_estimate_vs_budget"] = output["latest_estimate"] - output["approved_budget"]
    return output.sort_values("month").reset_index(drop=True).round(2)
