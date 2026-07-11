from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Callable

import pandas as pd
from sqlalchemy.orm import Session

from models import (
    BankTransaction,
    Company,
    Customer,
    CustomerPaymentPattern,
    ForecastScenario,
    ForecastResult,
    ForecastRun,
    ForecastAssumption,
    ImportBatch,
    PurchaseBill,
    SalesInvoice,
    StatisticalForecast,
    Vendor,
    VendorPaymentPattern,
)


@dataclass(slots=True)
class ImportPersistenceResult:
    import_batch_id: int
    record_count: int


@dataclass(slots=True)
class StatisticalPersistenceResult:
    stored_rows: int


def _get_or_create_customer(session: Session, company_id: int, customer_name: str) -> Customer:
    customer = session.query(Customer).filter(Customer.company_id == company_id, Customer.name == customer_name).one_or_none()
    if customer is not None:
        return customer
    customer = Customer(company_id=company_id, name=customer_name)
    session.add(customer)
    session.flush()
    return customer


def _get_or_create_vendor(session: Session, company_id: int, vendor_name: str) -> Vendor:
    vendor = session.query(Vendor).filter(Vendor.company_id == company_id, Vendor.name == vendor_name).one_or_none()
    if vendor is not None:
        return vendor
    vendor = Vendor(company_id=company_id, name=vendor_name)
    session.add(vendor)
    session.flush()
    return vendor


def get_or_create_company(session: Session, company_name: str) -> Company:
    company = session.query(Company).filter(Company.name == company_name).one_or_none()
    if company is not None:
        return company

    company = Company(name=company_name)
    session.add(company)
    session.flush()
    return company


def create_import_batch(
    session: Session,
    company_id: int,
    batch_type: str,
    source_filename: str,
    row_count: int,
    imported_by: str | None = None,
) -> ImportBatch:
    batch = ImportBatch(
        company_id=company_id,
        batch_type=batch_type,
        source_filename=source_filename,
        imported_by=imported_by,
        status="completed",
        row_count=row_count,
        error_count=0,
    )
    session.add(batch)
    session.flush()
    return batch


def _decimal(value: object) -> Decimal:
    return Decimal(str(value or 0)).quantize(Decimal("0.01"))


def _date(value: object) -> date:
    return pd.Timestamp(value).date()


def _replace_existing_records(session: Session, company_id: int, model, number_column: str, references: list[str]) -> None:
    if not references:
        return
    column = getattr(model, number_column)
    session.query(model).filter(model.company_id == company_id, column.in_(references)).delete(synchronize_session=False)


def persist_sales_register(
    session: Session,
    company_name: str,
    source_filename: str,
    sales_register: pd.DataFrame,
    imported_by: str | None = None,
) -> ImportPersistenceResult:
    company = get_or_create_company(session, company_name)
    import_batch = create_import_batch(session, company.id, "sales_register", source_filename, len(sales_register.index), imported_by)
    references = sales_register["invoice_number"].astype(str).tolist()
    _replace_existing_records(session, company.id, SalesInvoice, "invoice_number", references)

    for row in sales_register.to_dict("records"):
        session.add(
            SalesInvoice(
                company_id=company.id,
                import_batch_id=import_batch.id,
                invoice_number=str(row["invoice_number"]),
                invoice_date=_date(row["invoice_date"]),
                due_date=_date(row["due_date"]),
                customer_name=str(row["customer_name"]),
                invoice_amount=_decimal(row["invoice_amount"]),
                amount_received=_decimal(row["amount_received"]),
                outstanding_amount=_decimal(row["outstanding_amount"]),
                status="paid" if _decimal(row["outstanding_amount"]) == Decimal("0.00") else "open",
            )
        )

    session.commit()
    return ImportPersistenceResult(import_batch_id=import_batch.id, record_count=len(sales_register.index))


def persist_purchase_register(
    session: Session,
    company_name: str,
    source_filename: str,
    purchase_register: pd.DataFrame,
    imported_by: str | None = None,
) -> ImportPersistenceResult:
    company = get_or_create_company(session, company_name)
    import_batch = create_import_batch(session, company.id, "purchase_register", source_filename, len(purchase_register.index), imported_by)
    references = purchase_register["bill_number"].astype(str).tolist()
    _replace_existing_records(session, company.id, PurchaseBill, "bill_number", references)

    for row in purchase_register.to_dict("records"):
        session.add(
            PurchaseBill(
                company_id=company.id,
                import_batch_id=import_batch.id,
                bill_number=str(row["bill_number"]),
                bill_date=_date(row["bill_date"]),
                due_date=_date(row["due_date"]),
                vendor_name=str(row["vendor_name"]),
                bill_amount=_decimal(row["bill_amount"]),
                amount_paid=_decimal(row["amount_paid"]),
                outstanding_amount=_decimal(row["outstanding_amount"]),
                status="paid" if _decimal(row["outstanding_amount"]) == Decimal("0.00") else "open",
            )
        )

    session.commit()
    return ImportPersistenceResult(import_batch_id=import_batch.id, record_count=len(purchase_register.index))


def persist_bank_statement(
    session: Session,
    company_name: str,
    source_filename: str,
    bank_statement: pd.DataFrame,
    imported_by: str | None = None,
) -> ImportPersistenceResult:
    company = get_or_create_company(session, company_name)
    import_batch = create_import_batch(session, company.id, "bank_statement", source_filename, len(bank_statement.index), imported_by)

    for row in bank_statement.to_dict("records"):
        session.add(
            BankTransaction(
                company_id=company.id,
                import_batch_id=import_batch.id,
                transaction_date=_date(row["transaction_date"]),
                description=str(row["description"]),
                debit=_decimal(row["debit"]),
                credit=_decimal(row["credit"]),
                closing_balance=_decimal(row["closing_balance"]),
            )
        )

    session.commit()
    return ImportPersistenceResult(import_batch_id=import_batch.id, record_count=len(bank_statement.index))


def persist_forecast_run(
    session: Session,
    company_name: str,
    scenario_name: str,
    projection: pd.DataFrame,
    opening_balance: Decimal,
    run_type: str = "deterministic",
) -> int:
    company = get_or_create_company(session, company_name)
    forecast_run = ForecastRun(
        company_id=company.id,
        scenario_name=scenario_name,
        forecast_start_date=projection.iloc[0]["date"],
        forecast_end_date=projection.iloc[-1]["date"],
        opening_cash_balance=opening_balance,
        status="completed",
        run_type=run_type,
    )
    session.add(forecast_run)
    session.flush()

    for row in projection.to_dict("records"):
        session.add(
            ForecastResult(
                forecast_run_id=forecast_run.id,
                result_date=row["date"],
                opening_balance=_decimal(row["opening_balance"]),
                expected_receipts=_decimal(row["expected_receipts"]),
                other_inflows=_decimal(row["other_inflows"]),
                expected_payments=_decimal(row["expected_payments"]),
                other_outflows=_decimal(row["other_outflows"]),
                closing_balance=_decimal(row["closing_balance"]),
            )
        )

    session.commit()
    return forecast_run.id


def persist_forecast_assumptions(
    session: Session,
    company_name: str,
    assumptions: pd.DataFrame,
) -> int:
    company = get_or_create_company(session, company_name)
    session.query(ForecastAssumption).filter(ForecastAssumption.company_id == company.id).delete(synchronize_session=False)
    for row in assumptions.to_dict("records"):
        session.add(
            ForecastAssumption(
                company_id=company.id,
                name=str(row["name"]),
                category=str(row["category"]),
                amount=_decimal(row["amount"]),
                start_date=_date(row["start_date"]),
                end_date=None if pd.isna(row.get("end_date")) else _date(row["end_date"]),
                frequency=str(row["frequency"]),
                cash_flow_type=str(row["cash_flow_type"]),
                probability=_decimal(row.get("probability", 100)),
                confidence_level=str(row.get("confidence_level", "medium")),
                scenario=str(row.get("scenario", "expected")),
                notes=row.get("notes"),
            )
        )
    session.commit()
    return len(assumptions.index)


def persist_forecast_scenarios(
    session: Session,
    company_name: str,
    scenarios: pd.DataFrame,
) -> int:
    company = get_or_create_company(session, company_name)
    session.query(ForecastScenario).filter(ForecastScenario.company_id == company.id).delete(synchronize_session=False)
    for row in scenarios.to_dict("records"):
        session.add(
            ForecastScenario(
                company_id=company.id,
                name=str(row["name"]),
                description=row.get("description"),
                receipt_delay_days=int(row.get("receipt_delay_days", 0)),
                order_probability_adjustment=_decimal(row.get("order_probability_adjustment", 100)),
                include_non_critical_deferrals=bool(row.get("include_non_critical_deferrals", False)),
                is_default=bool(row.get("is_default", False)),
            )
        )
    session.commit()
    return len(scenarios.index)


def persist_customer_payment_patterns(
    session: Session,
    company_name: str,
    summary: pd.DataFrame,
) -> int:
    company = get_or_create_company(session, company_name)
    session.query(CustomerPaymentPattern).filter(CustomerPaymentPattern.company_id == company.id).delete(synchronize_session=False)
    for row in summary.to_dict("records"):
        customer = _get_or_create_customer(session, company.id, str(row["customer_name"]))
        session.add(
            CustomerPaymentPattern(
                company_id=company.id,
                customer_id=customer.id,
                average_collection_days=_decimal(row.get("average_collection_days")),
                median_collection_days=_decimal(row.get("median_collection_days")),
                collection_days_std_dev=_decimal(row.get("collection_days_std_dev")),
                percent_paid_on_time=_decimal(row.get("percent_paid_on_time")),
                percent_overdue=_decimal(row.get("percent_overdue")),
                probability_within_7_days=_decimal(row.get("probability_within_7_days")),
                probability_within_15_days=_decimal(row.get("probability_within_15_days")),
                probability_within_30_days=_decimal(row.get("probability_within_30_days")),
                probability_within_60_days=_decimal(row.get("probability_within_60_days")),
                recent_behaviour_notes=row.get("recent_behaviour_notes"),
            )
        )
    session.commit()
    return len(summary.index)


def persist_vendor_payment_patterns(
    session: Session,
    company_name: str,
    summary: pd.DataFrame,
) -> int:
    company = get_or_create_company(session, company_name)
    session.query(VendorPaymentPattern).filter(VendorPaymentPattern.company_id == company.id).delete(synchronize_session=False)
    for row in summary.to_dict("records"):
        vendor = _get_or_create_vendor(session, company.id, str(row["vendor_name"]))
        session.add(
            VendorPaymentPattern(
                company_id=company.id,
                vendor_id=vendor.id,
                average_payment_days=_decimal(row.get("average_payment_days")),
                median_payment_days=_decimal(row.get("median_payment_days")),
                payment_variability=_decimal(row.get("payment_variability")),
                typical_delay_days=_decimal(row.get("typical_delay", row.get("typical_delay_days"))),
                vendor_criticality=str(row.get("vendor_criticality", "review_required")),
                notes=row.get("notes"),
            )
        )
    session.commit()
    return len(summary.index)


def persist_statistical_forecasts(
    session: Session,
    company_name: str,
    metric_name: str,
    model_name: str,
    forecast: pd.DataFrame,
    confidence_level: str,
    confidence_reason: str,
    mae: Decimal | None,
    rmse: Decimal | None,
    mape: Decimal | None,
) -> StatisticalPersistenceResult:
    company = get_or_create_company(session, company_name)
    session.query(StatisticalForecast).filter(
        StatisticalForecast.company_id == company.id,
        StatisticalForecast.metric_name == metric_name,
        StatisticalForecast.model_name == model_name,
    ).delete(synchronize_session=False)

    for row in forecast.to_dict("records"):
        expected_value = _decimal(row.get("forecast_amount", row.get("expected_value", 0)))
        lower_estimate = _decimal(row.get("lower_estimate", expected_value * Decimal("0.90")))
        upper_estimate = _decimal(row.get("upper_estimate", expected_value * Decimal("1.10")))
        session.add(
            StatisticalForecast(
                company_id=company.id,
                metric_name=metric_name,
                model_name=model_name,
                forecast_date=_date(row["date"]),
                expected_value=expected_value,
                lower_estimate=lower_estimate,
                upper_estimate=upper_estimate,
                confidence_level=confidence_level,
                confidence_reason=confidence_reason,
                mae=mae,
                rmse=rmse,
                mape=mape,
            )
        )
    session.commit()
    return StatisticalPersistenceResult(stored_rows=len(forecast.index))


def list_forecast_runs(session: Session, company_name: str) -> pd.DataFrame:
    company = session.query(Company).filter(Company.name == company_name).one_or_none()
    if company is None:
        return pd.DataFrame()
    rows = (
        session.query(ForecastRun)
        .filter(ForecastRun.company_id == company.id)
        .order_by(ForecastRun.created_at.desc())
        .all()
    )
    return pd.DataFrame(
        [
            {
                "run_id": row.id,
                "scenario_name": row.scenario_name,
                "forecast_start_date": row.forecast_start_date,
                "forecast_end_date": row.forecast_end_date,
                "opening_cash_balance": row.opening_cash_balance,
                "status": row.status,
                "run_type": row.run_type,
            }
            for row in rows
        ]
    )


def load_forecast_results(session: Session, run_id: int) -> pd.DataFrame:
    rows = (
        session.query(ForecastResult)
        .filter(ForecastResult.forecast_run_id == run_id)
        .order_by(ForecastResult.result_date.asc())
        .all()
    )
    return pd.DataFrame(
        [
            {
                "date": row.result_date,
                "opening_balance": row.opening_balance,
                "expected_receipts": row.expected_receipts,
                "other_inflows": row.other_inflows,
                "expected_payments": row.expected_payments,
                "other_outflows": row.other_outflows,
                "closing_balance": row.closing_balance,
            }
            for row in rows
        ]
    )


def with_session(session_factory: Callable[[], Session], fn: Callable[[Session], object]) -> object:
    session = session_factory()
    try:
        return fn(session)
    finally:
        session.close()
