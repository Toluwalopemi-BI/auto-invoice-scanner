#!/usr/bin/env python3
"""Quick script to run the pipeline on the samples directory."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from invoice_scanner.config import get_settings
from invoice_scanner.processors.pipeline import InvoicePipeline
from invoice_scanner.storage.database import InvoiceRepository, init_db
from invoice_scanner.utils.logging import setup_logging


def main() -> None:
    setup_logging()

    samples_dir = Path(__file__).parent.parent / "samples" / "invoices"
    if not samples_dir.exists():
        print(f"Samples directory not found: {samples_dir}")
        print("Run 'python scripts/generate_samples.py' first.")
        sys.exit(1)

    settings = get_settings()
    settings.ensure_dirs()
    init_db()

    pipeline = InvoicePipeline()
    try:
        records = pipeline.process_directory(samples_dir)

        print("\n" + "=" * 70)
        print("  PROCESSING RESULTS")
        print("=" * 70)

        for r in records:
            status = r.status.value.upper()
            inv_num = r.data.invoice_number if r.data else "N/A"
            vendor = r.data.vendor_name if r.data else "N/A"
            total = f"${float(r.data.total_amount):,.2f}" if r.data and r.data.total_amount else "N/A"
            conf = f"{r.data.extraction_confidence:.0%}" if r.data else "N/A"
            print(f"  [{status:10s}] {r.source_file:45s} | {inv_num:15s} | {vendor:30s} | {total:>12s} | {conf}")

        print("=" * 70)
        stats = pipeline.get_stats()
        print(f"  Total: {stats['total_invoices']} | Value: ${stats['total_value']:,.2f} | Avg Confidence: {stats['avg_confidence']:.0%}")
        print("=" * 70 + "\n")

    finally:
        pipeline.close()


if __name__ == "__main__":
    main()
