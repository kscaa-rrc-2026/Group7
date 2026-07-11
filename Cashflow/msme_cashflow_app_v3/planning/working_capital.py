from __future__ import annotations

from datetime import date

import pandas as pd


def calculate_working_capital_metrics(
    sales_register: pd.DataFrame,
    purchase_register: pd.DataFrame,
    manufacturing_plan: pd.DataFrame,
    as_of_date: date,
) -> dict[str, float]:
    sales = sales_register.copy()
    purchases = purchase_register.copy()
    ar = float(pd.to_numeric(sales.get("outstanding_amount", 0), errors="coerce").fillna(0).sum())
    ap = float(pd.to_numeric(purchases.get("outstanding_amount", 0), errors="coerce").fillna(0).sum())
    revenue = float(pd.to_numeric(sales.get("invoice_amount", 0), errors="coerce").fillna(0).sum())
    cogs = float(pd.to_numeric(purchases.get("bill_amount", 0), errors="coerce").fillna(0).sum())
    if manufacturing_plan.empty:
        inventory = 0.0
    else:
        latest = manufacturing_plan.sort_values("month").iloc[-1]
        inventory = float(latest["closing_inventory_units"]) * float(latest["unit_cost"])
    monthly_revenue = max(revenue / max(len(sales.index) / 30.0, 1.0), 1.0)
    monthly_cogs = max(cogs / max(len(purchases.index) / 30.0, 1.0), 1.0)
    dso = ar / monthly_revenue * 30.0
    dpo = ap / monthly_cogs * 30.0
    dio = inventory / monthly_cogs * 30.0
    return {
        "as_of_date": as_of_date,
        "accounts_receivable": round(ar, 2),
        "inventory_value": round(inventory, 2),
        "accounts_payable": round(ap, 2),
        "net_working_capital": round(ar + inventory - ap, 2),
        "dso_days": round(dso, 2),
        "dio_days": round(dio, 2),
        "dpo_days": round(dpo, 2),
        "cash_conversion_cycle_days": round(dso + dio - dpo, 2),
    }


def build_working_capital_projection(
    months: pd.DatetimeIndex,
    revenue: pd.Series,
    cogs: pd.Series,
    dso_days: float,
    dio_days: float,
    dpo_days: float,
    inventory_unit_cost: float,
) -> pd.DataFrame:
    days = 30.0
    revenue = pd.Series(revenue, index=months).astype(float)
    cogs = pd.Series(cogs, index=months).astype(float)
    ar = revenue * float(dso_days) / days
    inventory = cogs * float(dio_days) / days
    ap = cogs * float(dpo_days) / days
    output = pd.DataFrame({"month": months, "revenue": revenue, "cogs": cogs, "accounts_receivable": ar, "inventory": inventory, "accounts_payable": ap})
    output["net_working_capital"] = output["accounts_receivable"] + output["inventory"] - output["accounts_payable"]
    output["cash_release_vs_prior_month"] = -output["net_working_capital"].diff().fillna(0.0)
    output["cash_conversion_cycle_days"] = float(dso_days) + float(dio_days) - float(dpo_days)
    return output.round(2)
