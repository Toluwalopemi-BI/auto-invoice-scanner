from __future__ import annotations

import tempfile
from pathlib import Path

import pytest

from invoice_scanner.storage.database import Base, init_db


@pytest.fixture
def tmp_dir():
    with tempfile.TemporaryDirectory() as d:
        yield Path(d)


@pytest.fixture
def db_session():
    session_factory = init_db("sqlite:///:memory:")
    session = session_factory()
    yield session
    session.close()


@pytest.fixture
def sample_invoice_image():
    """Create a minimal invoice-like image for testing."""
    from PIL import Image, ImageDraw, ImageFont

    img = Image.new("RGB", (800, 600), "white")
    draw = ImageDraw.Draw(img)

    try:
        font = ImageFont.truetype("arial.ttf", 16)
    except OSError:
        font = ImageFont.load_default()

    lines = [
        "Test Company Inc.",
        "123 Business Street",
        "New York, NY 10001",
        "",
        "INVOICE",
        "",
        "Invoice Number: INV-2025001",
        "Invoice Date: 2025-03-15",
        "Due Date: 2025-04-14",
        "",
        "Bill To: Acme Corp",
        "",
        "Description          Qty    Price     Amount",
        "Widget A              10    $25.00    $250.00",
        "Widget B               5    $50.00    $250.00",
        "",
        "Subtotal: $500.00",
        "Tax (8.0%): $40.00",
        "Total Amount: $540.00",
    ]

    y = 30
    for line in lines:
        draw.text((40, y), line, fill="black", font=font)
        y += 22

    return img


@pytest.fixture
def sample_invoice_pdf(tmp_dir, sample_invoice_image):
    """Save a sample invoice as a temporary PDF."""
    pdf_path = tmp_dir / "test_invoice.pdf"
    sample_invoice_image.save(str(pdf_path), "PDF")
    return pdf_path


@pytest.fixture
def sample_invoice_png(tmp_dir, sample_invoice_image):
    """Save a sample invoice as a temporary PNG."""
    png_path = tmp_dir / "test_invoice.png"
    sample_invoice_image.save(str(png_path), "PNG")
    return png_path
