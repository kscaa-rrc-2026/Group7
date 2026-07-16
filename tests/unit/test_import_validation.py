from __future__ import annotations

import pandas as pd

from msme_cashflow_app.validation.import_validation import (
    validate_bank_statement,
    validate_purchase_register,
    validate_sales_register,
)


def test_validate_sales_register_accepts_partial_receipts_when_amounts_reconcile() -> None:
    frame = pd.DataFrame(
        [
            {
                "Invoice Number": "INV-001",
                "Invoice Date": "2026-07-01",
                "Customer Name": "Apex Retail",
                "Invoice Amount": 1000,
                "Due Date": "2026-07-15",
                "Amount Received": 400,
                "Outstanding Amount": 600,
            }
        ]
    )

    normalized, result = validate_sales_register(frame)

    assert result.is_valid is True
    assert normalized.columns.tolist()[0] == "invoice_number"


def test_validate_sales_register_rejects_duplicate_invoice_and_invalid_outstanding_amount() -> None:
    frame = pd.DataFrame(
        [
            {
                "Invoice Number": "INV-002",
                "Invoice Date": "2026-07-01",
                "Customer Name": "Blue Leaf",
                "Invoice Amount": 800,
                "Due Date": "2026-07-10",
                "Amount Received": 100,
                "Outstanding Amount": 900,
            },
            {
                "Invoice Number": "INV-002",
                "Invoice Date": "2026-07-01",
                "Customer Name": "Blue Leaf",
                "Invoice Amount": 800,
                "Due Date": "2026-07-10",
                "Amount Received": 100,
                "Outstanding Amount": 700,
            },
        ]
    )

    _, result = validate_sales_register(frame)
    messages = {issue.message for issue in result.issues}

    assert result.is_valid is False
    assert "Duplicate record detected." in messages
    assert "Outstanding amount exceeds the original document value." in messages


def test_validate_purchase_register_rejects_negative_payment_values() -> None:
    frame = pd.DataFrame(
        [
            {
                "Bill Number": "BILL-001",
                "Bill Date": "2026-07-05",
                "Vendor Name": "Steel Suppliers",
                "Bill Amount": 500,
                "Due Date": "2026-07-25",
                "Amount Paid": -25,
                "Outstanding Amount": 525,
            }
        ]
    )

    _, result = validate_purchase_register(frame)

    assert result.is_valid is False
    assert any(issue.column == "amount_paid" and "Negative amount" in issue.message for issue in result.issues)


def test_validate_bank_statement_rejects_invalid_debit_credit_combination() -> None:
    frame = pd.DataFrame(
        [
            {
                "Transaction Date": "2026-07-01",
                "Description": "Invalid row",
                "Debit": 100,
                "Credit": 25,
                "Closing Balance": 5000,
            }
        ]
    )

    _, result = validate_bank_statement(frame)

    assert result.is_valid is False
    assert any("cannot both be positive" in issue.message for issue in result.issues)


def test_validate_sales_register_accepts_common_header_aliases() -> None:
    frame = pd.DataFrame(
        [
            {
                "Invoice No": "INV-003",
                "Invoice Date": "2026-07-01",
                "Customer Name": "Northwind",
                "Invoice Amt": 1200,
                "Due Date": "2026-07-20",
                "Received Amount": 200,
                "Outstanding": 1000,
            }
        ]
    )

    normalized, result = validate_sales_register(frame)

    assert result.is_valid is True
    assert "invoice_number" in normalized.columns
    assert "invoice_amount" in normalized.columns
    assert "amount_received" in normalized.columns
    assert "outstanding_amount" in normalized.columns


def test_validate_sales_register_accepts_total_invoice_alias() -> None:
    frame = pd.DataFrame(
        [
            {
                "Invoice No": "INV-004",
                "Invoice Date": "2026-07-01",
                "Customer Name": "Orbit",
                "Total Invoice": 1500,
                "Due Date": "2026-07-22",
                "Amount Received": 500,
                "Outstanding Amount": 1000,
            }
        ]
    )

    normalized, result = validate_sales_register(frame)

    assert result.is_valid is True
    assert "invoice_amount" in normalized.columns


def test_validate_purchase_register_accepts_common_header_aliases() -> None:
    frame = pd.DataFrame(
        [
            {
                "Bill No": "BILL-003",
                "Bill Date": "2026-07-05",
                "Vendor Name": "Steel Suppliers",
                "Bill Amt": 700,
                "Due Date": "2026-07-25",
                "Paid Amount": 100,
                "Outstanding": 600,
            }
        ]
    )

    normalized, result = validate_purchase_register(frame)

    assert result.is_valid is True
    assert "bill_number" in normalized.columns
    assert "bill_amount" in normalized.columns
    assert "amount_paid" in normalized.columns
    assert "outstanding_amount" in normalized.columns


def test_validate_purchase_register_accepts_total_bill_alias() -> None:
    frame = pd.DataFrame(
        [
            {
                "Bill No": "BILL-004",
                "Bill Date": "2026-07-05",
                "Vendor Name": "Supply Co",
                "Total Bill": 900,
                "Due Date": "2026-07-25",
                "Amount Paid": 200,
                "Outstanding Amount": 700,
            }
        ]
    )

    normalized, result = validate_purchase_register(frame)

    assert result.is_valid is True
    assert "bill_amount" in normalized.columns


def test_validate_bank_statement_accepts_particulars_alias() -> None:
    frame = pd.DataFrame(
        [
            {
                "Txn Date": "2026-07-01",
                "Particulars": "Opening balance",
                "Debit": 0,
                "Credit": 1000,
                "Closing Bal": 1000,
            }
        ]
    )

    normalized, result = validate_bank_statement(frame)

    assert result.is_valid is True
    assert "transaction_date" in normalized.columns
    assert "description" in normalized.columns
    assert "closing_balance" in normalized.columns
