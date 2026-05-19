"""SQLAlchemy-based storage for invoice records and line items."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    Column,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    create_engine,
)
from sqlalchemy.orm import Session, declarative_base, relationship, sessionmaker

from invoice_scanner.config import get_settings
from invoice_scanner.models.invoice import (
    InvoiceData,
    InvoiceLineItem,
    InvoiceRecord,
    ProcessingStatus,
)
from invoice_scanner.utils.logging import get_logger

logger = get_logger(__name__)
Base = declarative_base()


class InvoiceTable(Base):
    __tablename__ = "invoices"

    id = Column(Integer, primary_key=True, autoincrement=True)
    source_file = Column(String(500), nullable=False)
    source_path = Column(String(1000), nullable=False)
    file_hash = Column(String(64), nullable=False, unique=True, index=True)
    file_type = Column(String(10), nullable=False)
    file_size_bytes = Column(Integer, default=0)

    status = Column(Enum(ProcessingStatus), default=ProcessingStatus.PENDING, index=True)
    error_message = Column(Text, nullable=True)
    retry_count = Column(Integer, default=0)
    extraction_engine = Column(String(50), default="")

    invoice_number = Column(String(100), nullable=True, index=True)
    invoice_date = Column(DateTime, nullable=True)
    due_date = Column(DateTime, nullable=True)
    purchase_order = Column(String(100), nullable=True)

    vendor_name = Column(String(300), nullable=True, index=True)
    vendor_address = Column(Text, nullable=True)
    vendor_tax_id = Column(String(50), nullable=True)
    vendor_email = Column(String(200), nullable=True)
    vendor_phone = Column(String(50), nullable=True)

    customer_name = Column(String(300), nullable=True)
    customer_address = Column(Text, nullable=True)

    subtotal = Column(Numeric(12, 2), nullable=True)
    tax_rate = Column(Float, nullable=True)
    tax_amount = Column(Numeric(12, 2), nullable=True)
    discount = Column(Numeric(12, 2), nullable=True)
    total_amount = Column(Numeric(12, 2), nullable=True)
    amount_due = Column(Numeric(12, 2), nullable=True)
    currency = Column(String(10), default="USD")

    payment_terms = Column(String(200), nullable=True)
    bank_name = Column(String(200), nullable=True)
    bank_account = Column(String(100), nullable=True)
    bank_routing = Column(String(100), nullable=True)

    extraction_confidence = Column(Float, default=0.0)
    raw_text = Column(Text, default="")

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    processed_at = Column(DateTime, nullable=True)

    line_items = relationship("LineItemTable", back_populates="invoice", cascade="all, delete-orphan")


class LineItemTable(Base):
    __tablename__ = "invoice_line_items"

    id = Column(Integer, primary_key=True, autoincrement=True)
    invoice_id = Column(Integer, ForeignKey("invoices.id", ondelete="CASCADE"), nullable=False)
    description = Column(Text, default="")
    quantity = Column(Numeric(10, 3), nullable=True)
    unit_price = Column(Numeric(12, 2), nullable=True)
    amount = Column(Numeric(12, 2), nullable=True)

    invoice = relationship("InvoiceTable", back_populates="line_items")


_engine = None
_SessionLocal = None


def init_db(url: str | None = None) -> sessionmaker:
    global _engine, _SessionLocal
    if url is None:
        url = get_settings().database_url
    _engine = create_engine(url, echo=False, pool_pre_ping=True)
    Base.metadata.create_all(_engine)
    _SessionLocal = sessionmaker(bind=_engine)
    logger.info("database.initialized", url=url.split("@")[-1] if "@" in url else url)
    return _SessionLocal


def get_session() -> Session:
    global _SessionLocal
    if _SessionLocal is None:
        init_db()
    assert _SessionLocal is not None
    return _SessionLocal()


class InvoiceRepository:
    """Data access layer for invoice records."""

    def __init__(self, session: Session | None = None) -> None:
        self._session = session or get_session()

    @property
    def session(self) -> Session:
        return self._session

    def file_already_processed(self, file_hash: str) -> bool:
        return (
            self._session.query(InvoiceTable)
            .filter(InvoiceTable.file_hash == file_hash)
            .first()
            is not None
        )

    def create_pending(self, record: InvoiceRecord) -> int:
        row = InvoiceTable(
            source_file=record.source_file,
            source_path=record.source_path,
            file_hash=record.file_hash,
            file_type=record.file_type,
            file_size_bytes=record.file_size_bytes,
            status=ProcessingStatus.PENDING,
        )
        self._session.add(row)
        self._session.commit()
        return row.id  # type: ignore[return-value]

    def mark_completed(
        self, invoice_id: int, data: InvoiceData, engine: str
    ) -> None:
        row = self._session.get(InvoiceTable, invoice_id)
        if row is None:
            raise ValueError(f"Invoice {invoice_id} not found")

        row.status = ProcessingStatus.COMPLETED
        row.extraction_engine = engine
        row.processed_at = datetime.utcnow()
        row.extraction_confidence = data.extraction_confidence
        row.raw_text = data.raw_text[:50000]

        row.invoice_number = data.invoice_number
        row.invoice_date = data.invoice_date
        row.due_date = data.due_date
        row.purchase_order = data.purchase_order
        row.vendor_name = data.vendor_name
        row.vendor_address = data.vendor_address
        row.vendor_tax_id = data.vendor_tax_id
        row.vendor_email = data.vendor_email
        row.vendor_phone = data.vendor_phone
        row.customer_name = data.customer_name
        row.customer_address = data.customer_address
        row.subtotal = data.subtotal
        row.tax_rate = float(data.tax_rate) if data.tax_rate else None
        row.tax_amount = data.tax_amount
        row.discount = data.discount
        row.total_amount = data.total_amount
        row.amount_due = data.amount_due
        row.currency = data.currency
        row.payment_terms = data.payment_terms
        row.bank_name = data.bank_name
        row.bank_account = data.bank_account
        row.bank_routing = data.bank_routing

        row.line_items.clear()
        for item in data.line_items:
            row.line_items.append(
                LineItemTable(
                    description=item.description,
                    quantity=item.quantity,
                    unit_price=item.unit_price,
                    amount=item.amount,
                )
            )

        self._session.commit()

    def mark_failed(self, invoice_id: int, error: str) -> None:
        row = self._session.get(InvoiceTable, invoice_id)
        if row is None:
            return
        row.status = ProcessingStatus.FAILED
        row.error_message = error[:2000]
        row.retry_count = (row.retry_count or 0) + 1
        row.updated_at = datetime.utcnow()
        self._session.commit()

    def mark_needs_review(self, invoice_id: int) -> None:
        row = self._session.get(InvoiceTable, invoice_id)
        if row is None:
            return
        row.status = ProcessingStatus.NEEDS_REVIEW
        self._session.commit()

    def get_all_completed(self) -> list[dict]:
        rows = (
            self._session.query(InvoiceTable)
            .filter(InvoiceTable.status == ProcessingStatus.COMPLETED)
            .all()
        )
        results = []
        for row in rows:
            results.append({
                "id": row.id,
                "source_file": row.source_file,
                "invoice_number": row.invoice_number,
                "invoice_date": str(row.invoice_date) if row.invoice_date else None,
                "vendor_name": row.vendor_name,
                "customer_name": row.customer_name,
                "total_amount": float(row.total_amount) if row.total_amount else None,
                "currency": row.currency,
                "status": row.status.value if row.status else None,
                "confidence": row.extraction_confidence,
                "line_item_count": len(row.line_items),
            })
        return results

    def get_pending_retries(self, max_retries: int = 3) -> list[InvoiceTable]:
        return (
            self._session.query(InvoiceTable)
            .filter(
                InvoiceTable.status == ProcessingStatus.FAILED,
                InvoiceTable.retry_count < max_retries,
            )
            .all()
        )

    def get_stats(self) -> dict:
        from sqlalchemy import func

        total = self._session.query(func.count(InvoiceTable.id)).scalar() or 0
        by_status = dict(
            self._session.query(InvoiceTable.status, func.count(InvoiceTable.id))
            .group_by(InvoiceTable.status)
            .all()
        )
        total_value = (
            self._session.query(func.sum(InvoiceTable.total_amount))
            .filter(InvoiceTable.status == ProcessingStatus.COMPLETED)
            .scalar()
        )
        avg_conf = (
            self._session.query(func.avg(InvoiceTable.extraction_confidence))
            .filter(InvoiceTable.status == ProcessingStatus.COMPLETED)
            .scalar()
        )
        return {
            "total_invoices": total,
            "by_status": {k.value if k else "unknown": v for k, v in by_status.items()},
            "total_value": float(total_value) if total_value else 0.0,
            "avg_confidence": round(float(avg_conf), 3) if avg_conf else 0.0,
        }

    def close(self) -> None:
        self._session.close()
