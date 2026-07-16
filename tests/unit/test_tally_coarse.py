from __future__ import annotations

from datetime import date

import pandas as pd

from msme_cashflow_app.validation.import_validation import validate_bank_statement, validate_purchase_register, validate_sales_register
from msme_cashflow_app_v3.connectors import tally_odbc as t


def test_parse_amount_handles_tally_dr_cr_strings() -> None:
    assert t._parse_amount("1,234.56 Dr") == 1234.56
    assert t._parse_amount("500 Cr") == -500.0
    assert t._parse_amount(-42.0) == -42.0
    assert t._parse_amount("") == 0.0
    assert t._parse_amount(None) == 0.0


def test_coarse_receivables_pass_the_real_validator() -> None:
    debtors = pd.DataFrame({"name": ["Acme Traders", "Metro Foods"], "balance": [120000.0, 45000.5]})
    sales = t._receivables_frame(debtors, date(2026, 7, 12), 30)
    _, result = validate_sales_register(sales)
    assert result.is_valid, [(i.column, i.message) for i in result.issues]
    assert set(sales["customer_name"]) == {"Acme Traders", "Metro Foods"}
    assert float(sales["outstanding_amount"].sum()) == 165000.5


def test_coarse_payables_pass_the_real_validator() -> None:
    creditors = pd.DataFrame({"name": ["ABC Supplies"], "balance": [-80000.0]})
    purchases = t._payables_frame(creditors, date(2026, 7, 12), 30)
    _, result = validate_purchase_register(purchases)
    assert result.is_valid, [(i.column, i.message) for i in result.issues]
    assert float(purchases["outstanding_amount"].sum()) == 80000.0


def test_coarse_bank_rolls_up_opening_cash_and_validates() -> None:
    banks = pd.DataFrame({"name": ["HDFC Bank", "Cash"], "balance": [300000.0, 15000.0]})
    bank = t._bank_frame(banks, date(2026, 7, 12))
    _, result = validate_bank_statement(bank)
    assert result.is_valid, [(i.column, i.message) for i in result.issues]
    assert float(bank["closing_balance"].iloc[-1]) == 315000.0


def test_coarse_empty_categories_still_produce_valid_placeholder_registers() -> None:
    _, sr = validate_sales_register(t._receivables_frame(pd.DataFrame({"name": [], "balance": []}), date(2026, 7, 12), 30))
    _, pr = validate_purchase_register(t._payables_frame(pd.DataFrame({"name": [], "balance": []}), date(2026, 7, 12), 30))
    assert sr.is_valid and pr.is_valid


def test_coarse_bank_nets_overdrawn_accounts_and_validates() -> None:
    banks = pd.DataFrame({"name": ["HDFC Bank", "Cash", "SBI Current"], "balance": [300000.0, 15000.0, -40000.0]})
    bank = t._bank_frame(banks, date(2026, 7, 12))
    _, result = validate_bank_statement(bank)
    assert result.is_valid, [(i.column, i.message) for i in result.issues]
    # net cash = 300000 + 15000 - 40000; the overdrawn account subtracts instead of vanishing
    assert float(bank["closing_balance"].iloc[-1]) == 275000.0
    overdrawn = bank[bank["credit"] > 0]
    assert len(overdrawn) == 1 and float(overdrawn.iloc[0]["credit"]) == 40000.0


def test_classify_ledgers_excludes_od_and_loan_groups_from_cash() -> None:
    led = pd.DataFrame(
        {
            "name": ["HDFC Bank", "SBI Current", "Petty Cash", "HDFC OD", "OCC Facility", "Term Loan Bank", "Cash Custody", "Acme", "ABC Supplies"],
            "parent_l": ["bank accounts", "bank accounts", "cash-in-hand", "bank od a/c", "bank occ a/c", "bank loans", "cash custody", "sundry debtors", "sundry creditors"],
            "balance": [300000.0, -40000.0, 15000.0, -250000.0, -100000.0, -500000.0, 5000.0, 90000.0, -60000.0],
        }
    )
    debtors, creditors, banks = t._classify_ledgers(led)
    # OD / OCC / loan groups are borrowings, not cash; word boundaries keep "Custody" included
    assert set(banks["name"]) == {"HDFC Bank", "SBI Current", "Petty Cash", "Cash Custody"}
    assert set(debtors["name"]) == {"Acme"}
    assert set(creditors["name"]) == {"ABC Supplies"}


def test_bank_statement_validator_allows_overdraft_closing_balance() -> None:
    frame = pd.DataFrame(
        [
            {"transaction_date": date(2026, 7, 12), "description": "Balance · HDFC Bank", "debit": 1000.0, "credit": 0.0, "closing_balance": 1000.0},
            {"transaction_date": date(2026, 7, 12), "description": "Balance · SBI Current", "debit": 0.0, "credit": 2500.0, "closing_balance": -1500.0},
        ]
    )
    _, result = validate_bank_statement(frame)
    assert result.is_valid, [(i.column, i.message) for i in result.issues]


def test_bank_statement_validator_still_flags_non_numeric_closing_balance() -> None:
    frame = pd.DataFrame(
        [
            {"transaction_date": date(2026, 7, 12), "description": "Balance · HDFC Bank", "debit": 1000.0, "credit": 0.0, "closing_balance": "not-a-number"},
        ]
    )
    _, result = validate_bank_statement(frame)
    assert not result.is_valid
    assert any(issue.column == "closing_balance" for issue in result.issues)
