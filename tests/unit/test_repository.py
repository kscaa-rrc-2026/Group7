from __future__ import annotations

from decimal import Decimal

import pandas as pd
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from database import Base
from models import ForecastResult, ForecastRun, ImportBatch, PurchaseBill, SalesInvoice
from msme_cashflow_app.db.repository import (
    list_forecast_runs,
    load_forecast_results,
    persist_customer_payment_patterns,
    persist_forecast_run,
    persist_forecast_scenarios,
    persist_statistical_forecasts,
    persist_purchase_register,
    persist_sales_register,
    persist_vendor_payment_patterns,
)


def _session_factory():
    engine = create_engine("sqlite+pysqlite:///:memory:", future=True)
    Base.metadata.create_all(bind=engine)
    return sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


def test_persist_sales_register_creates_import_batch_and_invoices() -> None:
    Session = _session_factory()
    session = Session()
    sales_register = pd.DataFrame(
        [
            {
                "invoice_number": "INV-1",
                "invoice_date": "2026-07-01",
                "customer_name": "Apex",
                "invoice_amount": 1000,
                "due_date": "2026-07-10",
                "amount_received": 200,
                "outstanding_amount": 800,
            }
        ]
    )

    result = persist_sales_register(session, "Test Co", "sales.csv", sales_register)

    assert result.record_count == 1
    assert session.query(ImportBatch).count() == 1
    assert session.query(SalesInvoice).count() == 1
    assert session.query(SalesInvoice).one().outstanding_amount == Decimal("800.00")
    session.close()


def test_persist_purchase_register_creates_purchase_bills() -> None:
    Session = _session_factory()
    session = Session()
    purchase_register = pd.DataFrame(
        [
            {
                "bill_number": "B-1",
                "bill_date": "2026-07-01",
                "vendor_name": "Steel",
                "bill_amount": 500,
                "due_date": "2026-07-08",
                "amount_paid": 100,
                "outstanding_amount": 400,
            }
        ]
    )

    result = persist_purchase_register(session, "Test Co", "purchase.csv", purchase_register)

    assert result.record_count == 1
    assert session.query(PurchaseBill).count() == 1
    assert session.query(PurchaseBill).one().outstanding_amount == Decimal("400.00")
    session.close()


def test_persist_forecast_run_stores_projection_rows() -> None:
    Session = _session_factory()
    session = Session()
    projection = pd.DataFrame(
        [
            {
                "date": pd.Timestamp("2026-07-01").date(),
                "opening_balance": Decimal("100.00"),
                "expected_receipts": Decimal("50.00"),
                "other_inflows": Decimal("0.00"),
                "expected_payments": Decimal("20.00"),
                "other_outflows": Decimal("0.00"),
                "closing_balance": Decimal("130.00"),
            },
            {
                "date": pd.Timestamp("2026-07-02").date(),
                "opening_balance": Decimal("130.00"),
                "expected_receipts": Decimal("0.00"),
                "other_inflows": Decimal("0.00"),
                "expected_payments": Decimal("30.00"),
                "other_outflows": Decimal("0.00"),
                "closing_balance": Decimal("100.00"),
            },
        ]
    )

    run_id = persist_forecast_run(session, "Test Co", "expected", projection, Decimal("100.00"))

    assert isinstance(run_id, int)
    assert session.query(ForecastRun).count() == 1
    assert session.query(ForecastResult).count() == 2
    session.close()


def test_persist_pattern_and_statistical_records_and_reload_saved_runs() -> None:
    Session = _session_factory()
    session = Session()
    customer_summary = pd.DataFrame(
        [
            {
                "customer_name": "Apex",
                "average_collection_days": 12,
                "median_collection_days": 11,
                "collection_days_std_dev": 2,
                "percent_paid_on_time": 70,
                "percent_overdue": 30,
                "probability_within_7_days": 20,
                "probability_within_15_days": 80,
                "probability_within_30_days": 100,
                "probability_within_60_days": 100,
            }
        ]
    )
    vendor_summary = pd.DataFrame(
        [
            {
                "vendor_name": "Steel",
                "average_payment_days": 9,
                "median_payment_days": 8,
                "payment_variability": 2,
                "typical_delay": 3,
                "vendor_criticality": "medium",
            }
        ]
    )
    forecast = pd.DataFrame(
        [
            {"date": pd.Timestamp("2026-08-01").date(), "forecast_amount": 125.0},
        ]
    )
    scenarios = pd.DataFrame(
        [
            {"name": "expected", "receipt_delay_days": 0, "order_probability_adjustment": 100, "include_non_critical_deferrals": False, "is_default": True}
        ]
    )
    projection = pd.DataFrame(
        [
            {
                "date": pd.Timestamp("2026-07-01").date(),
                "opening_balance": Decimal("100.00"),
                "expected_receipts": Decimal("50.00"),
                "other_inflows": Decimal("0.00"),
                "expected_payments": Decimal("20.00"),
                "other_outflows": Decimal("0.00"),
                "closing_balance": Decimal("130.00"),
            }
        ]
    )

    persist_customer_payment_patterns(session, "Test Co", customer_summary)
    persist_vendor_payment_patterns(session, "Test Co", vendor_summary)
    persist_statistical_forecasts(
        session,
        "Test Co",
        "sales",
        "moving_average_3m",
        forecast,
        "medium",
        "Enough points",
        Decimal("5.00"),
        Decimal("6.00"),
        Decimal("7.0000"),
    )
    persist_forecast_scenarios(session, "Test Co", scenarios)
    run_id = persist_forecast_run(session, "Test Co", "expected", projection, Decimal("100.00"))

    runs = list_forecast_runs(session, "Test Co")
    results = load_forecast_results(session, run_id)

    assert len(runs.index) == 1
    assert runs.iloc[0]["scenario_name"] == "expected"
    assert len(results.index) == 1
    assert results.iloc[0]["closing_balance"] == Decimal("130.00")
    session.close()
