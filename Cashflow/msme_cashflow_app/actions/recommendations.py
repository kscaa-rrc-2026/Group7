from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

import pandas as pd


TWOPLACES = Decimal("0.01")
PROTECTED_PAYMENT_CATEGORIES = {"salary", "salaries", "tax", "taxes", "gst", "statutory", "critical_vendor"}


@dataclass(slots=True)
class RankedActionRecommendation:
    action_type: str
    reference_number: str
    original_date: date
    revised_date: date
    original_amount: Decimal
    revised_amount: Decimal
    discount_or_penalty: Decimal
    cash_impact: Decimal
    score: Decimal
    reason: str


def _to_decimal(value: object) -> Decimal:
    return Decimal(str(value or 0)).quantize(TWOPLACES)


def recommend_receipt_actions(
    invoices: pd.DataFrame,
    customer_patterns: pd.DataFrame | None = None,
    max_recommendations: int = 5,
) -> list[RankedActionRecommendation]:
    if invoices.empty:
        return []

    pattern_lookup: dict[str, dict[str, object]] = {}
    if customer_patterns is not None and not customer_patterns.empty:
        pattern_lookup = customer_patterns.set_index("customer_name").to_dict("index")

    recommendations: list[RankedActionRecommendation] = []
    for row in invoices.to_dict("records"):
        outstanding_amount = _to_decimal(row.get("outstanding_amount", 0))
        if outstanding_amount <= 0:
            continue

        customer_name = str(row["customer_name"])
        pattern = pattern_lookup.get(customer_name, {})
        probability_within_15_days = Decimal(str(pattern.get("probability_within_15_days", 50))) / Decimal("100")
        percent_paid_on_time = Decimal(str(pattern.get("percent_paid_on_time", 50))) / Decimal("100")
        relationship_risk_penalty = Decimal("0.10") if percent_paid_on_time < Decimal("0.4") else Decimal("0.00")
        due_date = pd.Timestamp(row["due_date"]).date()
        invoice_date = pd.Timestamp(row["invoice_date"]).date()
        advance_days = min(15, max(1, (due_date - invoice_date).days // 2))
        revised_date = due_date - timedelta(days=advance_days)
        discount = (outstanding_amount * Decimal("0.02")).quantize(TWOPLACES)
        revised_amount = (outstanding_amount - discount).quantize(TWOPLACES)
        score = (
            outstanding_amount * Decimal("0.5")
            + (probability_within_15_days * Decimal("1000"))
            + (Decimal(advance_days) * Decimal("10"))
            - (relationship_risk_penalty * Decimal("1000"))
        ).quantize(TWOPLACES)

        recommendations.append(
            RankedActionRecommendation(
                action_type="collect_earlier_with_discount",
                reference_number=str(row["invoice_number"]),
                original_date=due_date,
                revised_date=revised_date,
                original_amount=outstanding_amount,
                revised_amount=revised_amount,
                discount_or_penalty=discount,
                cash_impact=(revised_amount - outstanding_amount).quantize(TWOPLACES),
                score=score,
                reason=f"High-value invoice with estimated 15-day collection probability of {probability_within_15_days * 100:.0f}%.",
            )
        )

    recommendations.sort(key=lambda item: item.score, reverse=True)
    return recommendations[:max_recommendations]


def recommend_payment_deferrals(
    bills: pd.DataFrame,
    vendor_patterns: pd.DataFrame | None = None,
    max_recommendations: int = 5,
) -> list[RankedActionRecommendation]:
    if bills.empty:
        return []

    pattern_lookup: dict[str, dict[str, object]] = {}
    if vendor_patterns is not None and not vendor_patterns.empty:
        pattern_lookup = vendor_patterns.set_index("vendor_name").to_dict("index")

    recommendations: list[RankedActionRecommendation] = []
    for row in bills.to_dict("records"):
        outstanding_amount = _to_decimal(row.get("outstanding_amount", 0))
        if outstanding_amount <= 0:
            continue

        category = str(row.get("category", "")).strip().lower()
        vendor_name = str(row["vendor_name"])
        pattern = pattern_lookup.get(vendor_name, {})
        vendor_criticality = str(pattern.get("vendor_criticality", row.get("vendor_criticality", "review_required"))).lower()
        if category in PROTECTED_PAYMENT_CATEGORIES or vendor_criticality == "critical":
            continue

        due_date = pd.Timestamp(row["due_date"]).date()
        deferral_days = 7 if vendor_criticality in {"review_required", "medium"} else 14
        revised_date = due_date + timedelta(days=deferral_days)
        penalty = (outstanding_amount * Decimal("0.01")).quantize(TWOPLACES)
        revised_amount = (outstanding_amount + penalty).quantize(TWOPLACES)
        penalty_risk = Decimal("0.25") if vendor_criticality == "high" else Decimal("0.10")
        score = (
            outstanding_amount * Decimal("0.45")
            + (Decimal(deferral_days) * Decimal("12"))
            - (penalty_risk * Decimal("1000"))
            - penalty
        ).quantize(TWOPLACES)

        recommendations.append(
            RankedActionRecommendation(
                action_type="delay_vendor_payment",
                reference_number=str(row["bill_number"]),
                original_date=due_date,
                revised_date=revised_date,
                original_amount=outstanding_amount,
                revised_amount=revised_amount,
                discount_or_penalty=penalty,
                cash_impact=(outstanding_amount - revised_amount).quantize(TWOPLACES),
                score=score,
                reason=f"Non-protected vendor payment with estimated {deferral_days}-day deferral capacity.",
            )
        )

    recommendations.sort(key=lambda item: item.score, reverse=True)
    return recommendations[:max_recommendations]
