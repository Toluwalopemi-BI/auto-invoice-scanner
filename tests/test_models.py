from datetime import date
from decimal import Decimal

from invoice_scanner.models.invoice import (
    InvoiceData,
    InvoiceLineItem,
    InvoiceRecord,
    ProcessingStatus,
)


class TestInvoiceData:
    def test_empty_invoice(self):
        data = InvoiceData()
        assert data.invoice_number is None
        assert data.total_amount is None
        assert data.line_items == []
        assert data.currency == "USD"

    def test_field_completeness_all_filled(self):
        data = InvoiceData(
            invoice_number="INV-001",
            invoice_date=date(2025, 1, 1),
            vendor_name="Test Vendor",
            total_amount=Decimal("100.00"),
        )
        assert data.field_completeness() == 1.0

    def test_field_completeness_partial(self):
        data = InvoiceData(invoice_number="INV-001", vendor_name="Test")
        assert data.field_completeness() == 0.5

    def test_field_completeness_empty(self):
        data = InvoiceData()
        assert data.field_completeness() == 0.0

    def test_line_items(self):
        item = InvoiceLineItem(
            description="Widget", quantity=Decimal("10"), unit_price=Decimal("25.00"), amount=Decimal("250.00")
        )
        data = InvoiceData(line_items=[item])
        assert len(data.line_items) == 1
        assert data.line_items[0].description == "Widget"


class TestInvoiceRecord:
    def test_default_status(self):
        record = InvoiceRecord(
            source_file="test.pdf",
            source_path="/tmp/test.pdf",
            file_hash="abc123",
            file_type="pdf",
        )
        assert record.status == ProcessingStatus.PENDING
        assert record.retry_count == 0
        assert record.error_message is None
