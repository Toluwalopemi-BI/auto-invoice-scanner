import pytest
from pathlib import Path
from PIL import Image

from invoice_scanner.processors.document import DocumentProcessor


class TestDocumentProcessor:
    def setup_method(self):
        self.processor = DocumentProcessor()

    def test_process_png(self, sample_invoice_png):
        images = self.processor.process(sample_invoice_png)
        assert len(images) == 1
        assert isinstance(images[0], Image.Image)

    def test_process_pdf(self, sample_invoice_pdf):
        images = self.processor.process(sample_invoice_pdf)
        assert len(images) >= 1
        assert isinstance(images[0], Image.Image)

    def test_unsupported_type(self, tmp_dir):
        bad_file = tmp_dir / "test.docx"
        bad_file.write_text("not an invoice")
        with pytest.raises(ValueError, match="Unsupported file type"):
            self.processor.process(bad_file)

    def test_file_hash_deterministic(self, sample_invoice_png):
        hash1 = DocumentProcessor.file_hash(sample_invoice_png)
        hash2 = DocumentProcessor.file_hash(sample_invoice_png)
        assert hash1 == hash2
        assert len(hash1) == 64

    def test_file_type(self):
        assert DocumentProcessor.file_type(Path("invoice.pdf")) == "pdf"
        assert DocumentProcessor.file_type(Path("invoice.PNG")) == "png"
        assert DocumentProcessor.file_type(Path("invoice.jpg")) == "jpg"
