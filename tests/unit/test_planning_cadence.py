from __future__ import annotations

from datetime import date
from decimal import Decimal

import pandas as pd

from msme_cashflow_app_v3.planning import cadence, runs_store, statutory


def test_week_window_is_monday_to_sunday() -> None:
    start, end = cadence.week_window(date(2026, 7, 15))  # a Wednesday
    assert start == date(2026, 7, 13) and end == date(2026, 7, 19)
    assert start.weekday() == 0 and end.weekday() == 6


def test_items_due_in_window_flags_overdue_and_filters_paid() -> None:
    sales = pd.DataFrame(
        {
            "invoice_number": ["A", "B", "C", "D"],
            "customer_name": ["P", "Q", "R", "S"],
            "due_date": [date(2026, 7, 10), date(2026, 7, 15), date(2026, 8, 30), date(2026, 7, 14)],
            "outstanding_amount": [1000.0, 2000.0, 3000.0, 0.0],
        }
    )
    due = cadence.items_due_in_window(sales, "invoice_number", "customer_name", date(2026, 7, 13), date(2026, 7, 19))
    assert set(due["reference"]) == {"A", "B"}  # C is future, D is settled
    assert bool(due.loc[due["reference"] == "A", "overdue"].iloc[0]) is True
    assert bool(due.loc[due["reference"] == "B", "overdue"].iloc[0]) is False


def test_confirmation_shift_moves_only_unconfirmed() -> None:
    due = pd.DataFrame(
        {
            "reference": ["A", "B"],
            "party": ["P", "Q"],
            "due_date": [date(2026, 7, 14), date(2026, 7, 15)],
            "amount": [1000.0, 2000.0],
            "overdue": [False, False],
        }
    )
    inflows, outflows = cadence.confirmation_shift_adjustments(due, confirmed_references={"A"}, shift_days=7)
    assert len(inflows) == 1 and len(outflows) == 1
    assert float(outflows.iloc[0]["amount"]) == 2000.0
    assert inflows.iloc[0]["date"] == date(2026, 7, 22)


def test_drawing_power_headroom() -> None:
    result = cadence.drawing_power(stock_value=1_000_000, debtors=2_000_000, stock_margin_pct=50, debtor_margin_pct=25, sanctioned_limit=1_500_000, utilization=900_000)
    assert result["drawing_power"] == 2_000_000.0  # 0.5m + 1.5m
    assert result["effective_limit"] == 1_500_000.0
    assert result["headroom"] == 600_000.0


def test_month_of_year_index_and_seasonality_rebuild() -> None:
    history = pd.DataFrame({"month": ["2025-01-01", "2025-02-01", "2026-01-01", "2026-02-01"], "sales": [200.0, 100.0, 200.0, 100.0]})
    index = cadence.month_of_year_index(history, "sales")
    assert index[1] > 1.0 > index[2]
    projection = pd.DataFrame(
        {
            "date": [date(2026, 1, 1), date(2026, 2, 1)],
            "opening_balance": [100.0, 0.0],
            "expected_receipts": [50.0, 50.0],
            "other_inflows": [0.0, 0.0],
            "expected_payments": [0.0, 0.0],
            "other_outflows": [0.0, 0.0],
            "closing_balance": [150.0, 200.0],
        }
    )
    seasoned = cadence.apply_seasonality(projection, index, {})
    assert float(seasoned.iloc[0]["expected_receipts"]) > 50.0 > float(seasoned.iloc[1]["expected_receipts"])
    net = (seasoned["expected_receipts"] - seasoned["expected_payments"]).sum()
    assert abs(float(seasoned.iloc[-1]["closing_balance"]) - (100.0 + float(net))) < 0.01


def test_driver_budget_shape_and_capex_month() -> None:
    budget = cadence.build_driver_budget(
        opening_balance=500_000,
        as_of=date(2026, 7, 12),
        base_monthly_revenue=1_000_000,
        volume_growth_pct=10,
        price_growth_pct=5,
        gross_margin_pct=30,
        fixed_monthly_cost=200_000,
        fixed_growth_pct=6,
        capex_total=300_000,
        capex_month=3,
        months=12,
    )
    assert len(budget) == 12
    assert {"date", "closing_balance", "expected_receipts", "expected_payments"} <= set(budget.columns)
    # capex lands only in month 3
    p2, p3 = float(budget.iloc[1]["expected_payments"]), float(budget.iloc[2]["expected_payments"])
    assert p3 - p2 > 250_000


def test_statutory_calendar_contains_core_events_and_no_past_dates() -> None:
    calendar = statutory.build_statutory_calendar(date(2026, 7, 12), months=3, salary_amount=90_000)
    assert not calendar.empty
    assert {"GST", "TDS", "PF/ESI", "Payroll"} <= set(calendar["category"])
    assert (pd.to_datetime(calendar["date"]).dt.date >= date(2026, 7, 12)).all()
    # advance tax appears for September inside a 3-month window
    assert (calendar["category"] == "Advance tax").any()


def test_runs_store_roundtrip(tmp_path) -> None:
    store = tmp_path / "store.db"
    state = {
        "v3_receipt_factor": 0.95,
        "v3_as_of_date": date(2026, 7, 12),
        "v3_actions": [{"action_type": "pay_vendor_from_ledger", "revised_date": date(2026, 7, 20), "cash_impact": Decimal("30000.00")}],
    }
    frames = {"sales": pd.DataFrame({"invoice_number": ["A"], "due_date": [date(2026, 8, 1)], "outstanding_amount": [100.0]})}
    curve = pd.DataFrame({"date": [date(2026, 7, 12)], "closing_balance": [123.45]})
    run_id = runs_store.save_planning_run(store, "Weekly run", "run", date(2026, 7, 12), "FY2026", "Sample", {"lowest_cash": 1.0}, curve, state, frames)
    listed = runs_store.list_planning_runs(store)
    assert len(listed) == 1 and listed.iloc[0]["name"] == "Weekly run"
    loaded = runs_store.load_planning_run(store, run_id)
    assert loaded["state"]["v3_receipt_factor"] == 0.95
    assert loaded["state"]["v3_as_of_date"] == date(2026, 7, 12)
    assert loaded["state"]["v3_actions"][0]["cash_impact"] == Decimal("30000.00")
    assert loaded["frames"]["sales"].iloc[0]["due_date"] == date(2026, 8, 1)
    assert float(loaded["curve"].iloc[0]["closing_balance"]) == 123.45
    runs_store.delete_planning_run(store, run_id)
    assert runs_store.list_planning_runs(store).empty


def test_runs_store_confirmations_notes_calendar(tmp_path) -> None:
    store = tmp_path / "store.db"
    runs_store.set_receipt_confirmation(store, "INV-1", date(2026, 7, 13), True)
    runs_store.set_receipt_confirmation(store, "INV-2", date(2026, 7, 13), False)
    assert runs_store.get_confirmed_references(store, date(2026, 7, 13)) == {"INV-1"}
    runs_store.set_receipt_confirmation(store, "INV-1", date(2026, 7, 13), False)
    assert runs_store.get_confirmed_references(store, date(2026, 7, 13)) == set()

    runs_store.upsert_variance_note(store, "FY2026", "2026-07", "CFO", "Festival dip")
    runs_store.upsert_variance_note(store, "FY2026", "2026-07", "CFO", "Festival dip, recovering")
    notes = runs_store.list_variance_notes(store, "FY2026")
    assert len(notes) == 1 and "recovering" in notes.iloc[0]["note"]

    events = pd.DataFrame({"name": ["CC renewal"], "event_date": [date(2026, 9, 30)], "lead_days": [45], "notes": ["HDFC"]})
    runs_store.save_calendar_events(store, events)
    stored = runs_store.list_calendar_events(store)
    assert len(stored) == 1 and stored.iloc[0]["name"] == "CC renewal"


def test_encode_state_skips_unserializable() -> None:
    encoded, skipped = runs_store.encode_state({"good": 1, "bad": object()})
    assert "good" in encoded and skipped == ["bad"]
