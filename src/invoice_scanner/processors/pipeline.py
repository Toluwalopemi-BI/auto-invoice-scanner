"""ETL pipeline orchestrator: Extract → Transform → Load invoice data."""

from __future__ import annotations

import shutil
from datetime import datetime
from pathlib import Path

from tenacity import retry, stop_after_attempt, wait_exponential

from invoice_scanner.config import get_settings
from invoice_scanner.extractors.base import BaseExtractor, create_extractor
from invoice_scanner.models.invoice import InvoiceRecord, ProcessingStatus
from invoice_scanner.processors.document import DocumentProcessor
from invoice_scanner.storage.database import InvoiceRepository
from invoice_scanner.utils.logging import get_logger

logger = get_logger(__name__)


class InvoicePipeline:
    """Orchestrates the full extract → transform → load cycle for invoice documents."""

    def __init__(
        self,
        repo: InvoiceRepository | None = None,
        extractor: BaseExtractor | None = None,
    ) -> None:
        self._repo = repo or InvoiceRepository()
        self._extractor = extractor or create_extractor()
        self._doc_processor = DocumentProcessor()
        self._settings = get_settings()
        self._settings.ensure_dirs()

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=30),
        reraise=True,
    )
    def _extract_with_retry(self, file_path: Path) -> tuple:
        images = self._doc_processor.process(file_path)
        data = self._extractor.extract(images, source_path=str(file_path))
        return images, data

    def process_file(self, file_path: Path) -> InvoiceRecord:
        file_path = Path(file_path)
        if not file_path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")

        file_hash = DocumentProcessor.file_hash(file_path)

        if self._repo.file_already_processed(file_hash):
            logger.info("pipeline.skip_duplicate", file=file_path.name, hash=file_hash[:12])
            return InvoiceRecord(
                source_file=file_path.name,
                source_path=str(file_path),
                file_hash=file_hash,
                file_type=DocumentProcessor.file_type(file_path),
                status=ProcessingStatus.COMPLETED,
            )

        record = InvoiceRecord(
            source_file=file_path.name,
            source_path=str(file_path),
            file_hash=file_hash,
            file_type=DocumentProcessor.file_type(file_path),
            file_size_bytes=file_path.stat().st_size,
        )
        invoice_id = self._repo.create_pending(record)
        logger.info("pipeline.processing", file=file_path.name, id=invoice_id)

        try:
            _, data = self._extract_with_retry(file_path)

            if data.field_completeness() < self._settings.confidence_threshold:
                self._repo.mark_needs_review(invoice_id)
                record.status = ProcessingStatus.NEEDS_REVIEW
                logger.warning(
                    "pipeline.low_confidence",
                    file=file_path.name,
                    completeness=data.field_completeness(),
                )
            else:
                self._repo.mark_completed(invoice_id, data, self._extractor.engine_name)
                record.status = ProcessingStatus.COMPLETED
                record.data = data

            self._move_file(file_path, self._settings.processed_dir)
            logger.info(
                "pipeline.done",
                file=file_path.name,
                status=record.status.value,
                invoice_number=data.invoice_number,
                total=str(data.total_amount),
            )

        except Exception as exc:
            self._repo.mark_failed(invoice_id, str(exc))
            record.status = ProcessingStatus.FAILED
            record.error_message = str(exc)
            self._move_file(file_path, self._settings.failed_dir)
            logger.exception("pipeline.failed", file=file_path.name)

        return record

    def process_directory(self, directory: Path) -> list[InvoiceRecord]:
        directory = Path(directory)
        if not directory.is_dir():
            raise NotADirectoryError(f"Not a directory: {directory}")

        results: list[InvoiceRecord] = []
        supported = {".pdf", ".png", ".jpg", ".jpeg", ".tiff", ".tif", ".bmp"}

        files = sorted(
            f for f in directory.iterdir()
            if f.is_file() and f.suffix.lower() in supported
        )
        logger.info("pipeline.batch_start", directory=str(directory), file_count=len(files))

        for file_path in files:
            try:
                record = self.process_file(file_path)
                results.append(record)
            except Exception:
                logger.exception("pipeline.batch_file_error", file=file_path.name)

        completed = sum(1 for r in results if r.status == ProcessingStatus.COMPLETED)
        failed = sum(1 for r in results if r.status == ProcessingStatus.FAILED)
        review = sum(1 for r in results if r.status == ProcessingStatus.NEEDS_REVIEW)
        logger.info(
            "pipeline.batch_complete",
            total=len(results),
            completed=completed,
            failed=failed,
            needs_review=review,
        )
        return results

    def _move_file(self, src: Path, dest_dir: Path) -> None:
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest = dest_dir / src.name
        if dest.exists():
            stem = src.stem
            suffix = src.suffix
            timestamp = datetime.utcnow().strftime("%Y%m%d%H%M%S")
            dest = dest_dir / f"{stem}_{timestamp}{suffix}"
        try:
            shutil.move(str(src), str(dest))
        except Exception:
            logger.warning("pipeline.move_failed", src=str(src), dest=str(dest))

    def get_stats(self) -> dict:
        return self._repo.get_stats()

    def get_results_table(self) -> list[dict]:
        return self._repo.get_all_completed()

    def close(self) -> None:
        self._repo.close()
