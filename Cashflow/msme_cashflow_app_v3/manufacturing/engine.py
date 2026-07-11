from __future__ import annotations

from dataclasses import dataclass

import pandas as pd


@dataclass(frozen=True, slots=True)
class ManufacturingDrivers:
    opening_inventory_units: float = 250.0
    safety_stock_units: float = 100.0
    monthly_capacity_units: float = 1200.0
    yield_pct: float = 96.0
    material_cost_per_unit: float = 42.0
    labour_cost_per_good_unit: float = 18.0
    overhead_cost_per_good_unit: float = 12.0


def build_manufacturing_plan(demand_schedule: pd.DataFrame, drivers: ManufacturingDrivers) -> pd.DataFrame:
    if demand_schedule.empty:
        return pd.DataFrame(
            columns=[
                "month",
                "demand_units",
                "planned_production_units",
                "good_output_units",
                "scrap_units",
                "capacity_units",
                "capacity_utilization_pct",
                "closing_inventory_units",
                "capacity_shortfall_units",
                "material_cost",
                "conversion_cost",
                "total_production_cost",
                "unit_cost",
            ]
        )

    prepared = demand_schedule.copy()
    prepared["month"] = pd.to_datetime(prepared["month"]).dt.to_period("M").dt.to_timestamp()
    prepared["demand_units"] = pd.to_numeric(prepared["demand_units"], errors="coerce").fillna(0.0).clip(lower=0.0)
    prepared = prepared.groupby("month", as_index=False)["demand_units"].sum().sort_values("month")

    inventory = float(drivers.opening_inventory_units)
    yield_factor = max(min(float(drivers.yield_pct) / 100.0, 1.0), 0.01)
    rows: list[dict[str, float | object]] = []
    for row in prepared.to_dict("records"):
        demand = float(row["demand_units"])
        required = max(demand + float(drivers.safety_stock_units) - inventory, 0.0)
        production = min(required / yield_factor, float(drivers.monthly_capacity_units))
        good_output = production * yield_factor
        scrap = production - good_output
        closing_inventory = inventory + good_output - demand
        shortfall = max(required / yield_factor - production, 0.0)
        material_cost = production * float(drivers.material_cost_per_unit)
        conversion_cost = good_output * (float(drivers.labour_cost_per_good_unit) + float(drivers.overhead_cost_per_good_unit))
        total_cost = material_cost + conversion_cost
        rows.append(
            {
                "month": row["month"],
                "demand_units": round(demand, 2),
                "planned_production_units": round(production, 2),
                "good_output_units": round(good_output, 2),
                "scrap_units": round(scrap, 2),
                "capacity_units": round(float(drivers.monthly_capacity_units), 2),
                "capacity_utilization_pct": round(production / max(float(drivers.monthly_capacity_units), 1.0) * 100, 2),
                "closing_inventory_units": round(closing_inventory, 2),
                "capacity_shortfall_units": round(shortfall, 2),
                "material_cost": round(material_cost, 2),
                "conversion_cost": round(conversion_cost, 2),
                "total_production_cost": round(total_cost, 2),
                "unit_cost": round(total_cost / max(good_output, 1.0), 2),
            }
        )
        inventory = closing_inventory
    return pd.DataFrame(rows)
