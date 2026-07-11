from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

import pandas as pd


@dataclass(slots=True)
class PatternAnalysisResult:
    summary: pd.DataFrame
    confidence_level: str
    confidence_reason: str


def _confidence_for_sample_size(sample_size: int) -> tuple[str, str]:
    if sample_size >= 12:
        return "high", "At least 12 realized transactions are available."
    if sample_size >= 6:
        return "medium", "Between 6 and 11 realized transactions are available."
    return "low", "Fewer than 6 realized transactions are available."


def _prepare_realized_transactions(frame: pd.DataFrame, party_column: str, realized_date_column: str) -> pd.DataFrame:
    if frame.empty:
        return frame.copy()

    prepared = frame.copy()
    prepared["invoice_or_bill_date"] = pd.to_datetime(prepared.iloc[:, 1] if "invoice_date" not in prepared.columns and "bill_date" not in prepared.columns else prepared.get("invoice_date", prepared.get("bill_date")), errors="coerce")
    if "invoice_date" in prepared.columns:
        prepared["invoice_or_bill_date"] = pd.to_datetime(prepared["invoice_date"], errors="coerce")
    if "bill_date" in prepared.columns:
        prepared["invoice_or_bill_date"] = pd.to_datetime(prepared["bill_date"], errors="coerce")
    prepared["due_date"] = pd.to_datetime(prepared["due_date"], errors="coerce")
    prepared["realized_date"] = pd.to_datetime(prepared[realized_date_column], errors="coerce")
    prepared["realized_amount"] = pd.to_numeric(
        prepared.get("amount_received", prepared.get("amount_paid")),
        errors="coerce",
    )
    prepared["gross_amount"] = pd.to_numeric(
        prepared.get("invoice_amount", prepared.get("bill_amount")),
        errors="coerce",
    )
    prepared = prepared.dropna(subset=[party_column, "invoice_or_bill_date", "due_date", "realized_date", "realized_amount", "gross_amount"])
    prepared = prepared.loc[prepared["realized_amount"] > 0].copy()
    prepared["days_to_realize"] = (prepared["realized_date"] - prepared["invoice_or_bill_date"]).dt.days
    prepared["days_from_due_date"] = (prepared["realized_date"] - prepared["due_date"]).dt.days
    prepared["paid_on_time"] = prepared["days_from_due_date"] <= 0
    return prepared


def analyze_customer_payment_patterns(sales_register: pd.DataFrame, realized_date_column: str = "payment_date") -> PatternAnalysisResult:
    prepared = _prepare_realized_transactions(sales_register, "customer_name", realized_date_column)
    if prepared.empty:
        return PatternAnalysisResult(
            summary=pd.DataFrame(),
            confidence_level="low",
            confidence_reason=f"No realized customer transactions found in column '{realized_date_column}'.",
        )

    grouped = prepared.groupby("customer_name")
    summary = grouped.agg(
        average_collection_days=("days_to_realize", "mean"),
        median_collection_days=("days_to_realize", "median"),
        collection_days_std_dev=("days_to_realize", "std"),
        percent_paid_on_time=("paid_on_time", "mean"),
        percent_overdue=("paid_on_time", lambda series: 1 - series.mean()),
    ).reset_index()

    for days in (7, 15, 30, 60):
        metric = grouped["days_to_realize"].apply(lambda values, threshold=days: (values <= threshold).mean()).reset_index(name=f"probability_within_{days}_days")
        summary = summary.merge(metric, on="customer_name", how="left")

    for percentage_column in [column for column in summary.columns if column.startswith("percent_") or column.startswith("probability_")]:
        summary[percentage_column] = (summary[percentage_column] * 100).round(2)
    numeric_columns = [column for column in summary.columns if column not in {"customer_name"}]
    summary[numeric_columns] = summary[numeric_columns].fillna(0).round(2)

    confidence_level, confidence_reason = _confidence_for_sample_size(len(prepared.index))
    return PatternAnalysisResult(summary=summary, confidence_level=confidence_level, confidence_reason=confidence_reason)


def analyze_vendor_payment_patterns(purchase_register: pd.DataFrame, realized_date_column: str = "payment_date") -> PatternAnalysisResult:
    prepared = _prepare_realized_transactions(purchase_register, "vendor_name", realized_date_column)
    if prepared.empty:
        return PatternAnalysisResult(
            summary=pd.DataFrame(),
            confidence_level="low",
            confidence_reason=f"No realized vendor transactions found in column '{realized_date_column}'.",
        )

    grouped = prepared.groupby("vendor_name")
    summary = grouped.agg(
        average_payment_days=("days_to_realize", "mean"),
        median_payment_days=("days_to_realize", "median"),
        payment_variability=("days_to_realize", "std"),
        typical_delay=("days_from_due_date", "median"),
        percent_paid_on_time=("paid_on_time", "mean"),
    ).reset_index()
    summary["vendor_criticality"] = "review_required"
    percentage_columns = ["percent_paid_on_time"]
    summary[percentage_columns] = (summary[percentage_columns] * 100).round(2)
    numeric_columns = [column for column in summary.columns if column not in {"vendor_name", "vendor_criticality"}]
    summary[numeric_columns] = summary[numeric_columns].fillna(0).round(2)

    confidence_level, confidence_reason = _confidence_for_sample_size(len(prepared.index))
    return PatternAnalysisResult(summary=summary, confidence_level=confidence_level, confidence_reason=confidence_reason)
