from __future__ import annotations

from datetime import date

import pandas as pd
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from database import Base
from models import AuditLog, CashGapAction
from msme_cashflow_app_v2.db.repository import list_cash_gap_actions, persist_cash_gap_actions


def _session_factory():
    engine = create_engine("sqlite+pysqlite:///:memory:", future=True)
    Base.metadata.create_all(bind=engine)
    return sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


def test_persist_and_reload_approved_cash_gap_action() -> None:
    session = _session_factory()()
    actions = pd.DataFrame(
        [
            {
                "action_type": "delay_vendor_payment",
                "reference_type": "bill",
                "reference_number": "BILL-1",
                "original_date": date(2026, 7, 18),
                "revised_date": date(2026, 7, 25),
                "original_amount": 600,
                "revised_amount": 600,
                "discount_or_penalty": 0,
                "cash_impact": 600,
                "reason": "approved by owner",
                "approval_status": "approved",
                "scenario": "expected",
            }
        ]
    )

    result = persist_cash_gap_actions(session, "V2 Test Co", actions)
    reloaded = list_cash_gap_actions(session, "V2 Test Co")

    assert result.stored_rows == 1
    assert len(reloaded.index) == 1
    assert reloaded.iloc[0]["approval_status"] == "approved"
    assert session.query(CashGapAction).count() == 1
    assert session.query(AuditLog).count() == 1
    session.close()
