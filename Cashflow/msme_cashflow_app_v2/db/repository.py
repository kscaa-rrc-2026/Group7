from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

import pandas as pd
from sqlalchemy.orm import Session

from models import AuditLog, CashGapAction, Company


@dataclass(slots=True)
class ActionPersistenceResult:
    stored_rows: int


def _to_decimal(value: object) -> Decimal:
    return Decimal(str(value or 0)).quantize(Decimal("0.01"))


def _to_date(value: object) -> date | None:
    if value is None or value == "" or pd.isna(value):
        return None
    return pd.Timestamp(value).date()


def get_or_create_company(session: Session, company_name: str) -> Company:
    company = session.query(Company).filter(Company.name == company_name).one_or_none()
    if company is not None:
        return company

    company = Company(name=company_name)
    session.add(company)
    session.flush()
    return company


def persist_cash_gap_actions(
    session: Session,
    company_name: str,
    actions: pd.DataFrame,
    actor: str = "v2_app",
) -> ActionPersistenceResult:
    if actions.empty:
        return ActionPersistenceResult(stored_rows=0)

    company = get_or_create_company(session, company_name)
    stored_rows = 0
    for row in actions.to_dict("records"):
        action = CashGapAction(
            company_id=company.id,
            action_type=str(row["action_type"]),
            reference_type=row.get("reference_type"),
            reference_number=row.get("reference_number"),
            original_date=_to_date(row.get("original_date")),
            revised_date=_to_date(row.get("revised_date")),
            original_amount=_to_decimal(row.get("original_amount")),
            revised_amount=_to_decimal(row.get("revised_amount")),
            discount_or_penalty=_to_decimal(row.get("discount_or_penalty")),
            cash_impact=_to_decimal(row.get("cash_impact")),
            reason=row.get("reason"),
            approval_status=str(row.get("approval_status", "pending")),
            scenario=str(row.get("scenario", "expected")),
        )
        session.add(action)
        session.flush()
        session.add(
            AuditLog(
                company_id=company.id,
                entity_type="cash_gap_action",
                entity_id=action.id,
                action="create",
                actor=actor,
                details=f"{action.action_type}::{action.reference_number}::{action.approval_status}",
            )
        )
        stored_rows += 1
    session.commit()
    return ActionPersistenceResult(stored_rows=stored_rows)


def list_cash_gap_actions(session: Session, company_name: str) -> pd.DataFrame:
    company = session.query(Company).filter(Company.name == company_name).one_or_none()
    if company is None:
        return pd.DataFrame()

    rows = (
        session.query(CashGapAction)
        .filter(CashGapAction.company_id == company.id)
        .order_by(CashGapAction.created_at.desc())
        .all()
    )
    return pd.DataFrame(
        [
            {
                "action_type": row.action_type,
                "reference_type": row.reference_type,
                "reference_number": row.reference_number,
                "original_date": row.original_date,
                "revised_date": row.revised_date,
                "original_amount": row.original_amount,
                "revised_amount": row.revised_amount,
                "discount_or_penalty": row.discount_or_penalty,
                "cash_impact": row.cash_impact,
                "reason": row.reason,
                "approval_status": row.approval_status,
                "scenario": row.scenario,
                "created_at": row.created_at,
            }
            for row in rows
        ]
    )
