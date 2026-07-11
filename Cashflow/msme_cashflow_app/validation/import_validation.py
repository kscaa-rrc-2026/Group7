from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from typing import Callable

import pandas as pd


COLUMN_ALIASES = {
    "invoice_no": "invoice_number",
    "invoice_no.": "invoice_number",
    "invoice_num": "invoice_number",
    "invoice_amt": "invoice_amount",
    "total_invoice": "invoice_amount",
    "received_amount": "amount_received",
    "amount_recvd": "amount_received",
    "outstanding": "outstanding_amount",
    "bill_no": "bill_number",
    "bill_no.": "bill_number",
    "bill_num": "bill_number",
    "bill_amt": "bill_amount",
    "total_bill": "bill_amount",
    "paid_amount": "amount_paid",
    "amount_payable_outstanding": "outstanding_amount",
    "txn_date": "transaction_date",
    "transaction_dt": "transaction_date",
    "particulars": "description",
    "narration": "description",
    "closing_bal": "closing_balance",
    "closing_balance_amount": "closing_balance",
}


@dataclass(slots=True)
class ValidationIssue:
    row_identifier: str
    column: str
    message: str
    severity: str = "error"


@dataclass(slots=True)
class ValidationResult:
    dataset_name: str
    issues: list[ValidationIssue] = field(default_factory=list)

    @property
    def is_valid(self) -> bool:
        return not any(issue.severity == "error" for issue in self.issues)

    def add_issue(self, row_identifier: str, column: str, message: str, severity: str = "error") -> None:
        self.issues.append(
            ValidationIssue(
                row_identifier=row_identifier,
                column=column,
                message=message,
                severity=severity,
            )
        )


def _normalize_columns(frame: pd.DataFrame) -> pd.DataFrame:
    normalized = frame.copy()
    cleaned_columns = [
        str(column)
        .strip()
        .lower()
        .replace(" ", "_")
        .replace("-", "_")
        .replace("/", "_")
        for column in normalized.columns
    ]
    normalized.columns = [COLUMN_ALIASES.get(column, column) for column in cleaned_columns]
    return normalized


def _row_id(frame: pd.DataFrame, row_index: int, primary_column: str) -> str:
    value = frame.iloc[row_index].get(primary_column)
    if pd.notna(value):
        return str(value)
    return f"row_{row_index + 2}"


def _coerce_decimal(value: object) -> Decimal | None:
    if pd.isna(value):
        return None
    try:
        return Decimal(str(value)).quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError):
        return None


def _validate_required_columns(
    frame: pd.DataFrame,
    required_columns: set[str],
    result: ValidationResult,
) -> None:
    missing_columns = sorted(required_columns.difference(frame.columns))
    for column in missing_columns:
        result.add_issue("dataset", column, "Required column is missing.")


def _validate_dates(
    frame: pd.DataFrame,
    date_columns: list[str],
    result: ValidationResult,
    primary_column: str,
) -> None:
    for column in date_columns:
        parsed = pd.to_datetime(frame[column], errors="coerce")
        invalid_mask = frame[column].notna() & parsed.isna()
        for index in frame.index[invalid_mask]:
            result.add_issue(_row_id(frame, index, primary_column), column, "Invalid date format.")


def _validate_missing_values(
    frame: pd.DataFrame,
    required_columns: list[str],
    result: ValidationResult,
    primary_column: str,
) -> None:
    for column in required_columns:
        missing_mask = frame[column].isna() | (frame[column].astype(str).str.strip() == "")
        for index in frame.index[missing_mask]:
            result.add_issue(_row_id(frame, index, primary_column), column, "Required value is missing.")


def _validate_duplicates(
    frame: pd.DataFrame,
    duplicate_columns: list[str],
    result: ValidationResult,
    primary_column: str,
) -> None:
    duplicated_mask = frame.duplicated(subset=duplicate_columns, keep=False)
    for index in frame.index[duplicated_mask]:
        result.add_issue(_row_id(frame, index, primary_column), ",".join(duplicate_columns), "Duplicate record detected.")


def _validate_non_negative_amounts(
    frame: pd.DataFrame,
    amount_columns: list[str],
    result: ValidationResult,
    primary_column: str,
) -> None:
    for column in amount_columns:
        coerced = frame[column].apply(_coerce_decimal)
        invalid_mask = frame[column].notna() & coerced.isna()
        negative_mask = coerced.apply(lambda value: value is not None and value < 0)

        for index in frame.index[invalid_mask]:
            result.add_issue(_row_id(frame, index, primary_column), column, "Amount must be numeric.")
        for index in frame.index[negative_mask]:
            result.add_issue(_row_id(frame, index, primary_column), column, "Negative amount is not allowed.")


def _validate_partial_amounts(
    frame: pd.DataFrame,
    gross_column: str,
    realized_column: str,
    outstanding_column: str,
    result: ValidationResult,
    primary_column: str,
) -> None:
    for index, row in frame.iterrows():
        gross_amount = _coerce_decimal(row[gross_column])
        realized_amount = _coerce_decimal(row[realized_column])
        outstanding_amount = _coerce_decimal(row[outstanding_column])
        row_identifier = _row_id(frame, index, primary_column)

        if gross_amount is None or realized_amount is None or outstanding_amount is None:
            continue
        if realized_amount > gross_amount:
            result.add_issue(row_identifier, realized_column, "Received or paid amount exceeds the original document value.")
        if outstanding_amount > gross_amount:
            result.add_issue(row_identifier, outstanding_column, "Outstanding amount exceeds the original document value.")
        if realized_amount + outstanding_amount != gross_amount:
            result.add_issue(
                row_identifier,
                f"{realized_column},{outstanding_column}",
                "Realized and outstanding amounts must add up to the original document value.",
            )


def _run_common_validations(
    frame: pd.DataFrame,
    dataset_name: str,
    required_columns: set[str],
    date_columns: list[str],
    amount_columns: list[str],
    duplicate_columns: list[str],
    primary_column: str,
    extra_validation: Callable[[pd.DataFrame, ValidationResult], None] | None = None,
) -> tuple[pd.DataFrame, ValidationResult]:
    normalized = _normalize_columns(frame)
    result = ValidationResult(dataset_name=dataset_name)

    _validate_required_columns(normalized, required_columns, result)
    if not required_columns.issubset(normalized.columns):
        return normalized, result

    _validate_dates(normalized, date_columns, result, primary_column)
    _validate_missing_values(normalized, list(required_columns), result, primary_column)
    _validate_duplicates(normalized, duplicate_columns, result, primary_column)
    _validate_non_negative_amounts(normalized, amount_columns, result, primary_column)

    if extra_validation is not None:
        extra_validation(normalized, result)

    return normalized, result


def validate_sales_register(frame: pd.DataFrame) -> tuple[pd.DataFrame, ValidationResult]:
    required_columns = {
        "invoice_number",
        "invoice_date",
        "customer_name",
        "invoice_amount",
        "due_date",
        "amount_received",
        "outstanding_amount",
    }

    def extra_validation(normalized: pd.DataFrame, result: ValidationResult) -> None:
        _validate_partial_amounts(
            normalized,
            gross_column="invoice_amount",
            realized_column="amount_received",
            outstanding_column="outstanding_amount",
            result=result,
            primary_column="invoice_number",
        )

    return _run_common_validations(
        frame=frame,
        dataset_name="sales_register",
        required_columns=required_columns,
        date_columns=["invoice_date", "due_date"],
        amount_columns=["invoice_amount", "amount_received", "outstanding_amount"],
        duplicate_columns=["invoice_number"],
        primary_column="invoice_number",
        extra_validation=extra_validation,
    )


def validate_purchase_register(frame: pd.DataFrame) -> tuple[pd.DataFrame, ValidationResult]:
    required_columns = {
        "bill_number",
        "bill_date",
        "vendor_name",
        "bill_amount",
        "due_date",
        "amount_paid",
        "outstanding_amount",
    }

    def extra_validation(normalized: pd.DataFrame, result: ValidationResult) -> None:
        _validate_partial_amounts(
            normalized,
            gross_column="bill_amount",
            realized_column="amount_paid",
            outstanding_column="outstanding_amount",
            result=result,
            primary_column="bill_number",
        )

    return _run_common_validations(
        frame=frame,
        dataset_name="purchase_register",
        required_columns=required_columns,
        date_columns=["bill_date", "due_date"],
        amount_columns=["bill_amount", "amount_paid", "outstanding_amount"],
        duplicate_columns=["bill_number"],
        primary_column="bill_number",
        extra_validation=extra_validation,
    )


def validate_bank_statement(frame: pd.DataFrame) -> tuple[pd.DataFrame, ValidationResult]:
    required_columns = {
        "transaction_date",
        "description",
        "debit",
        "credit",
        "closing_balance",
    }

    def extra_validation(normalized: pd.DataFrame, result: ValidationResult) -> None:
        for index, row in normalized.iterrows():
            row_identifier = _row_id(normalized, index, "description")
            debit = _coerce_decimal(row["debit"])
            credit = _coerce_decimal(row["credit"])

            if debit is None or credit is None:
                continue
            if debit > 0 and credit > 0:
                result.add_issue(row_identifier, "debit,credit", "Debit and credit cannot both be positive in the same row.")
            if debit == 0 and credit == 0:
                result.add_issue(row_identifier, "debit,credit", "At least one of debit or credit must be greater than zero.")

    return _run_common_validations(
        frame=frame,
        dataset_name="bank_statement",
        required_columns=required_columns,
        date_columns=["transaction_date"],
        amount_columns=["debit", "credit", "closing_balance"],
        duplicate_columns=["transaction_date", "description", "debit", "credit", "closing_balance"],
        primary_column="description",
        extra_validation=extra_validation,
    )
