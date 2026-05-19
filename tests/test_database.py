from decimal import Decimal
from datetime import date

from invoice_scanner.models.invoice import InvoiceData, InvoiceLineItem, InvoiceRecord, ProcessingStatus
from invoice_scanner.storage.database import InvoiceRepository


class TestInvoiceRepository:
    def test_create_and_complete(self, db_session):
        repo = InvoiceRepository(db_session)

        record = InvoiceRecord(
            source_file="test.pdf",
            source_path="/tmp/test.pdf",
            file_hash="abc123def456",
            file_type="pdf",
            file_size_bytes=1024,
        )
        inv_id = repo.create_pending(record)
        assert inv_id is not None

        data = InvoiceData(
            invoice_number="INV-001",
            invoice_date=date(2025, 3, 15),
            vendor_name="Test Corp",
            total_amount=Decimal("500.00"),
            line_items=[
                InvoiceLineItem(description="Item A", quantity=Decimal("2"), unit_price=Decimal("100.00"), amount=Decimal("200.00")),
                InvoiceLineItem(description="Item B", quantity=Decimal("3"), unit_price=Decimal("100.00"), amount=Decimal("300.00")),
            ],
            extraction_confidence=0.95,
        )
        repo.mark_completed(inv_id, data, "tesseract")

        results = repo.get_all_completed()
        assert len(results) == 1
        assert results[0]["invoice_number"] == "INV-001"
        assert results[0]["vendor_name"] == "Test Corp"
        assert results[0]["line_item_count"] == 2

    def test_duplicate_detection(self, db_session):
        repo = InvoiceRepository(db_session)

        record = InvoiceRecord(
            source_file="test.pdf",
            source_path="/tmp/test.pdf",
            file_hash="unique_hash_123",
            file_type="pdf",
        )
        repo.create_pending(record)
        assert repo.file_already_processed("unique_hash_123") is True
        assert repo.file_already_processed("nonexistent") is False

    def test_mark_failed(self, db_session):
        repo = InvoiceRepository(db_session)

        record = InvoiceRecord(
            source_file="bad.pdf",
            source_path="/tmp/bad.pdf",
            file_hash="fail_hash_456",
            file_type="pdf",
        )
        inv_id = repo.create_pending(record)
        repo.mark_failed(inv_id, "OCR engine crashed")

        retries = repo.get_pending_retries(max_retries=3)
        assert len(retries) == 1
        assert retries[0].error_message == "OCR engine crashed"

    def test_stats(self, db_session):
        repo = InvoiceRepository(db_session)
        stats = repo.get_stats()
        assert stats["total_invoices"] == 0
        assert stats["total_value"] == 0.0
