"""SharePoint Online connector for downloading invoice documents."""

from __future__ import annotations

import tempfile
from pathlib import Path

from office365.runtime.auth.client_credential import ClientCredential
from office365.sharepoint.client_context import ClientContext
from office365.sharepoint.files.file import File as SPFile

from invoice_scanner.config import get_settings
from invoice_scanner.utils.logging import get_logger

logger = get_logger(__name__)

SUPPORTED_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg", ".tiff", ".tif", ".bmp"}


class SharePointConnector:
    """Connects to a SharePoint Online document library and manages file downloads."""

    def __init__(
        self,
        site_url: str | None = None,
        client_id: str | None = None,
        client_secret: str | None = None,
        tenant_id: str | None = None,
        doc_library: str | None = None,
    ) -> None:
        settings = get_settings()
        self._site_url = site_url or settings.sharepoint_site_url
        self._client_id = client_id or settings.sharepoint_client_id
        self._client_secret = client_secret or settings.sharepoint_client_secret
        self._tenant_id = tenant_id or settings.sharepoint_tenant_id
        self._doc_library = doc_library or settings.sharepoint_doc_library
        self._ctx: ClientContext | None = None

    def connect(self) -> None:
        if not self._site_url:
            raise ValueError("SharePoint site URL is not configured")

        credentials = ClientCredential(self._client_id, self._client_secret)
        self._ctx = ClientContext(self._site_url).with_credentials(credentials)
        web = self._ctx.web
        self._ctx.load(web)
        self._ctx.execute_query()
        logger.info("sharepoint.connected", site=self._site_url, web_title=web.properties.get("Title"))

    @property
    def ctx(self) -> ClientContext:
        if self._ctx is None:
            self.connect()
        assert self._ctx is not None
        return self._ctx

    def list_invoice_files(self) -> list[dict[str, object]]:
        folder = self.ctx.web.get_folder_by_server_relative_url(self._doc_library)
        files = folder.files
        self.ctx.load(files)
        self.ctx.execute_query()

        invoice_files: list[dict[str, object]] = []
        for f in files:
            name: str = f.properties.get("Name", "")
            ext = Path(name).suffix.lower()
            if ext in SUPPORTED_EXTENSIONS:
                invoice_files.append({
                    "name": name,
                    "server_relative_url": f.properties.get("ServerRelativeUrl", ""),
                    "size": f.properties.get("Length", 0),
                    "modified": f.properties.get("TimeLastModified", ""),
                    "unique_id": f.properties.get("UniqueId", ""),
                })

        logger.info("sharepoint.listed_files", count=len(invoice_files))
        return invoice_files

    def download_file(self, server_relative_url: str, dest_dir: str | None = None) -> Path:
        if dest_dir is None:
            dest_dir = tempfile.mkdtemp(prefix="invoice_")

        dest_path = Path(dest_dir)
        dest_path.mkdir(parents=True, exist_ok=True)

        file_name = Path(server_relative_url).name
        local_path = dest_path / file_name

        response = SPFile.open_binary(self.ctx, server_relative_url)
        with open(local_path, "wb") as fh:
            fh.write(response.content)

        logger.info("sharepoint.downloaded", file=file_name, size=len(response.content))
        return local_path

    def download_all_invoices(self, dest_dir: str) -> list[Path]:
        files = self.list_invoice_files()
        downloaded: list[Path] = []
        for file_info in files:
            url = str(file_info["server_relative_url"])
            try:
                path = self.download_file(url, dest_dir)
                downloaded.append(path)
            except Exception:
                logger.exception("sharepoint.download_failed", file=url)
        return downloaded

    def list_files_since(self, since_timestamp: str) -> list[dict[str, object]]:
        """List files modified after a given ISO timestamp for incremental polling."""
        all_files = self.list_invoice_files()
        return [
            f for f in all_files
            if str(f.get("modified", "")) > since_timestamp
        ]
