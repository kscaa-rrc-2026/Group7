from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database import Base


Amount = Numeric(14, 2)
Probability = Numeric(5, 2)


def utc_now() -> datetime:
    return datetime.now(UTC)


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=utc_now,
        onupdate=utc_now,
        nullable=False,
    )


class Company(TimestampMixin, Base):
    __tablename__ = "companies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    legal_name: Mapped[str | None] = mapped_column(String(255))
    gstin: Mapped[str | None] = mapped_column(String(32))
    pan: Mapped[str | None] = mapped_column(String(16))
    base_currency: Mapped[str] = mapped_column(String(8), default="INR", nullable=False)

    customers: Mapped[list["Customer"]] = relationship(back_populates="company")
    vendors: Mapped[list["Vendor"]] = relationship(back_populates="company")


class Customer(TimestampMixin, Base):
    __tablename__ = "customers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    code: Mapped[str | None] = mapped_column(String(64))
    email: Mapped[str | None] = mapped_column(String(255))
    phone: Mapped[str | None] = mapped_column(String(64))
    credit_days: Mapped[int | None] = mapped_column(Integer)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    company: Mapped["Company"] = relationship(back_populates="customers")
    sales_invoices: Mapped[list["SalesInvoice"]] = relationship(back_populates="customer")
    payment_patterns: Mapped[list["CustomerPaymentPattern"]] = relationship(back_populates="customer")


class Vendor(TimestampMixin, Base):
    __tablename__ = "vendors"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    code: Mapped[str | None] = mapped_column(String(64))
    email: Mapped[str | None] = mapped_column(String(255))
    phone: Mapped[str | None] = mapped_column(String(64))
    standard_credit_days: Mapped[int | None] = mapped_column(Integer)
    criticality: Mapped[str | None] = mapped_column(String(32))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    company: Mapped["Company"] = relationship(back_populates="vendors")
    purchase_bills: Mapped[list["PurchaseBill"]] = relationship(back_populates="vendor")
    payment_patterns: Mapped[list["VendorPaymentPattern"]] = relationship(back_populates="vendor")


class ImportBatch(TimestampMixin, Base):
    __tablename__ = "import_batches"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company_id: Mapped[int | None] = mapped_column(ForeignKey("companies.id"))
    batch_type: Mapped[str] = mapped_column(String(64), nullable=False)
    source_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    imported_by: Mapped[str | None] = mapped_column(String(255))
    imported_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)
    row_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text)

    sales_invoices: Mapped[list["SalesInvoice"]] = relationship(back_populates="import_batch")
    purchase_bills: Mapped[list["PurchaseBill"]] = relationship(back_populates="import_batch")
    bank_transactions: Mapped[list["BankTransaction"]] = relationship(back_populates="import_batch")


class SalesInvoice(TimestampMixin, Base):
    __tablename__ = "sales_invoices"
    __table_args__ = (UniqueConstraint("company_id", "invoice_number", name="uq_sales_invoice_company_number"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), nullable=False)
    customer_id: Mapped[int | None] = mapped_column(ForeignKey("customers.id"))
    import_batch_id: Mapped[int | None] = mapped_column(ForeignKey("import_batches.id"))
    invoice_number: Mapped[str] = mapped_column(String(128), nullable=False)
    invoice_date: Mapped[date] = mapped_column(Date, nullable=False)
    due_date: Mapped[date] = mapped_column(Date, nullable=False)
    customer_name: Mapped[str] = mapped_column(String(255), nullable=False)
    invoice_amount: Mapped[Decimal] = mapped_column(Amount, nullable=False)
    amount_received: Mapped[Decimal] = mapped_column(Amount, default=0, nullable=False)
    outstanding_amount: Mapped[Decimal] = mapped_column(Amount, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="open", nullable=False)
    notes: Mapped[str | None] = mapped_column(Text)

    customer: Mapped["Customer | None"] = relationship(back_populates="sales_invoices")
    import_batch: Mapped["ImportBatch | None"] = relationship(back_populates="sales_invoices")


class PurchaseBill(TimestampMixin, Base):
    __tablename__ = "purchase_bills"
    __table_args__ = (UniqueConstraint("company_id", "bill_number", name="uq_purchase_bill_company_number"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), nullable=False)
    vendor_id: Mapped[int | None] = mapped_column(ForeignKey("vendors.id"))
    import_batch_id: Mapped[int | None] = mapped_column(ForeignKey("import_batches.id"))
    bill_number: Mapped[str] = mapped_column(String(128), nullable=False)
    bill_date: Mapped[date] = mapped_column(Date, nullable=False)
    due_date: Mapped[date] = mapped_column(Date, nullable=False)
    vendor_name: Mapped[str] = mapped_column(String(255), nullable=False)
    bill_amount: Mapped[Decimal] = mapped_column(Amount, nullable=False)
    amount_paid: Mapped[Decimal] = mapped_column(Amount, default=0, nullable=False)
    outstanding_amount: Mapped[Decimal] = mapped_column(Amount, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="open", nullable=False)
    notes: Mapped[str | None] = mapped_column(Text)

    vendor: Mapped["Vendor | None"] = relationship(back_populates="purchase_bills")
    import_batch: Mapped["ImportBatch | None"] = relationship(back_populates="purchase_bills")


class BankTransaction(TimestampMixin, Base):
    __tablename__ = "bank_transactions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), nullable=False)
    import_batch_id: Mapped[int | None] = mapped_column(ForeignKey("import_batches.id"))
    transaction_date: Mapped[date] = mapped_column(Date, nullable=False)
    description: Mapped[str] = mapped_column(String(500), nullable=False)
    debit: Mapped[Decimal] = mapped_column(Amount, default=0, nullable=False)
    credit: Mapped[Decimal] = mapped_column(Amount, default=0, nullable=False)
    closing_balance: Mapped[Decimal] = mapped_column(Amount, nullable=False)
    reference_number: Mapped[str | None] = mapped_column(String(128))

    import_batch: Mapped["ImportBatch | None"] = relationship(back_populates="bank_transactions")


class ForecastAssumption(TimestampMixin, Base):
    __tablename__ = "forecast_assumptions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Amount, nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date | None] = mapped_column(Date)
    frequency: Mapped[str] = mapped_column(String(32), nullable=False)
    cash_flow_type: Mapped[str] = mapped_column(String(32), nullable=False)
    probability: Mapped[Decimal] = mapped_column(Probability, default=100, nullable=False)
    confidence_level: Mapped[str] = mapped_column(String(32), default="medium", nullable=False)
    scenario: Mapped[str] = mapped_column(String(32), default="expected", nullable=False)
    notes: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class FutureOrder(TimestampMixin, Base):
    __tablename__ = "future_orders"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), nullable=False)
    customer_id: Mapped[int | None] = mapped_column(ForeignKey("customers.id"))
    order_reference: Mapped[str] = mapped_column(String(128), nullable=False)
    customer_name: Mapped[str] = mapped_column(String(255), nullable=False)
    order_value: Mapped[Decimal] = mapped_column(Amount, nullable=False)
    expected_invoice_date: Mapped[date] = mapped_column(Date, nullable=False)
    expected_collection_date: Mapped[date | None] = mapped_column(Date)
    probability: Mapped[Decimal] = mapped_column(Probability, default=100, nullable=False)
    inclusion_method: Mapped[str] = mapped_column(String(32), default="probability_weighted", nullable=False)
    scenario: Mapped[str] = mapped_column(String(32), default="expected", nullable=False)
    notes: Mapped[str | None] = mapped_column(Text)


class FixedCost(TimestampMixin, Base):
    __tablename__ = "fixed_costs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Amount, nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date | None] = mapped_column(Date)
    frequency: Mapped[str] = mapped_column(String(32), nullable=False)
    mandatory: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text)


class CapitalExpenditure(TimestampMixin, Base):
    __tablename__ = "capital_expenditure"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), nullable=False)
    asset_name: Mapped[str] = mapped_column(String(255), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Amount, nullable=False)
    expected_payment_date: Mapped[date] = mapped_column(Date, nullable=False)
    priority: Mapped[str] = mapped_column(String(32), default="medium", nullable=False)
    can_postpone: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text)


class RecurringCashFlow(TimestampMixin, Base):
    __tablename__ = "recurring_cash_flows"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    direction: Mapped[str] = mapped_column(String(16), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Amount, nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date | None] = mapped_column(Date)
    frequency: Mapped[str] = mapped_column(String(32), nullable=False)
    notes: Mapped[str | None] = mapped_column(Text)


class ForecastScenario(TimestampMixin, Base):
    __tablename__ = "forecast_scenarios"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    receipt_delay_days: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    order_probability_adjustment: Mapped[Decimal] = mapped_column(Probability, default=100, nullable=False)
    include_non_critical_deferrals: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class CashGapAction(TimestampMixin, Base):
    __tablename__ = "cash_gap_actions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), nullable=False)
    action_type: Mapped[str] = mapped_column(String(64), nullable=False)
    reference_type: Mapped[str | None] = mapped_column(String(32))
    reference_id: Mapped[int | None] = mapped_column(Integer)
    reference_number: Mapped[str | None] = mapped_column(String(128))
    original_date: Mapped[date | None] = mapped_column(Date)
    revised_date: Mapped[date | None] = mapped_column(Date)
    original_amount: Mapped[Decimal | None] = mapped_column(Amount)
    revised_amount: Mapped[Decimal | None] = mapped_column(Amount)
    discount_or_penalty: Mapped[Decimal] = mapped_column(Amount, default=0, nullable=False)
    cash_impact: Mapped[Decimal] = mapped_column(Amount, default=0, nullable=False)
    reason: Mapped[str | None] = mapped_column(Text)
    approval_status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)
    scenario: Mapped[str] = mapped_column(String(32), default="expected", nullable=False)


class StatisticalForecast(TimestampMixin, Base):
    __tablename__ = "statistical_forecasts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), nullable=False)
    metric_name: Mapped[str] = mapped_column(String(64), nullable=False)
    model_name: Mapped[str] = mapped_column(String(64), nullable=False)
    forecast_date: Mapped[date] = mapped_column(Date, nullable=False)
    expected_value: Mapped[Decimal] = mapped_column(Amount, nullable=False)
    lower_estimate: Mapped[Decimal | None] = mapped_column(Amount)
    upper_estimate: Mapped[Decimal | None] = mapped_column(Amount)
    confidence_level: Mapped[str] = mapped_column(String(32), nullable=False)
    confidence_reason: Mapped[str | None] = mapped_column(Text)
    mae: Mapped[Decimal | None] = mapped_column(Amount)
    rmse: Mapped[Decimal | None] = mapped_column(Amount)
    mape: Mapped[Decimal | None] = mapped_column(Numeric(8, 4))
    run_date: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class CustomerPaymentPattern(TimestampMixin, Base):
    __tablename__ = "customer_payment_patterns"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), nullable=False)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"), nullable=False)
    average_collection_days: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    median_collection_days: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    collection_days_std_dev: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    percent_paid_on_time: Mapped[Decimal | None] = mapped_column(Probability)
    percent_overdue: Mapped[Decimal | None] = mapped_column(Probability)
    probability_within_7_days: Mapped[Decimal | None] = mapped_column(Probability)
    probability_within_15_days: Mapped[Decimal | None] = mapped_column(Probability)
    probability_within_30_days: Mapped[Decimal | None] = mapped_column(Probability)
    probability_within_60_days: Mapped[Decimal | None] = mapped_column(Probability)
    recent_behaviour_notes: Mapped[str | None] = mapped_column(Text)

    customer: Mapped["Customer"] = relationship(back_populates="payment_patterns")


class VendorPaymentPattern(TimestampMixin, Base):
    __tablename__ = "vendor_payment_patterns"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), nullable=False)
    vendor_id: Mapped[int] = mapped_column(ForeignKey("vendors.id"), nullable=False)
    average_payment_days: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    median_payment_days: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    payment_variability: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    typical_delay_days: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    vendor_criticality: Mapped[str | None] = mapped_column(String(32))
    notes: Mapped[str | None] = mapped_column(Text)

    vendor: Mapped["Vendor"] = relationship(back_populates="payment_patterns")


class ForecastRun(TimestampMixin, Base):
    __tablename__ = "forecast_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), nullable=False)
    scenario_name: Mapped[str] = mapped_column(String(64), nullable=False)
    forecast_start_date: Mapped[date] = mapped_column(Date, nullable=False)
    forecast_end_date: Mapped[date] = mapped_column(Date, nullable=False)
    opening_cash_balance: Mapped[Decimal] = mapped_column(Amount, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="draft", nullable=False)
    run_type: Mapped[str] = mapped_column(String(32), default="deterministic", nullable=False)

    results: Mapped[list["ForecastResult"]] = relationship(back_populates="forecast_run")


class ForecastResult(TimestampMixin, Base):
    __tablename__ = "forecast_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    forecast_run_id: Mapped[int] = mapped_column(ForeignKey("forecast_runs.id"), nullable=False)
    result_date: Mapped[date] = mapped_column(Date, nullable=False)
    opening_balance: Mapped[Decimal] = mapped_column(Amount, nullable=False)
    expected_receipts: Mapped[Decimal] = mapped_column(Amount, default=0, nullable=False)
    other_inflows: Mapped[Decimal] = mapped_column(Amount, default=0, nullable=False)
    expected_payments: Mapped[Decimal] = mapped_column(Amount, default=0, nullable=False)
    other_outflows: Mapped[Decimal] = mapped_column(Amount, default=0, nullable=False)
    closing_balance: Mapped[Decimal] = mapped_column(Amount, nullable=False)
    confidence_level: Mapped[str | None] = mapped_column(String(32))
    notes: Mapped[str | None] = mapped_column(Text)

    forecast_run: Mapped["ForecastRun"] = relationship(back_populates="results")


class AuditLog(TimestampMixin, Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company_id: Mapped[int | None] = mapped_column(ForeignKey("companies.id"))
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False)
    entity_id: Mapped[int | None] = mapped_column(Integer)
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    actor: Mapped[str | None] = mapped_column(String(255))
    details: Mapped[str | None] = mapped_column(Text)
