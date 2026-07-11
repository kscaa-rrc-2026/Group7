from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal

import pandas as pd


@dataclass(frozen=True, slots=True)
class ScenarioDefinition:
    name: str
    receipt_delay_days: int
    order_probability_multiplier: Decimal
    non_critical_outflow_deferral_days: int


SCENARIO_DEFINITIONS: dict[str, ScenarioDefinition] = {
    "conservative": ScenarioDefinition(
        name="Conservative",
        receipt_delay_days=10,
        order_probability_multiplier=Decimal("0.75"),
        non_critical_outflow_deferral_days=0,
    ),
    "expected": ScenarioDefinition(
        name="Expected",
        receipt_delay_days=0,
        order_probability_multiplier=Decimal("1.00"),
        non_critical_outflow_deferral_days=0,
    ),
    "optimistic": ScenarioDefinition(
        name="Optimistic",
        receipt_delay_days=-5,
        order_probability_multiplier=Decimal("1.10"),
        non_critical_outflow_deferral_days=7,
    ),
}


def get_scenario_definition(scenario_name: str) -> ScenarioDefinition:
    normalized_name = scenario_name.strip().lower()
    if normalized_name not in SCENARIO_DEFINITIONS:
        raise ValueError(f"Unsupported scenario: {scenario_name}")
    return SCENARIO_DEFINITIONS[normalized_name]


def apply_scenario_to_receipts(receipts_schedule: pd.DataFrame, scenario_name: str) -> pd.DataFrame:
    if receipts_schedule.empty:
        return receipts_schedule.copy()

    scenario = get_scenario_definition(scenario_name)
    adjusted = receipts_schedule.copy()
    adjusted["date"] = adjusted["date"].apply(lambda value: value + timedelta(days=scenario.receipt_delay_days))
    return adjusted


def apply_scenario_to_outflows(
    outflows_schedule: pd.DataFrame,
    scenario_name: str,
    critical_categories: set[str] | None = None,
) -> pd.DataFrame:
    if outflows_schedule.empty:
        return outflows_schedule.copy()

    scenario = get_scenario_definition(scenario_name)
    adjusted = outflows_schedule.copy()
    critical = {value.lower() for value in (critical_categories or {"salary", "salaries", "tax", "taxes", "gst", "statutory", "critical_vendor"})}

    if scenario.non_critical_outflow_deferral_days == 0 or "category" not in adjusted.columns:
        return adjusted

    def shift_date(row: pd.Series):
        category = str(row.get("category", "")).strip().lower()
        if category in critical:
            return row["date"]
        return row["date"] + timedelta(days=scenario.non_critical_outflow_deferral_days)

    adjusted["date"] = adjusted.apply(shift_date, axis=1)
    return adjusted


def apply_scenario_to_assumptions(assumptions: pd.DataFrame, scenario_name: str) -> pd.DataFrame:
    if assumptions.empty:
        return assumptions.copy()

    scenario = get_scenario_definition(scenario_name)
    adjusted = assumptions.copy()
    adjusted["probability"] = adjusted["probability"].apply(lambda value: Decimal(str(value)).quantize(Decimal("0.01")))
    future_order_mask = adjusted["category"].astype(str).str.lower().isin({"future_order", "future_orders", "future_sales"})
    adjusted.loc[future_order_mask, "probability"] = adjusted.loc[future_order_mask, "probability"].apply(
        lambda value: min(Decimal("100.00"), (Decimal(str(value)) * scenario.order_probability_multiplier).quantize(Decimal("0.01")))
    )
    return adjusted
