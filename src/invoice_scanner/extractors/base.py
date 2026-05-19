from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path

from PIL import Image

from invoice_scanner.config import ExtractionEngine, get_settings
from invoice_scanner.models.invoice import InvoiceData
from invoice_scanner.utils.logging import get_logger

logger = get_logger(__name__)


class BaseExtractor(ABC):
    """Base class for invoice data extraction engines."""

    engine_name: str = "base"

    @abstractmethod
    def extract_from_images(self, images: list[Image.Image]) -> InvoiceData:
        ...

    def extract(self, images: list[Image.Image], source_path: str = "") -> InvoiceData:
        logger.info("extraction.start", engine=self.engine_name, source=source_path)
        try:
            result = self.extract_from_images(images)
            logger.info(
                "extraction.complete",
                engine=self.engine_name,
                confidence=result.extraction_confidence,
                completeness=result.field_completeness(),
            )
            return result
        except Exception:
            logger.exception("extraction.failed", engine=self.engine_name, source=source_path)
            raise


def create_extractor(engine: ExtractionEngine | None = None) -> BaseExtractor:
    if engine is None:
        engine = get_settings().extraction_engine

    if engine == ExtractionEngine.AZURE:
        from invoice_scanner.extractors.azure_doc_intel import AzureDocIntelExtractor
        return AzureDocIntelExtractor()

    from invoice_scanner.extractors.tesseract import TesseractExtractor
    return TesseractExtractor()
