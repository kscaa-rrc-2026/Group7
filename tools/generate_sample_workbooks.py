from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

import pandas as pd


OUTPUT_DIR = Path(__file__).resolve().parents[1] / "sample_data_v2"


def _month_start(year: int, month: int) -> date:
    year += (month - 1) // 12
    month = (month - 1) % 12 + 1
    return date(year, month, 1)


def build_sales_register() -> pd.DataFrame:
    customers = ["Apex Retail", "Metro Foods", "Summit Stores", "Orbit Traders", "Greenfield Mart"]
    rows: list[dict[str, object]] = []
    for index in range(60):
        invoice_date = _month_start(2025, 1 + index % 18) + timedelta(days=4 + (index * 3) % 20)
        invoice_amount = 85000 + index * 1800 + (index % 4) * 2500
        received_ratio = [1.00, 0.70, 0.00, 0.85, 1.00][index % 5]
        amount_received = round(invoice_amount * received_ratio, 2)
        rows.append(
            {
                "invoice_number": f"S-2025-{index + 1:04d}",
                "invoice_date": invoice_date,
                "customer_name": customers[index % len(customers)],
                "invoice_amount": invoice_amount,
                "due_date": invoice_date + timedelta(days=15 + index % 10),
                "amount_received": amount_received,
                "outstanding_amount": round(invoice_amount - amount_received, 2),
            }
        )
    return pd.DataFrame(rows)


def build_purchase_register() -> pd.DataFrame:
    vendors = ["Steel Suppliers", "Packaging Co", "Freight Partners", "Utilities Board", "Office Essentials"]
    criticalities = ["critical", "medium", "medium", "low", "low"]
    categories = ["raw_material", "non_critical_expense", "logistics", "utilities", "office"]
    rows: list[dict[str, object]] = []
    for index in range(60):
        bill_date = _month_start(2025, 1 + index % 18) + timedelta(days=2 + (index * 5) % 22)
        bill_amount = 42000 + index * 900 + (index % 3) * 1800
        paid_ratio = [1.00, 0.50, 0.00, 0.80, 1.00][index % 5]
        amount_paid = round(bill_amount * paid_ratio, 2)
        vendor_index = index % len(vendors)
        rows.append(
            {
                "bill_number": f"P-2025-{index + 1:04d}",
                "bill_date": bill_date,
                "vendor_name": vendors[vendor_index],
                "bill_amount": bill_amount,
                "due_date": bill_date + timedelta(days=12 + index % 12),
                "amount_paid": amount_paid,
                "outstanding_amount": round(bill_amount - amount_paid, 2),
                "vendor_criticality": criticalities[vendor_index],
                "category": categories[vendor_index],
            }
        )
    return pd.DataFrame(rows)


def build_bank_statement() -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    balance = 250000.00
    start_date = date(2026, 5, 1)
    rows.append(
        {
            "transaction_date": start_date,
            "description": "Opening Balance",
            "debit": 0.00,
            "credit": balance,
            "closing_balance": balance,
        }
    )
    for index in range(1, 60):
        transaction_date = start_date + timedelta(days=index)
        if index % 2 == 0:
            credit = round(12000 + index * 250 + (index % 4) * 1000, 2)
            debit = 0.00
            balance += credit
            description = f"Customer Receipt {index:03d}"
        else:
            debit = round(7000 + index * 140 + (index % 5) * 500, 2)
            credit = 0.00
            balance -= debit
            description = f"Operating Payment {index:03d}"
        rows.append(
            {
                "transaction_date": transaction_date,
                "description": description,
                "debit": debit,
                "credit": credit,
                "closing_balance": round(balance, 2),
            }
        )
    return pd.DataFrame(rows)


def build_edge_sales_register() -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    customer_names = [
        "Apex Retail",
        "Customer With A Very Long Legal Name For Boundary Testing Private Limited",
        "Walk-in Customer",
    ]
    settlement_patterns = [
        (0.00, 0.00),
        (1.00, 1.00),
        (0.01, 0.99),
        (0.9999, 0.0001),
        (0.50, 0.50),
    ]
    dates = [date(2025, 12, 31), date(2026, 1, 1), date(2026, 2, 28), date(2026, 2, 28), date(2026, 12, 31)]
    for index in range(60):
        invoice_date = dates[index % len(dates)] + timedelta(days=index // len(dates))
        invoice_amount = [0.00, 0.01, 9999999.99, 123456.78, 75000.005][index % 5]
        received_ratio, outstanding_ratio = settlement_patterns[index % 5]
        amount_received = round(invoice_amount * received_ratio, 2)
        outstanding = round(invoice_amount - amount_received, 2)
        if index % 5 == 3:
            outstanding = round(invoice_amount * outstanding_ratio, 2)
            amount_received = round(invoice_amount - outstanding, 2)
        rows.append(
            {
                "invoice_number": f"EDGE-S-{index + 1:04d}",
                "invoice_date": invoice_date,
                "customer_name": customer_names[index % len(customer_names)],
                "invoice_amount": round(invoice_amount, 2),
                "due_date": invoice_date if index % 4 == 0 else invoice_date + timedelta(days=30),
                "amount_received": amount_received,
                "outstanding_amount": outstanding,
            }
        )
    return pd.DataFrame(rows)


def build_edge_purchase_register() -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    vendor_names = [
        "Steel Suppliers",
        "Vendor With A Very Long Registered Business Name For Boundary Testing LLP",
        "Local Emergency Supplier",
    ]
    criticalities = ["critical", "medium", "low"]
    categories = ["raw_material", "non_critical_expense", "emergency_purchase"]
    paid_ratios = [0.00, 1.00, 0.01, 0.9999, 0.50]
    dates = [date(2025, 12, 31), date(2026, 1, 1), date(2026, 2, 28), date(2026, 2, 28), date(2026, 12, 31)]
    for index in range(60):
        bill_date = dates[index % len(dates)] + timedelta(days=index // len(dates))
        bill_amount = [0.00, 0.01, 9999999.99, 54321.987, 45000.50][index % 5]
        amount_paid = round(bill_amount * paid_ratios[index % 5], 2)
        rows.append(
            {
                "bill_number": f"EDGE-P-{index + 1:04d}",
                "bill_date": bill_date,
                "vendor_name": vendor_names[index % len(vendor_names)],
                "bill_amount": round(bill_amount, 2),
                "due_date": bill_date if index % 4 == 0 else bill_date + timedelta(days=45),
                "amount_paid": amount_paid,
                "outstanding_amount": round(bill_amount - amount_paid, 2),
                "vendor_criticality": criticalities[index % len(criticalities)],
                "category": categories[index % len(categories)],
            }
        )
    return pd.DataFrame(rows)


def build_edge_bank_statement() -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    balance = 100000.00
    start_date = date(2025, 12, 31)
    rows.append(
        {
            "transaction_date": start_date,
            "description": "Opening Balance - Year Boundary",
            "debit": 0.00,
            "credit": balance,
            "closing_balance": balance,
        }
    )
    for index in range(1, 60):
        transaction_date = start_date + timedelta(days=index)
        if index in {1, 2}:
            credit = 0.01 if index == 1 else 999999.99
            debit = 0.00
            balance += credit
            description = f"Edge Credit {index:03d}"
        elif index % 3 == 0:
            debit = 0.01 + index / 100
            credit = 0.00
            balance -= debit
            description = f"Small Precision Debit {index:03d}"
        else:
            debit = 1250.75 + index * 17.25
            credit = 0.00
            balance -= debit
            description = f"Edge Operating Debit {index:03d}"
        rows.append(
            {
                "transaction_date": transaction_date,
                "description": description,
                "debit": round(debit, 2),
                "credit": round(credit, 2),
                "closing_balance": round(balance, 2),
            }
        )
    return pd.DataFrame(rows)


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    workbooks = {
        "Sales_Register_Sample_60.xlsx": build_sales_register(),
        "Purchase_Register_Sample_60.xlsx": build_purchase_register(),
        "Bank_Statement_Sample_60.xlsx": build_bank_statement(),
        "Sales_Register_Edge_Cases_60.xlsx": build_edge_sales_register(),
        "Purchase_Register_Edge_Cases_60.xlsx": build_edge_purchase_register(),
        "Bank_Statement_Edge_Cases_60.xlsx": build_edge_bank_statement(),
    }
    for filename, frame in workbooks.items():
        frame.to_excel(OUTPUT_DIR / filename, index=False)
        print(f"{filename}: {len(frame.index)} rows")


if __name__ == "__main__":
    main()
