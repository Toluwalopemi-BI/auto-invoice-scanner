"""CLI entry point for the Auto Invoice Scanner."""

from __future__ import annotations

from pathlib import Path

import click
from tabulate import tabulate

from invoice_scanner.config import get_settings
from invoice_scanner.utils.logging import setup_logging


@click.group()
@click.version_option(package_name="auto-invoice-scanner")
def cli() -> None:
    """Auto Invoice Scanner — production-grade invoice ETL pipeline."""
    setup_logging()


@cli.command()
@click.argument("path", type=click.Path(exists=True, path_type=Path))
@click.option("--engine", type=click.Choice(["tesseract", "azure"]), default=None)
def scan(path: Path, engine: str | None) -> None:
    """Scan a single invoice file or a directory of invoices."""
    from invoice_scanner.config import ExtractionEngine
    from invoice_scanner.extractors.base import create_extractor
    from invoice_scanner.processors.pipeline import InvoicePipeline
    from invoice_scanner.storage.database import init_db

    init_db()

    extractor = None
    if engine:
        extractor = create_extractor(ExtractionEngine(engine))

    pipeline = InvoicePipeline(extractor=extractor)

    try:
        if path.is_file():
            record = pipeline.process_file(path)
            _print_record(record)
        elif path.is_dir():
            records = pipeline.process_directory(path)
            _print_summary(records)
        else:
            click.echo(f"Error: {path} is not a file or directory", err=True)
            raise SystemExit(1)
    finally:
        pipeline.close()


@cli.command()
@click.option("--no-initial-sync", is_flag=True, help="Skip processing existing files on startup")
def watch(no_initial_sync: bool) -> None:
    """Watch SharePoint for new invoices and process them continuously."""
    from invoice_scanner.scheduler.watcher import SharePointWatcher
    from invoice_scanner.storage.database import init_db

    settings = get_settings()
    if not settings.sharepoint_site_url:
        click.echo("Error: SHAREPOINT_SITE_URL must be configured in .env", err=True)
        raise SystemExit(1)

    init_db()
    watcher = SharePointWatcher()
    watcher.start(run_initial_sync=not no_initial_sync)


@cli.command()
def stats() -> None:
    """Show processing statistics."""
    from invoice_scanner.storage.database import InvoiceRepository, init_db

    init_db()
    repo = InvoiceRepository()

    try:
        s = repo.get_stats()
        click.echo("\n=== Invoice Processing Statistics ===\n")
        click.echo(f"  Total invoices:    {s['total_invoices']}")
        for status, count in s["by_status"].items():
            click.echo(f"    {status:15s}: {count}")
        click.echo(f"  Total value:       ${s['total_value']:,.2f}")
        click.echo(f"  Avg confidence:    {s['avg_confidence']:.1%}")
        click.echo()
    finally:
        repo.close()


@cli.command(name="list")
@click.option("--format", "fmt", type=click.Choice(["table", "csv"]), default="table")
def list_invoices(fmt: str) -> None:
    """List all processed invoices."""
    from invoice_scanner.storage.database import InvoiceRepository, init_db

    init_db()
    repo = InvoiceRepository()

    try:
        rows = repo.get_all_completed()
        if not rows:
            click.echo("No processed invoices found.")
            return

        if fmt == "csv":
            import csv
            import sys

            writer = csv.DictWriter(sys.stdout, fieldnames=rows[0].keys())
            writer.writeheader()
            writer.writerows(rows)
        else:
            click.echo(tabulate(rows, headers="keys", tablefmt="rounded_grid"))
    finally:
        repo.close()


@cli.command()
def init() -> None:
    """Initialize the database and create required directories."""
    from invoice_scanner.storage.database import init_db

    settings = get_settings()
    settings.ensure_dirs()
    init_db()
    click.echo("Database initialized and directories created.")
    click.echo(f"  Database:      {settings.database_url}")
    click.echo(f"  Processed dir: {settings.processed_dir}")
    click.echo(f"  Failed dir:    {settings.failed_dir}")


def _print_record(record) -> None:  # type: ignore[no-untyped-def]
    click.echo(f"\n{'='*50}")
    click.echo(f"  File:     {record.source_file}")
    click.echo(f"  Status:   {record.status.value}")
    if record.data:
        d = record.data
        click.echo(f"  Invoice#: {d.invoice_number or 'N/A'}")
        click.echo(f"  Date:     {d.invoice_date or 'N/A'}")
        click.echo(f"  Vendor:   {d.vendor_name or 'N/A'}")
        click.echo(f"  Total:    {d.currency} {d.total_amount or 'N/A'}")
        click.echo(f"  Items:    {len(d.line_items)}")
        click.echo(f"  Conf:     {d.extraction_confidence:.1%}")
    if record.error_message:
        click.echo(f"  Error:    {record.error_message}")
    click.echo(f"{'='*50}\n")


def _print_summary(records) -> None:  # type: ignore[no-untyped-def]
    from invoice_scanner.models.invoice import ProcessingStatus

    total = len(records)
    completed = sum(1 for r in records if r.status == ProcessingStatus.COMPLETED)
    failed = sum(1 for r in records if r.status == ProcessingStatus.FAILED)
    review = sum(1 for r in records if r.status == ProcessingStatus.NEEDS_REVIEW)

    click.echo(f"\n{'='*50}")
    click.echo(f"  Batch Processing Complete")
    click.echo(f"  Total:        {total}")
    click.echo(f"  Completed:    {completed}")
    click.echo(f"  Failed:       {failed}")
    click.echo(f"  Needs Review: {review}")
    click.echo(f"{'='*50}\n")


if __name__ == "__main__":
    cli()
