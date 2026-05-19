"""Tesseract OCR + regex-based invoice extraction engine."""

from __future__ import annotations

import pytesseract
from PIL import Image, ImageFilter

from invoice_scanner.config import get_settings
from invoice_scanner.extractors.base import BaseExtractor
from invoice_scanner.extractors.patterns import (
    AMOUNT_PATTERNS,
    EMAIL_PATTERN,
    INVOICE_NUMBER_PATTERNS,
    PAYMENT_TERMS_PATTERNS,
    PHONE_PATTERN,
    PO_PATTERNS,
    SUBTOTAL_PATTERNS,
    TAX_PATTERNS,
    TAX_RATE_PATTERNS,
    detect_currency,
    find_first_match,
    find_labeled_date,
    parse_amount,
)
from invoice_scanner.models.invoice import InvoiceData, InvoiceLineItem
from invoice_scanner.utils.logging import get_logger

logger = get_logger(__name__)


class TesseractExtractor(BaseExtractor):
    engine_name = "tesseract"

    def __init__(self) -> None:
        settings = get_settings()
        pytesseract.pytesseract.tesseract_cmd = settings.tesseract_cmd

    def _preprocess(self, img: Image.Image) -> Image.Image:
        gray = img.convert("L")
        sharp = gray.filter(ImageFilter.SHARPEN)
        threshold = 180
        return sharp.point(lambda p: 255 if p > threshold else 0)

    def _ocr(self, img: Image.Image) -> str:
        processed = self._preprocess(img)
        return pytesseract.image_to_string(processed, config="--psm 6")

    def _ocr_with_confidence(self, img: Image.Image) -> tuple[str, float]:
        processed = self._preprocess(img)
        data = pytesseract.image_to_data(processed, output_type=pytesseract.Output.DICT)
        confidences = [
            int(c) for c, text in zip(data["conf"], data["text"]) if int(c) > 0 and text.strip()
        ]
        avg_confidence = sum(confidences) / len(confidences) / 100.0 if confidences else 0.0
        text = pytesseract.image_to_string(processed, config="--psm 6")
        return text, avg_confidence

    def _extract_line_items(self, text: str) -> list[InvoiceLineItem]:
        import re

        items: list[InvoiceLineItem] = []
        line_pattern = re.compile(
            r"^(.+?)\s+"
            r"(\d+(?:\.\d+)?)\s+"
            r"\$?([\d,]+\.?\d*)\s+"
            r"\$?([\d,]+\.?\d*)\s*$",
            re.MULTILINE,
        )
        for m in line_pattern.finditer(text):
            desc = m.group(1).strip()
            if len(desc) < 3 or desc.lower() in ("item", "description", "qty", "quantity"):
                continue
            qty = parse_amount(m.group(2))
            unit = parse_amount(m.group(3))
            amt = parse_amount(m.group(4))
            items.append(InvoiceLineItem(description=desc, quantity=qty, unit_price=unit, amount=amt))
        return items

    def _extract_vendor_block(self, text: str) -> tuple[str | None, str | None]:
        lines = text.strip().split("\n")
        non_empty = [ln.strip() for ln in lines if ln.strip()]
        if not non_empty:
            return None, None
        vendor_name = non_empty[0] if non_empty else None
        address_lines = non_empty[1:4] if len(non_empty) > 1 else []
        vendor_address = ", ".join(address_lines) if address_lines else None
        return vendor_name, vendor_address

    def extract_from_images(self, images: list[Image.Image]) -> InvoiceData:
        all_text: list[str] = []
        total_confidence = 0.0

        for img in images:
            text, conf = self._ocr_with_confidence(img)
            all_text.append(text)
            total_confidence += conf

        avg_confidence = total_confidence / len(images) if images else 0.0
        full_text = "\n".join(all_text)

        invoice_number = find_first_match(full_text, INVOICE_NUMBER_PATTERNS)
        invoice_date = find_labeled_date(full_text, "invoice_date")
        due_date = find_labeled_date(full_text, "due_date")
        po_number = find_first_match(full_text, PO_PATTERNS)

        vendor_name, vendor_address = self._extract_vendor_block(full_text)

        email_match = EMAIL_PATTERN.search(full_text)
        phone_match = PHONE_PATTERN.search(full_text)

        total_raw = find_first_match(full_text, AMOUNT_PATTERNS)
        subtotal_raw = find_first_match(full_text, SUBTOTAL_PATTERNS)
        tax_raw = find_first_match(full_text, TAX_PATTERNS)
        tax_rate_raw = find_first_match(full_text, TAX_RATE_PATTERNS)
        payment_terms = find_first_match(full_text, PAYMENT_TERMS_PATTERNS)

        line_items = self._extract_line_items(full_text)
        currency = detect_currency(full_text)

        return InvoiceData(
            invoice_number=invoice_number,
            invoice_date=invoice_date,
            due_date=due_date,
            purchase_order=po_number,
            vendor_name=vendor_name,
            vendor_address=vendor_address,
            vendor_email=email_match.group(0) if email_match else None,
            vendor_phone=phone_match.group(0) if phone_match else None,
            line_items=line_items,
            subtotal=parse_amount(subtotal_raw) if subtotal_raw else None,
            tax_rate=parse_amount(tax_rate_raw) if tax_rate_raw else None,
            tax_amount=parse_amount(tax_raw) if tax_raw else None,
            total_amount=parse_amount(total_raw) if total_raw else None,
            amount_due=parse_amount(total_raw) if total_raw else None,
            currency=currency,
            payment_terms=payment_terms,
            raw_text=full_text,
            extraction_confidence=round(avg_confidence, 3),
        )
