"""Azure AI Document Intelligence extraction engine (premium)."""

from __future__ import annotations

import io
from datetime import date
from decimal import Decimal

from PIL import Image

from invoice_scanner.config import get_settings
from invoice_scanner.extractors.base import BaseExtractor
from invoice_scanner.models.invoice import InvoiceData, InvoiceLineItem
from invoice_scanner.utils.logging import get_logger

logger = get_logger(__name__)


class AzureDocIntelExtractor(BaseExtractor):
    engine_name = "azure"

    def __init__(self) -> None:
        try:
            from azure.ai.documentintelligence import DocumentIntelligenceClient
            from azure.core.credentials import AzureKeyCredential
        except ImportError:
            raise ImportError(
                "azure-ai-documentintelligence is required. "
                "Install with: pip install 'auto-invoice-scanner[azure]'"
            )

        settings = get_settings()
        if not settings.azure_doc_intel_endpoint or not settings.azure_doc_intel_key:
            raise ValueError("AZURE_DOC_INTEL_ENDPOINT and AZURE_DOC_INTEL_KEY must be set")

        self._client = DocumentIntelligenceClient(
            endpoint=settings.azure_doc_intel_endpoint,
            credential=AzureKeyCredential(settings.azure_doc_intel_key),
        )

    def _images_to_pdf_bytes(self, images: list[Image.Image]) -> bytes:
        if not images:
            raise ValueError("No images provided")
        buf = io.BytesIO()
        rgb_images = [img.convert("RGB") for img in images]
        rgb_images[0].save(buf, format="PDF", save_all=True, append_images=rgb_images[1:])
        buf.seek(0)
        return buf.read()

    def _safe_decimal(self, value: object) -> Decimal | None:
        if value is None:
            return None
        try:
            return Decimal(str(value))
        except Exception:
            return None

    def _safe_date(self, value: object) -> date | None:
        if value is None:
            return None
        if isinstance(value, date):
            return value
        try:
            from dateutil import parser
            return parser.parse(str(value)).date()
        except Exception:
            return None

    def _safe_str(self, value: object) -> str | None:
        if value is None:
            return None
        s = str(value).strip()
        return s if s else None

    def extract_from_images(self, images: list[Image.Image]) -> InvoiceData:
        pdf_bytes = self._images_to_pdf_bytes(images)

        poller = self._client.begin_analyze_document(
            "prebuilt-invoice",
            analyze_request=pdf_bytes,
            content_type="application/pdf",
        )
        result = poller.result()

        if not result.documents:
            logger.warning("azure.no_documents_found")
            return InvoiceData(extraction_confidence=0.0)

        doc = result.documents[0]
        fields = doc.fields or {}

        line_items: list[InvoiceLineItem] = []
        items_field = fields.get("Items")
        if items_field and items_field.value:
            for item in items_field.value:
                item_fields = item.value or {}
                line_items.append(
                    InvoiceLineItem(
                        description=self._safe_str(
                            item_fields.get("Description", {}).get("value")
                        ) or "",
                        quantity=self._safe_decimal(
                            item_fields.get("Quantity", {}).get("value")
                        ),
                        unit_price=self._safe_decimal(
                            item_fields.get("UnitPrice", {}).get("value")
                        ),
                        amount=self._safe_decimal(
                            item_fields.get("Amount", {}).get("value")
                        ),
                    )
                )

        vendor_address_field = fields.get("VendorAddress")
        vendor_address = None
        if vendor_address_field:
            vendor_address = self._safe_str(vendor_address_field.content)

        customer_address_field = fields.get("CustomerAddress")
        customer_address = None
        if customer_address_field:
            customer_address = self._safe_str(customer_address_field.content)

        confidence = doc.confidence if doc.confidence else 0.0

        raw_text = ""
        if result.content:
            raw_text = result.content

        return InvoiceData(
            invoice_number=self._safe_str(fields.get("InvoiceId", {}).get("value")),
            invoice_date=self._safe_date(fields.get("InvoiceDate", {}).get("value")),
            due_date=self._safe_date(fields.get("DueDate", {}).get("value")),
            purchase_order=self._safe_str(fields.get("PurchaseOrder", {}).get("value")),
            vendor_name=self._safe_str(fields.get("VendorName", {}).get("value")),
            vendor_address=vendor_address,
            vendor_tax_id=self._safe_str(fields.get("VendorTaxId", {}).get("value")),
            customer_name=self._safe_str(fields.get("CustomerName", {}).get("value")),
            customer_address=customer_address,
            line_items=line_items,
            subtotal=self._safe_decimal(fields.get("SubTotal", {}).get("value")),
            tax_amount=self._safe_decimal(fields.get("TotalTax", {}).get("value")),
            total_amount=self._safe_decimal(fields.get("InvoiceTotal", {}).get("value")),
            amount_due=self._safe_decimal(fields.get("AmountDue", {}).get("value")),
            payment_terms=self._safe_str(fields.get("PaymentTerm", {}).get("value")),
            raw_text=raw_text,
            extraction_confidence=round(float(confidence), 3),
        )
