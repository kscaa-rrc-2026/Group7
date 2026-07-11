from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

import pandas as pd


TWOPLACES = Decimal("0.01")


@dataclass(slots=True)
class ActionSimulationResult:
    base_schedule: pd.DataFrame
    adjusted_schedule: pd.DataFrame
    cash_impact: Decimal


def _to_decimal(value: object) -> Decimal:
    return Decimal(str(value or 0)).quantize(TWOPLACES)


def _ensure_reference(schedule: pd.DataFrame, reference: str) -> None:
    if reference not in schedule["reference"].astype(str).tolist():
        raise ValueError(f"Reference not found in schedule: {reference}")


def simulate_receipt_date_change(
    receipts_schedule: pd.DataFrame,
    reference: str,
    revised_date: date,
    revised_amount: Decimal | int | float | str | None = None,
    discount: Decimal | int | float | str = 0,
) -> ActionSimulationResult:
    if receipts_schedule.empty:
        raise ValueError("Receipts schedule is empty.")

    base_schedule = receipts_schedule.copy()
    adjusted_schedule = receipts_schedule.copy()
    _ensure_reference(adjusted_schedule, reference)

    row_mask = adjusted_schedule["reference"].astype(str) == str(reference)
    original_amount = _to_decimal(adjusted_schedule.loc[row_mask, "amount"].iloc[0])
    discount_amount = _to_decimal(discount)
    new_amount = original_amount if revised_amount is None else _to_decimal(revised_amount)
    adjusted_amount = (new_amount - discount_amount).quantize(TWOPLACES)

    adjusted_schedule.loc[row_mask, "date"] = revised_date
    adjusted_schedule.loc[row_mask, "amount"] = adjusted_amount

    cash_impact = (adjusted_amount - original_amount).quantize(TWOPLACES)
    return ActionSimulationResult(
        base_schedule=base_schedule,
        adjusted_schedule=adjusted_schedule,
        cash_impact=cash_impact,
    )


def simulate_vendor_payment_deferral(
    payments_schedule: pd.DataFrame,
    reference: str,
    revised_date: date,
    revised_amount: Decimal | int | float | str | None = None,
    penalty: Decimal | int | float | str = 0,
) -> ActionSimulationResult:
    if payments_schedule.empty:
        raise ValueError("Payments schedule is empty.")

    base_schedule = payments_schedule.copy()
    adjusted_schedule = payments_schedule.copy()
    _ensure_reference(adjusted_schedule, reference)

    row_mask = adjusted_schedule["reference"].astype(str) == str(reference)
    original_amount = _to_decimal(adjusted_schedule.loc[row_mask, "amount"].iloc[0])
    penalty_amount = _to_decimal(penalty)
    new_amount = original_amount if revised_amount is None else _to_decimal(revised_amount)
    adjusted_amount = (new_amount + penalty_amount).quantize(TWOPLACES)

    adjusted_schedule.loc[row_mask, "date"] = revised_date
    adjusted_schedule.loc[row_mask, "amount"] = adjusted_amount

    cash_impact = (original_amount - adjusted_amount).quantize(TWOPLACES)
    return ActionSimulationResult(
        base_schedule=base_schedule,
        adjusted_schedule=adjusted_schedule,
        cash_impact=cash_impact,
    )
