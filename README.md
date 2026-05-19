# Auto Invoice Scanner

Production-grade ETL pipeline that scans PDF and image invoices, extracts structured data via OCR, and loads results into a database — with SharePoint integration for continuous processing.

## Architecture

```
SharePoint Document Library
        │
        ▼
  ┌─────────────┐     ┌──────────────┐     ┌─────────────┐     ┌──────────┐
  │  Connector   │────▶│  Document     │────▶│  Extractor   │────▶│ Database │
  │ (SharePoint) │     │  Processor    │     │ (OCR+Parse)  │     │ (SQLAlch)│
  └─────────────┘     │ (PDF/Image)   │     │              │     └──────────┘
                      └──────────────┘     └──────────────┘
                                                │
                                    ┌───────────┴───────────┐
                                    │                       │
                              Tesseract+Regex       Azure Doc Intel
                              (open-source)          (premium)
```

## Quick Start

```bash
# Install
pip install -e ".[dev]"

# Initialize database
invoice-scanner init

# Generate sample invoices
python scripts/generate_samples.py

# Scan a file or directory
invoice-scanner scan samples/invoices/

# Watch SharePoint for new invoices
invoice-scanner watch

# View results
invoice-scanner list
invoice-scanner stats
```

## Configuration

Copy `.env.example` to `.env` and configure:

| Variable | Description |
|----------|-------------|
| `DATABASE_URL` | SQLite or PostgreSQL connection string |
| `SHAREPOINT_SITE_URL` | SharePoint Online site URL |
| `SHAREPOINT_CLIENT_ID` | Azure AD app client ID |
| `SHAREPOINT_CLIENT_SECRET` | Azure AD app client secret |
| `EXTRACTION_ENGINE` | `tesseract` (default) or `azure` |
| `CONFIDENCE_THRESHOLD` | Min field completeness (0.0-1.0) |

## Extraction Engines

- **Tesseract** (default): Open-source OCR with regex-based field parsing. Good for clean, typed invoices.
- **Azure Document Intelligence**: Premium pre-built invoice model with high accuracy. Requires Azure subscription.

## Docker

```bash
docker-compose up migrate   # run migrations
docker-compose up scanner   # start watching SharePoint
```

## Testing

```bash
pytest
```
