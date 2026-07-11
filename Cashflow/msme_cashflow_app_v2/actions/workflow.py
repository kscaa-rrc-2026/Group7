from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import date
from decimal import Decimal

import pandas as pd


TWOPLACES = Decimal("0.01")
PROTECTED_CATEGORIES = {"salary", "salaries", "tax", "taxes", "gst", "statutory", "critical_vendor"}
FUNDING_ACTION_TYPES = {
    "add_promoter_funding",
    "add_overdraft",
    "add_working_capital_loan",
    "add_invoice_discounting",
    "add_customer_advance",
}
OUTFLOW_KEYWORDS = {"expense", "capex", "rent", "utilities", "insurance", "salary", "tax"}
INFLOW_KEYWORDS = {"future_order", "future_orders", "future_sales", "advance", "funding", "inflow"}


@dataclass(slots=True)
class CashGapActionRecord:
    action_type: str
    reference_type: str
    reference_number: str
    original_date: date | None
    revised_date: date | None
    original_amount: Decimal
    revised_amount: Decimal
    discount_or_penalty: Decimal
    cash_impact: Decimal
    reason: str
    approval_status: str = "pending"
    scenario: str = "expected"


def _to_decimal(value: object) -> Decimal:
    if value is None or value == "":
        return Decimal("0.00")
    return Decimal(str(value)).quantize(TWOPLACES)


def _to_date(value: object) -> date | None:
    if value is None or value == "" or pd.isna(value):
        return None
    return pd.Timestamp(value).date()


def make_action_record(
    action_type: str,
    reference_type: str,
    reference_number: str,
    original_date: object,
    revised_date: object,
    original_amount: object,
    revised_amount: object,
    discount_or_penalty: object,
    reason: str,
    scenario: str = "expected",
    approval_status: str = "pending",
) -> CashGapActionRecord:
    original_amount_decimal = _to_decimal(original_amount)
    revised_amount_decimal = _to_decimal(revised_amount)
    discount_or_penalty_decimal = _to_decimal(discount_or_penalty)
    cash_impact = (revised_amount_decimal - original_amount_decimal).quantize(TWOPLACES)
    if action_type in {
        "delay_vendor_payment",
        "extend_vendor_credit",
        "part_pay_vendor",
        "split_purchase_instalments",
        "postpone_capex",
        "delay_non_critical_expense",
    }:
        cash_impact = (original_amount_decimal - revised_amount_decimal).quantize(TWOPLACES)
    if action_type in FUNDING_ACTION_TYPES:
        cash_impact = revised_amount_decimal.quantize(TWOPLACES)

    return CashGapActionRecord(
        action_type=action_type,
        reference_type=reference_type,
        reference_number=reference_number,
        original_date=_to_date(original_date),
        revised_date=_to_date(revised_date),
        original_amount=original_amount_decimal,
        revised_amount=revised_amount_decimal,
        discount_or_penalty=discount_or_penalty_decimal,
        cash_impact=cash_impact,
        reason=reason,
        approval_status=approval_status,
        scenario=scenario,
    )


def actions_to_frame(actions: list[CashGapActionRecord]) -> pd.DataFrame:
    if not actions:
        return pd.DataFrame(
            columns=[
                "action_type",
                "reference_type",
                "reference_number",
                "original_date",
                "revised_date",
                "original_amount",
                "revised_amount",
                "discount_or_penalty",
                "cash_impact",
                "reason",
                "approval_status",
                "scenario",
            ]
        )
    return pd.DataFrame([asdict(action) for action in actions])


def frame_to_actions(frame: pd.DataFrame) -> list[CashGapActionRecord]:
    if frame.empty:
        return []
    actions: list[CashGapActionRecord] = []
    for row in frame.to_dict("records"):
        actions.append(
            make_action_record(
                action_type=str(row["action_type"]),
                reference_type=str(row["reference_type"]),
                reference_number=str(row["reference_number"]),
                original_date=row.get("original_date"),
                revised_date=row.get("revised_date"),
                original_amount=row.get("original_amount", 0),
                revised_amount=row.get("revised_amount", 0),
                discount_or_penalty=row.get("discount_or_penalty", 0),
                reason=str(row.get("reason", "")),
                scenario=str(row.get("scenario", "expected")),
                approval_status=str(row.get("approval_status", "pending")),
            )
        )
    return actions


def _prepare_schedule(schedule: pd.DataFrame, default_category: str) -> pd.DataFrame:
    if schedule.empty:
        return pd.DataFrame(columns=["date", "amount", "reference", "category"])

    prepared = schedule.copy()
    if "reference" not in prepared.columns:
        if "name" in prepared.columns:
            prepared["reference"] = prepared["name"].astype(str)
        else:
            prepared["reference"] = [f"{default_category}_{index}" for index in range(len(prepared.index))]
    if "category" not in prepared.columns:
        prepared["category"] = default_category
    prepared["date"] = pd.to_datetime(prepared["date"]).dt.date
    prepared["amount"] = prepared["amount"].apply(_to_decimal)
    prepared["reference"] = prepared["reference"].astype(str)
    prepared["category"] = prepared["category"].astype(str)
    return prepared[["date", "amount", "reference", "category"]].copy()


def _infer_cash_flow_type(category: object, explicit_value: object = None) -> str:
    explicit_text = str(explicit_value or "").strip().lower()
    if explicit_text in {"inflow", "outflow"}:
        return explicit_text

    category_text = str(category or "").strip().lower()
    if category_text in PROTECTED_CATEGORIES:
        return "outflow"
    if any(keyword in category_text for keyword in OUTFLOW_KEYWORDS):
        return "outflow"
    if any(keyword in category_text for keyword in INFLOW_KEYWORDS):
        return "inflow"
    return "outflow"


def _prepare_assumption_schedule(schedule: pd.DataFrame) -> pd.DataFrame:
    if schedule.empty:
        return pd.DataFrame(columns=["date", "amount", "reference", "category", "cash_flow_type"])

    prepared = schedule.copy()
    prepared["date"] = pd.to_datetime(prepared["date"]).dt.date
    prepared["amount"] = prepared["amount"].apply(_to_decimal)
    if "reference" not in prepared.columns:
        if "name" in prepared.columns:
            prepared["reference"] = prepared["name"].astype(str)
        else:
            prepared["reference"] = [f"assumption_{index}" for index in range(len(prepared.index))]
    if "category" not in prepared.columns:
        prepared["category"] = "assumption"
    prepared["reference"] = prepared["reference"].astype(str)
    prepared["category"] = prepared["category"].astype(str)
    prepared["cash_flow_type"] = prepared.apply(
        lambda row: _infer_cash_flow_type(row.get("category"), row.get("cash_flow_type")),
        axis=1,
    )
    return prepared[["date", "amount", "reference", "category", "cash_flow_type"]].copy()


def _locate_reference(frame: pd.DataFrame, reference_number: str) -> int | None:
    matches = frame.index[frame["reference"].astype(str) == str(reference_number)].tolist()
    return None if not matches else int(matches[0])


def _add_row(frame: pd.DataFrame, row: dict[str, object]) -> pd.DataFrame:
    return pd.concat([frame, pd.DataFrame([row])], ignore_index=True)


def _move_full_amount(frame: pd.DataFrame, reference_number: str, revised_date: date, revised_amount: Decimal) -> pd.DataFrame:
    index = _locate_reference(frame, reference_number)
    if index is None:
        return _add_row(
            frame,
            {"date": revised_date, "amount": revised_amount, "reference": reference_number, "category": "manual"},
        )
    frame = frame.copy()
    frame.at[index, "date"] = revised_date
    frame.at[index, "amount"] = revised_amount
    return frame


def _split_amount(frame: pd.DataFrame, reference_number: str, current_amount: Decimal, current_date: date, revised_date: date, revised_amount: Decimal) -> pd.DataFrame:
    frame = frame.copy()
    index = _locate_reference(frame, reference_number)
    if index is None:
        return _add_row(
            frame,
            {"date": revised_date, "amount": revised_amount, "reference": reference_number, "category": "manual"},
        )

    if revised_amount >= current_amount:
        frame.at[index, "date"] = revised_date
        frame.at[index, "amount"] = revised_amount
        return frame

    remainder = (current_amount - revised_amount).quantize(TWOPLACES)
    frame.at[index, "date"] = current_date
    frame.at[index, "amount"] = remainder
    frame = _add_row(
        frame,
        {
            "date": revised_date,
            "amount": revised_amount,
            "reference": f"{reference_number}__split",
            "category": frame.at[index, "category"],
        },
    )
    return frame


def _part_pay(frame: pd.DataFrame, reference_number: str, revised_date: date, current_amount: Decimal, amount_due_now: Decimal) -> pd.DataFrame:
    frame = frame.copy()
    index = _locate_reference(frame, reference_number)
    if index is None:
        return frame

    amount_due_now = min(current_amount, amount_due_now)
    deferred_amount = (current_amount - amount_due_now).quantize(TWOPLACES)
    frame.at[index, "amount"] = amount_due_now
    if deferred_amount > 0:
        frame = _add_row(
            frame,
            {
                "date": revised_date,
                "amount": deferred_amount,
                "reference": f"{reference_number}__deferred",
                "category": frame.at[index, "category"],
            },
        )
    return frame


def _move_assumption_row(frame: pd.DataFrame, reference_number: str, revised_date: date, revised_amount: Decimal) -> pd.DataFrame:
    frame = frame.copy()
    index = _locate_reference(frame, reference_number)
    if index is None:
        return _add_row(
            frame,
            {
                "date": revised_date,
                "amount": revised_amount,
                "reference": reference_number,
                "category": "assumption",
                "cash_flow_type": "outflow",
            },
        )

    frame.at[index, "date"] = revised_date
    frame.at[index, "amount"] = revised_amount
    return frame


def _split_assumption_row(
    frame: pd.DataFrame,
    reference_number: str,
    revised_date: date,
    revised_amount: Decimal,
) -> pd.DataFrame:
    frame = frame.copy()
    index = _locate_reference(frame, reference_number)
    if index is None:
        return _add_row(
            frame,
            {
                "date": revised_date,
                "amount": revised_amount,
                "reference": reference_number,
                "category": "assumption",
                "cash_flow_type": "inflow",
            },
        )

    current_amount = _to_decimal(frame.at[index, "amount"])
    current_date = frame.at[index, "date"]
    if revised_amount >= current_amount:
        frame.at[index, "date"] = revised_date
        frame.at[index, "amount"] = revised_amount
        return frame

    remainder = (current_amount - revised_amount).quantize(TWOPLACES)
    row_snapshot = frame.loc[index].to_dict()
    frame.at[index, "date"] = current_date
    frame.at[index, "amount"] = remainder
    row_snapshot["date"] = revised_date
    row_snapshot["amount"] = revised_amount
    row_snapshot["reference"] = f"{reference_number}__split"
    return _add_row(frame, row_snapshot)


def apply_cash_gap_actions(
    receipts_schedule: pd.DataFrame,
    payments_schedule: pd.DataFrame,
    assumption_schedule: pd.DataFrame,
    actions: list[CashGapActionRecord],
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    adjusted_receipts = _prepare_schedule(receipts_schedule, "receipts")
    adjusted_payments = _prepare_schedule(payments_schedule, "vendor_payment")
    adjusted_assumptions = _prepare_assumption_schedule(assumption_schedule)

    approved_actions = [action for action in actions if str(action.approval_status).lower() == "approved"]
    for action in approved_actions:
        if action.action_type in {"collect_invoice_earlier", "add_early_payment_discount"}:
            adjusted_receipts = _move_full_amount(
                adjusted_receipts,
                action.reference_number,
                action.revised_date or action.original_date or date.today(),
                action.revised_amount,
            )
        elif action.action_type == "collect_partial_invoice_earlier":
            adjusted_receipts = _split_amount(
                adjusted_receipts,
                action.reference_number,
                action.original_amount,
                action.original_date or date.today(),
                action.revised_date or action.original_date or date.today(),
                action.revised_amount,
            )
        elif action.action_type in {"request_customer_advance", "add_customer_advance", "add_promoter_funding", "add_overdraft", "add_working_capital_loan", "add_invoice_discounting"}:
            adjusted_receipts = _add_row(
                adjusted_receipts,
                {
                    "date": action.revised_date or action.original_date or date.today(),
                    "amount": action.revised_amount,
                    "reference": action.reference_number,
                    "category": "funding" if action.action_type != "request_customer_advance" else "customer_advance",
                },
            )
        elif action.action_type in {"advance_future_order_billing", "change_billing_milestones"}:
            adjusted_assumptions = _split_assumption_row(
                adjusted_assumptions,
                action.reference_number,
                action.revised_date or action.original_date or date.today(),
                action.revised_amount,
            )
        elif action.action_type in {"delay_vendor_payment", "extend_vendor_credit"}:
            adjusted_payments = _move_full_amount(
                adjusted_payments,
                action.reference_number,
                action.revised_date or action.original_date or date.today(),
                action.revised_amount,
            )
        elif action.action_type in {"part_pay_vendor", "split_purchase_instalments"}:
            adjusted_payments = _part_pay(
                adjusted_payments,
                action.reference_number,
                action.revised_date or action.original_date or date.today(),
                action.original_amount,
                action.revised_amount,
            )
        elif action.action_type in {"postpone_capex", "delay_non_critical_expense"}:
            adjusted_assumptions = _move_assumption_row(
                adjusted_assumptions,
                action.reference_number,
                action.revised_date or action.original_date or date.today(),
                action.revised_amount,
            )

    adjusted_assumptions = _prepare_assumption_schedule(adjusted_assumptions)

    return (
        adjusted_receipts.sort_values(["date", "reference"]).reset_index(drop=True),
        adjusted_payments.sort_values(["date", "reference"]).reset_index(drop=True),
        adjusted_assumptions.sort_values(["date", "reference"]).reset_index(drop=True),
    )


def summarize_cash_impact(actions: list[CashGapActionRecord]) -> Decimal:
    approved_actions = [action for action in actions if str(action.approval_status).lower() == "approved"]
    return sum((action.cash_impact for action in approved_actions), start=Decimal("0.00")).quantize(TWOPLACES)
