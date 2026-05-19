"""Regex patterns for extracting structured fields from raw invoice text."""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal, InvalidOperation

DATE_FORMATS = [
    r"\d{1,2}[/-]\d{1,2}[/-]\d{2,4}",
    r"\d{4}[/-]\d{1,2}[/-]\d{1,2}",
    r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\w*\.?\s+\d{1,2},?\s+\d{4}",
    r"\d{1,2}\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\w*\.?\s+\d{4}",
]

INVOICE_NUMBER_PATTERNS = [
    re.compile(r"(?:invoice\s*(?:#|no\.?|number)\s*[:\-]?\s*)([A-Z0-9\-]+)", re.IGNORECASE),
    re.compile(r"(?:inv\s*[#:\-]\s*)([A-Z0-9\-]+)", re.IGNORECASE),
    re.compile(r"(?:bill\s*(?:#|no\.?|number)\s*[:\-]?\s*)([A-Z0-9\-]+)", re.IGNORECASE),
]

PO_PATTERNS = [
    re.compile(
        r"(?:purchase\s*order|p\.?o\.?\s*(?:#|no\.?|number)?)\s*[:\-]?\s*([A-Z0-9\-]+)",
        re.IGNORECASE,
    ),
]

AMOUNT_PATTERNS = [
    re.compile(
        r"(?:total\s*(?:amount|due)?)\s*[:\-]?\s*\$?\s*([\d,]+\.?\d*)", re.IGNORECASE
    ),
    re.compile(r"(?:amount\s*due)\s*[:\-]?\s*\$?\s*([\d,]+\.?\d*)", re.IGNORECASE),
    re.compile(r"(?:balance\s*due)\s*[:\-]?\s*\$?\s*([\d,]+\.?\d*)", re.IGNORECASE),
    re.compile(r"(?:grand\s*total)\s*[:\-]?\s*\$?\s*([\d,]+\.?\d*)", re.IGNORECASE),
]

SUBTOTAL_PATTERNS = [
    re.compile(r"(?:sub\s*total)\s*[:\-]?\s*\$?\s*([\d,]+\.?\d*)", re.IGNORECASE),
]

TAX_PATTERNS = [
    re.compile(
        r"(?:(?:sales\s*)?tax|vat|gst)\s*[:\-]?\s*\$?\s*([\d,]+\.?\d*)", re.IGNORECASE
    ),
]

TAX_RATE_PATTERNS = [
    re.compile(r"(?:tax|vat|gst)\s*(?:rate)?\s*[:\-]?\s*([\d.]+)\s*%", re.IGNORECASE),
]

DATE_LABEL_PATTERNS = {
    "invoice_date": [
        re.compile(
            r"(?:invoice\s*date|date\s*of\s*invoice|date\s*issued)\s*[:\-]?\s*(.+)",
            re.IGNORECASE,
        ),
        re.compile(r"(?:date)\s*[:\-]\s*(.+)", re.IGNORECASE),
    ],
    "due_date": [
        re.compile(
            r"(?:due\s*date|payment\s*due|date\s*due)\s*[:\-]?\s*(.+)", re.IGNORECASE
        ),
    ],
}

CURRENCY_PATTERNS = [
    re.compile(r"\b(USD|EUR|GBP|CAD|AUD|JPY|CHF|CNY|INR)\b"),
    re.compile(r"(\$|€|£|¥)"),
]

CURRENCY_SYMBOL_MAP = {"$": "USD", "€": "EUR", "£": "GBP", "¥": "JPY"}

EMAIL_PATTERN = re.compile(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}")
PHONE_PATTERN = re.compile(
    r"(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}"
)

PAYMENT_TERMS_PATTERNS = [
    re.compile(r"(?:payment\s*terms?|terms?)\s*[:\-]?\s*(.+)", re.IGNORECASE),
    re.compile(r"(net\s*\d+)", re.IGNORECASE),
]


def parse_date(text: str) -> date | None:
    from dateutil import parser as dateutil_parser

    text = text.strip()
    try:
        return dateutil_parser.parse(text, fuzzy=True).date()
    except (ValueError, OverflowError):
        return None


def parse_amount(text: str) -> Decimal | None:
    cleaned = text.replace(",", "").replace("$", "").replace("€", "").replace("£", "").strip()
    try:
        return Decimal(cleaned)
    except (InvalidOperation, ValueError):
        return None


def find_first_match(text: str, patterns: list[re.Pattern[str]]) -> str | None:
    for pattern in patterns:
        m = pattern.search(text)
        if m:
            return m.group(1).strip()
    return None


def find_labeled_date(text: str, label: str) -> date | None:
    patterns = DATE_LABEL_PATTERNS.get(label, [])
    for pattern in patterns:
        m = pattern.search(text)
        if m:
            raw = m.group(1).strip()[:30]
            parsed = parse_date(raw)
            if parsed:
                return parsed
    return None


def detect_currency(text: str) -> str:
    for pattern in CURRENCY_PATTERNS:
        m = pattern.search(text)
        if m:
            symbol = m.group(1)
            return CURRENCY_SYMBOL_MAP.get(symbol, symbol)
    return "USD"
