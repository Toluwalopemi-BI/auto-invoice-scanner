from __future__ import annotations

from enum import Enum
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class ExtractionEngine(str, Enum):
    TESSERACT = "tesseract"
    AZURE = "azure"


class LogFormat(str, Enum):
    JSON = "json"
    CONSOLE = "console"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # Database
    database_url: str = "sqlite:///./data/invoices.db"

    # SharePoint
    sharepoint_site_url: str = ""
    sharepoint_client_id: str = ""
    sharepoint_client_secret: str = ""
    sharepoint_tenant_id: str = ""
    sharepoint_doc_library: str = "Shared Documents/Invoices"
    sharepoint_poll_interval_seconds: int = 300

    # Azure Document Intelligence
    azure_doc_intel_endpoint: str = ""
    azure_doc_intel_key: str = ""

    # Extraction
    extraction_engine: ExtractionEngine = ExtractionEngine.TESSERACT
    tesseract_cmd: str = "tesseract"
    confidence_threshold: float = Field(default=0.6, ge=0.0, le=1.0)

    # Logging
    log_level: str = "INFO"
    log_format: LogFormat = LogFormat.CONSOLE

    # Pipeline
    processed_dir: Path = Path("./data/processed")
    failed_dir: Path = Path("./data/failed")
    max_retries: int = 3

    def ensure_dirs(self) -> None:
        self.processed_dir.mkdir(parents=True, exist_ok=True)
        self.failed_dir.mkdir(parents=True, exist_ok=True)


_settings: Settings | None = None


def get_settings() -> Settings:
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings
