from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from enum import Enum

from pydantic import BaseModel, Field


class ProcessingStatus(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    NEEDS_REVIEW = "needs_review"


class InvoiceLineItem(BaseModel):
    description: str = ""
    quantity: Decimal | None = None
    unit_price: Decimal | None = None
    amount: Decimal | None = None


class InvoiceData(BaseModel):
    """Structured data extracted from an invoice document."""

    invoice_number: str | None = None
    invoice_date: date | None = None
    due_date: date | None = None
    purchase_order: str | None = None

    vendor_name: str | None = None
    vendor_address: str | None = None
    vendor_tax_id: str | None = None
    vendor_email: str | None = None
    vendor_phone: str | None = None

    customer_name: str | None = None
    customer_address: str | None = None

    line_items: list[InvoiceLineItem] = Field(default_factory=list)

    subtotal: Decimal | None = None
    tax_rate: Decimal | None = None
    tax_amount: Decimal | None = None
    discount: Decimal | None = None
    total_amount: Decimal | None = None
    amount_due: Decimal | None = None
    currency: str = "USD"

    payment_terms: str | None = None
    bank_name: str | None = None
    bank_account: str | None = None
    bank_routing: str | None = None

    raw_text: str = ""
    extraction_confidence: float = 0.0

    def field_completeness(self) -> float:
        key_fields = [
            self.invoice_number,
            self.invoice_date,
            self.vendor_name,
            self.total_amount,
        ]
        filled = sum(1 for f in key_fields if f is not None)
        return filled / len(key_fields)


class InvoiceRecord(BaseModel):
    """Full record including metadata tracked by the pipeline."""

    id: int | None = None
    source_file: str
    source_path: str
    file_hash: str
    file_type: str
    file_size_bytes: int = 0

    status: ProcessingStatus = ProcessingStatus.PENDING
    error_message: str | None = None
    retry_count: int = 0

    data: InvoiceData | None = None
    extraction_engine: str = ""

    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    processed_at: datetime | None = None
