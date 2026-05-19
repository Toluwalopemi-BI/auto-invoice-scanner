#!/usr/bin/env python3
"""Generate 10 diverse sample invoices in PDF and image formats for testing."""

from __future__ import annotations

import json
import random
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet

SAMPLES_DIR = Path(__file__).parent.parent / "samples" / "invoices"

VENDORS = [
    {
        "name": "Apex Technology Solutions",
        "address": "1200 Innovation Drive, Suite 400\nSan Jose, CA 95134",
        "email": "billing@apextech.com",
        "phone": "(408) 555-0142",
        "tax_id": "94-3821567",
    },
    {
        "name": "Summit Office Supplies Inc.",
        "address": "850 Commerce Blvd\nDallas, TX 75201",
        "email": "accounts@summitsupply.com",
        "phone": "(214) 555-0198",
        "tax_id": "75-1924683",
    },
    {
        "name": "Pacific Northwest Consulting",
        "address": "2300 Waterfront Place, Floor 12\nSeattle, WA 98101",
        "email": "invoices@pnwconsulting.com",
        "phone": "(206) 555-0167",
        "tax_id": "91-4527831",
    },
    {
        "name": "Greenfield Logistics Corp",
        "address": "4500 Distribution Way\nChicago, IL 60607",
        "email": "ar@greenfieldlogistics.com",
        "phone": "(312) 555-0234",
        "tax_id": "36-7291045",
    },
    {
        "name": "Atlas Digital Marketing",
        "address": "777 Broadway, 15th Floor\nNew York, NY 10003",
        "email": "finance@atlasdigital.com",
        "phone": "(212) 555-0389",
        "tax_id": "13-5847291",
    },
    {
        "name": "Redwood Construction Materials",
        "address": "9100 Industrial Park Road\nPortland, OR 97201",
        "email": "billing@redwoodcm.com",
        "phone": "(503) 555-0156",
        "tax_id": "93-6182740",
    },
    {
        "name": "Blue Harbor Marine Services",
        "address": "300 Harbor Drive, Unit B\nMiami, FL 33101",
        "email": "accounts@blueharbor.com",
        "phone": "(305) 555-0278",
        "tax_id": "59-3847261",
    },
    {
        "name": "Stellar Cloud Hosting",
        "address": "1600 Tech Center Drive\nAustin, TX 78701",
        "email": "billing@stellarcloud.io",
        "phone": "(512) 555-0191",
        "tax_id": "74-2918365",
    },
    {
        "name": "Continental Legal Associates",
        "address": "200 Justice Avenue, Suite 900\nWashington, DC 20001",
        "email": "billing@continentallegal.com",
        "phone": "(202) 555-0345",
        "tax_id": "52-8394716",
    },
    {
        "name": "Prairie Agricultural Co-op",
        "address": "5600 Farm Road 12\nDes Moines, IA 50309",
        "email": "accounts@prairiecoop.org",
        "phone": "(515) 555-0412",
        "tax_id": "42-7519384",
    },
]

CUSTOMERS = [
    {"name": "Acme Corporation", "address": "100 Main Street\nBoston, MA 02101"},
    {"name": "Global Dynamics Ltd", "address": "250 Market Street\nSan Francisco, CA 94105"},
    {"name": "Pinnacle Industries", "address": "800 Industrial Blvd\nDetroit, MI 48201"},
    {"name": "Vertex Solutions Group", "address": "1500 Executive Way\nAtlanta, GA 30301"},
    {"name": "Horizon Enterprises", "address": "3300 Sunset Blvd\nLos Angeles, CA 90028"},
]

LINE_ITEM_POOLS = [
    [
        ("Cloud Server Hosting - Standard Plan", 1, 299.99),
        ("SSL Certificate - 1 Year", 2, 79.99),
        ("Data Backup Service - Monthly", 1, 149.00),
        ("Technical Support - Premium Tier", 1, 199.00),
    ],
    [
        ("Copy Paper - Case (10 reams)", 5, 42.99),
        ("Ink Cartridge - Black XL", 3, 34.95),
        ("Desk Chair - Ergonomic Model", 2, 389.00),
        ("Filing Cabinet - 4 Drawer", 1, 229.00),
    ],
    [
        ("Strategic Planning Consultation", 40, 175.00),
        ("Market Research Report", 1, 2500.00),
        ("Brand Identity Workshop", 8, 225.00),
    ],
    [
        ("Freight Shipping - Domestic", 3, 450.00),
        ("Warehouse Storage - Monthly", 1, 1200.00),
        ("Packaging Materials", 100, 2.50),
        ("Insurance - Cargo", 1, 350.00),
    ],
    [
        ("SEO Optimization Package", 1, 1500.00),
        ("Social Media Management - Monthly", 1, 899.00),
        ("PPC Campaign Setup", 1, 750.00),
        ("Content Writing - Blog Posts", 10, 125.00),
    ],
    [
        ("Concrete Mix - 80lb Bags", 50, 7.49),
        ("Rebar #4 - 20ft Length", 25, 12.99),
        ("Plywood Sheets 4x8 - 3/4 inch", 20, 45.00),
        ("Lumber 2x4x8", 100, 5.89),
    ],
    [
        ("Hull Inspection & Report", 1, 2200.00),
        ("Engine Service - Diesel", 1, 1850.00),
        ("Marine Paint - Antifouling", 10, 89.99),
    ],
    [
        ("Dedicated Server - Enterprise", 1, 899.00),
        ("CDN Bandwidth - 10TB", 1, 299.00),
        ("DDoS Protection - Advanced", 1, 199.00),
        ("Managed Database - PostgreSQL", 2, 149.00),
    ],
    [
        ("Legal Consultation - Corporate", 15, 450.00),
        ("Contract Review & Drafting", 3, 1200.00),
        ("Regulatory Compliance Audit", 1, 5000.00),
    ],
    [
        ("Organic Wheat Seed - 50lb", 20, 34.99),
        ("Fertilizer - Nitrogen Blend", 10, 67.50),
        ("Irrigation Parts Kit", 2, 245.00),
        ("Herbicide - Selective", 5, 42.00),
    ],
]


def generate_invoice_data(index: int) -> dict:
    vendor = VENDORS[index]
    customer = random.choice(CUSTOMERS)
    items = LINE_ITEM_POOLS[index]

    base_date = date(2025, 1, 1) + timedelta(days=random.randint(0, 365))
    due_date = base_date + timedelta(days=random.choice([15, 30, 45, 60]))

    line_items = []
    subtotal = Decimal("0")
    for desc, qty, price in items:
        amount = Decimal(str(qty)) * Decimal(str(price))
        line_items.append({
            "description": desc,
            "quantity": qty,
            "unit_price": float(price),
            "amount": float(amount),
        })
        subtotal += amount

    tax_rate = Decimal(str(random.choice([0.0, 0.065, 0.075, 0.0825, 0.10])))
    tax_amount = (subtotal * tax_rate).quantize(Decimal("0.01"))
    total = subtotal + tax_amount

    inv_num = f"INV-{2025000 + index * 137:07d}"
    po_num = f"PO-{random.randint(10000, 99999)}" if random.random() > 0.3 else None
    payment_terms = random.choice(["Net 30", "Net 15", "Net 45", "Due on Receipt", "Net 60"])

    return {
        "invoice_number": inv_num,
        "invoice_date": base_date.isoformat(),
        "due_date": due_date.isoformat(),
        "po_number": po_num,
        "vendor": vendor,
        "customer": customer,
        "line_items": line_items,
        "subtotal": float(subtotal),
        "tax_rate": float(tax_rate),
        "tax_amount": float(tax_amount),
        "total": float(total),
        "currency": "USD",
        "payment_terms": payment_terms,
    }


def create_pdf_invoice(data: dict, output_path: Path) -> None:
    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=letter,
        rightMargin=0.75 * inch,
        leftMargin=0.75 * inch,
        topMargin=0.5 * inch,
        bottomMargin=0.5 * inch,
    )
    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "InvoiceTitle", parent=styles["Title"], fontSize=24, spaceAfter=6
    )
    heading_style = ParagraphStyle(
        "InvoiceHeading", parent=styles["Heading2"], fontSize=12, spaceAfter=4
    )
    normal = styles["Normal"]

    elements = []

    # Header
    vendor = data["vendor"]
    header_data = [
        [
            Paragraph(f"<b>{vendor['name']}</b>", title_style),
            Paragraph("<b>INVOICE</b>", ParagraphStyle("Right", parent=title_style, alignment=2)),
        ],
        [
            Paragraph(vendor["address"].replace("\n", "<br/>"), normal),
            "",
        ],
        [
            Paragraph(f"{vendor['email']}  |  {vendor['phone']}", normal),
            Paragraph(f"Tax ID: {vendor['tax_id']}", ParagraphStyle("R", parent=normal, alignment=2)),
        ],
    ]
    header_table = Table(header_data, colWidths=[4 * inch, 3 * inch])
    header_table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LINEBELOW", (0, -1), (-1, -1), 1, colors.HexColor("#333333")),
        ("BOTTOMPADDING", (0, -1), (-1, -1), 12),
    ]))
    elements.append(header_table)
    elements.append(Spacer(1, 12))

    # Invoice details
    customer = data["customer"]
    po_line = f"P.O. Number: {data['po_number']}" if data.get("po_number") else ""
    details_data = [
        [
            Paragraph("<b>Bill To:</b>", heading_style),
            Paragraph(f"<b>Invoice Number:</b> {data['invoice_number']}", normal),
        ],
        [
            Paragraph(f"{customer['name']}<br/>{customer['address'].replace(chr(10), '<br/>')}", normal),
            Paragraph(f"<b>Invoice Date:</b> {data['invoice_date']}", normal),
        ],
        [
            "",
            Paragraph(f"<b>Due Date:</b> {data['due_date']}", normal),
        ],
        [
            "",
            Paragraph(f"<b>Payment Terms:</b> {data['payment_terms']}", normal),
        ],
    ]
    if po_line:
        details_data.append(["", Paragraph(f"<b>{po_line}</b>", normal)])

    details_table = Table(details_data, colWidths=[4 * inch, 3 * inch])
    details_table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 2),
    ]))
    elements.append(details_table)
    elements.append(Spacer(1, 20))

    # Line items
    items_header = ["Description", "Qty", "Unit Price", "Amount"]
    items_data = [items_header]
    for item in data["line_items"]:
        items_data.append([
            item["description"],
            str(item["quantity"]),
            f"${item['unit_price']:,.2f}",
            f"${item['amount']:,.2f}",
        ])

    items_table = Table(items_data, colWidths=[3.5 * inch, 0.75 * inch, 1.25 * inch, 1.5 * inch])
    items_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2c3e50")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 10),
        ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cccccc")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8f9fa")]),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    elements.append(items_table)
    elements.append(Spacer(1, 12))

    # Totals
    totals_data = [
        ["", "", "Subtotal:", f"${data['subtotal']:,.2f}"],
    ]
    if data["tax_rate"] > 0:
        totals_data.append(["", "", f"Tax ({data['tax_rate']*100:.1f}%):", f"${data['tax_amount']:,.2f}"])
    totals_data.append(["", "", "Total Due:", f"${data['total']:,.2f}"])

    totals_table = Table(totals_data, colWidths=[3.5 * inch, 0.75 * inch, 1.25 * inch, 1.5 * inch])
    totals_table.setStyle(TableStyle([
        ("ALIGN", (2, 0), (-1, -1), "RIGHT"),
        ("FONTNAME", (2, -1), (-1, -1), "Helvetica-Bold"),
        ("LINEABOVE", (2, -1), (-1, -1), 1.5, colors.HexColor("#2c3e50")),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    elements.append(totals_table)
    elements.append(Spacer(1, 30))

    # Footer
    elements.append(Paragraph(
        f"<b>Payment Terms:</b> {data['payment_terms']}",
        normal,
    ))
    elements.append(Spacer(1, 8))
    elements.append(Paragraph(
        "Thank you for your business. Please remit payment by the due date.",
        ParagraphStyle("Footer", parent=normal, fontSize=9, textColor=colors.grey),
    ))

    doc.build(elements)


def create_image_invoice(data: dict, output_path: Path) -> None:
    width, height = 850, 1100
    img = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(img)

    try:
        font_large = ImageFont.truetype("arial.ttf", 28)
        font_heading = ImageFont.truetype("arialbd.ttf", 16)
        font_normal = ImageFont.truetype("arial.ttf", 13)
        font_small = ImageFont.truetype("arial.ttf", 11)
    except OSError:
        font_large = ImageFont.load_default()
        font_heading = font_large
        font_normal = font_large
        font_small = font_large

    vendor = data["vendor"]
    customer = data["customer"]
    y = 30

    draw.text((40, y), vendor["name"], fill="#2c3e50", font=font_large)
    draw.text((550, y + 5), "INVOICE", fill="#2c3e50", font=font_large)
    y += 40

    for line in vendor["address"].split("\n"):
        draw.text((40, y), line, fill="#555555", font=font_normal)
        y += 18
    draw.text((40, y), f"{vendor['email']}  |  {vendor['phone']}", fill="#555555", font=font_small)
    y += 15
    draw.text((40, y), f"Tax ID: {vendor['tax_id']}", fill="#555555", font=font_small)
    y += 25

    draw.line([(30, y), (820, y)], fill="#333333", width=2)
    y += 15

    draw.text((40, y), "Bill To:", fill="#333333", font=font_heading)
    draw.text((500, y), f"Invoice #: {data['invoice_number']}", fill="#333333", font=font_normal)
    y += 22
    draw.text((40, y), customer["name"], fill="#333333", font=font_normal)
    draw.text((500, y), f"Date: {data['invoice_date']}", fill="#333333", font=font_normal)
    y += 18
    for line in customer["address"].split("\n"):
        draw.text((40, y), line, fill="#555555", font=font_normal)
        y += 18
    draw.text((500, y - 18), f"Due Date: {data['due_date']}", fill="#333333", font=font_normal)
    draw.text((500, y), f"Terms: {data['payment_terms']}", fill="#333333", font=font_normal)
    if data.get("po_number"):
        y += 18
        draw.text((500, y), f"P.O.: {data['po_number']}", fill="#333333", font=font_normal)
    y += 30

    # Table header
    header_y = y
    draw.rectangle([(30, header_y), (820, header_y + 28)], fill="#2c3e50")
    draw.text((40, header_y + 6), "Description", fill="white", font=font_heading)
    draw.text((490, header_y + 6), "Qty", fill="white", font=font_heading)
    draw.text((570, header_y + 6), "Unit Price", fill="white", font=font_heading)
    draw.text((710, header_y + 6), "Amount", fill="white", font=font_heading)
    y = header_y + 32

    for i, item in enumerate(data["line_items"]):
        bg = "#f8f9fa" if i % 2 else "#ffffff"
        draw.rectangle([(30, y), (820, y + 24)], fill=bg)
        draw.text((40, y + 4), item["description"][:50], fill="#333333", font=font_normal)
        draw.text((500, y + 4), str(item["quantity"]), fill="#333333", font=font_normal)
        draw.text((580, y + 4), f"${item['unit_price']:,.2f}", fill="#333333", font=font_normal)
        draw.text((710, y + 4), f"${item['amount']:,.2f}", fill="#333333", font=font_normal)
        y += 26

    draw.line([(30, y), (820, y)], fill="#cccccc", width=1)
    y += 15

    draw.text((580, y), "Subtotal:", fill="#333333", font=font_normal)
    draw.text((710, y), f"${data['subtotal']:,.2f}", fill="#333333", font=font_normal)
    y += 22

    if data["tax_rate"] > 0:
        draw.text((580, y), f"Tax ({data['tax_rate']*100:.1f}%):", fill="#333333", font=font_normal)
        draw.text((710, y), f"${data['tax_amount']:,.2f}", fill="#333333", font=font_normal)
        y += 22

    draw.line([(580, y), (810, y)], fill="#2c3e50", width=2)
    y += 5
    draw.text((580, y), "Total Due:", fill="#2c3e50", font=font_heading)
    draw.text((710, y), f"${data['total']:,.2f}", fill="#2c3e50", font=font_heading)
    y += 40

    draw.text((40, y), f"Payment Terms: {data['payment_terms']}", fill="#333333", font=font_normal)
    y += 25
    draw.text(
        (40, y),
        "Thank you for your business. Please remit payment by the due date.",
        fill="#999999",
        font=font_small,
    )

    ext = output_path.suffix.lower()
    if ext == ".jpg" or ext == ".jpeg":
        img.save(str(output_path), "JPEG", quality=92)
    else:
        img.save(str(output_path), "PNG")


def main() -> None:
    SAMPLES_DIR.mkdir(parents=True, exist_ok=True)
    manifest: list[dict] = []

    random.seed(42)

    for i in range(10):
        data = generate_invoice_data(i)

        # Alternate between PDF and image formats
        if i < 4:
            filename = f"invoice_{i+1:02d}_{data['invoice_number']}.pdf"
            path = SAMPLES_DIR / filename
            create_pdf_invoice(data, path)
        elif i < 7:
            filename = f"invoice_{i+1:02d}_{data['invoice_number']}.png"
            path = SAMPLES_DIR / filename
            create_image_invoice(data, path)
        else:
            filename = f"invoice_{i+1:02d}_{data['invoice_number']}.jpg"
            path = SAMPLES_DIR / filename
            create_image_invoice(data, path)

        manifest.append({
            "file": filename,
            "expected": {
                "invoice_number": data["invoice_number"],
                "invoice_date": data["invoice_date"],
                "vendor_name": data["vendor"]["name"],
                "customer_name": data["customer"]["name"],
                "total_amount": data["total"],
                "subtotal": data["subtotal"],
                "tax_amount": data["tax_amount"],
                "line_item_count": len(data["line_items"]),
                "currency": "USD",
            },
        })
        print(f"  Created: {filename}")

    manifest_path = SAMPLES_DIR / "manifest.json"
    with open(manifest_path, "w") as f:
        json.dump(manifest, f, indent=2)
    print(f"\n  Manifest: {manifest_path}")
    print(f"  Total: {len(manifest)} sample invoices generated")


if __name__ == "__main__":
    main()
