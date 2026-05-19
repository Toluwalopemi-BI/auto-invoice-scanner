"""Document processor: converts PDF and image files into PIL Images for extraction."""

from __future__ import annotations

import hashlib
from pathlib import Path

import fitz  # PyMuPDF
from PIL import Image

from invoice_scanner.utils.logging import get_logger

logger = get_logger(__name__)

SUPPORTED_IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".tiff", ".tif", ".bmp"}
DPI = 300


class DocumentProcessor:
    """Converts invoice files (PDF or image) into a list of PIL Images."""

    def process(self, file_path: Path) -> list[Image.Image]:
        ext = file_path.suffix.lower()
        if ext == ".pdf":
            return self._process_pdf(file_path)
        if ext in SUPPORTED_IMAGE_EXTS:
            return self._process_image(file_path)
        raise ValueError(f"Unsupported file type: {ext}")

    def _process_pdf(self, file_path: Path) -> list[Image.Image]:
        doc = fitz.open(str(file_path))
        images: list[Image.Image] = []
        try:
            for page_num in range(len(doc)):
                page = doc.load_page(page_num)
                zoom = DPI / 72
                mat = fitz.Matrix(zoom, zoom)
                pix = page.get_pixmap(matrix=mat)
                img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
                images.append(img)
                logger.debug("document.pdf_page", page=page_num + 1, size=f"{pix.width}x{pix.height}")
        finally:
            doc.close()
        logger.info("document.pdf_processed", file=file_path.name, pages=len(images))
        return images

    def _process_image(self, file_path: Path) -> list[Image.Image]:
        img = Image.open(file_path)
        if img.mode in ("RGBA", "P"):
            img = img.convert("RGB")
        logger.info("document.image_processed", file=file_path.name, size=f"{img.width}x{img.height}")
        return [img]

    @staticmethod
    def file_hash(file_path: Path) -> str:
        h = hashlib.sha256()
        with open(file_path, "rb") as f:
            for chunk in iter(lambda: f.read(8192), b""):
                h.update(chunk)
        return h.hexdigest()

    @staticmethod
    def file_type(file_path: Path) -> str:
        return file_path.suffix.lower().lstrip(".")
