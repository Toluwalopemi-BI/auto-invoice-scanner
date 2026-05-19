from invoice_scanner.extractors.patterns import (
    INVOICE_NUMBER_PATTERNS,
    AMOUNT_PATTERNS,
    detect_currency,
    find_first_match,
    find_labeled_date,
    parse_amount,
    parse_date,
)

from datetime import date
from decimal import Decimal


class TestParseDate:
    def test_iso_format(self):
        assert parse_date("2025-03-15") == date(2025, 3, 15)

    def test_us_format(self):
        assert parse_date("03/15/2025") == date(2025, 3, 15)

    def test_long_format(self):
        assert parse_date("March 15, 2025") == date(2025, 3, 15)

    def test_invalid(self):
        assert parse_date("not a date") is None


class TestParseAmount:
    def test_simple(self):
        assert parse_amount("100.00") == Decimal("100.00")

    def test_with_commas(self):
        assert parse_amount("1,234.56") == Decimal("1234.56")

    def test_with_dollar(self):
        assert parse_amount("$500.00") == Decimal("500.00")

    def test_invalid(self):
        assert parse_amount("N/A") is None


class TestFindFirstMatch:
    def test_invoice_number(self):
        text = "Invoice Number: INV-2025-001"
        result = find_first_match(text, INVOICE_NUMBER_PATTERNS)
        assert result == "INV-2025-001"

    def test_invoice_hash(self):
        text = "Invoice #: ABC123"
        result = find_first_match(text, INVOICE_NUMBER_PATTERNS)
        assert result == "ABC123"

    def test_total_amount(self):
        text = "Total Amount: $1,234.56"
        result = find_first_match(text, AMOUNT_PATTERNS)
        assert result == "1,234.56"

    def test_no_match(self):
        text = "Nothing relevant here"
        result = find_first_match(text, INVOICE_NUMBER_PATTERNS)
        assert result is None


class TestFindLabeledDate:
    def test_invoice_date(self):
        text = "Invoice Date: 2025-03-15\nDue Date: 2025-04-14"
        result = find_labeled_date(text, "invoice_date")
        assert result == date(2025, 3, 15)

    def test_due_date(self):
        text = "Invoice Date: 2025-03-15\nDue Date: 2025-04-14"
        result = find_labeled_date(text, "due_date")
        assert result == date(2025, 4, 14)


class TestDetectCurrency:
    def test_usd_symbol(self):
        assert detect_currency("Total: $100.00") == "USD"

    def test_eur_code(self):
        assert detect_currency("Total: 100.00 EUR") == "EUR"

    def test_gbp_symbol(self):
        assert detect_currency("Total: £100.00") == "GBP"

    def test_default(self):
        assert detect_currency("Total: 100.00") == "USD"
