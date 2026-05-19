"""SharePoint polling watcher — monitors for new invoice files and triggers processing."""

from __future__ import annotations

import signal
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from apscheduler.schedulers.blocking import BlockingScheduler

from invoice_scanner.config import get_settings
from invoice_scanner.connectors.sharepoint import SharePointConnector
from invoice_scanner.processors.pipeline import InvoicePipeline
from invoice_scanner.storage.database import init_db
from invoice_scanner.utils.logging import get_logger

logger = get_logger(__name__)


class SharePointWatcher:
    """Polls a SharePoint document library on an interval and processes new invoices."""

    def __init__(self) -> None:
        self._settings = get_settings()
        self._connector = SharePointConnector()
        self._pipeline: InvoicePipeline | None = None
        self._scheduler = BlockingScheduler()
        self._last_check: str = datetime.now(timezone.utc).isoformat()
        self._running = False

    def _ensure_pipeline(self) -> InvoicePipeline:
        if self._pipeline is None:
            init_db()
            self._pipeline = InvoicePipeline()
        return self._pipeline

    def _poll_and_process(self) -> None:
        logger.info("watcher.polling", since=self._last_check)
        try:
            new_files = self._connector.list_files_since(self._last_check)
            if not new_files:
                logger.info("watcher.no_new_files")
                return

            logger.info("watcher.found_new_files", count=len(new_files))
            pipeline = self._ensure_pipeline()
            tmp_dir = tempfile.mkdtemp(prefix="invoice_watch_")

            for file_info in new_files:
                url = str(file_info["server_relative_url"])
                try:
                    local_path = self._connector.download_file(url, tmp_dir)
                    pipeline.process_file(local_path)
                except Exception:
                    logger.exception("watcher.file_error", file=url)

            self._last_check = datetime.now(timezone.utc).isoformat()
            logger.info("watcher.poll_complete", processed=len(new_files))

        except Exception:
            logger.exception("watcher.poll_error")

    def _initial_sync(self) -> None:
        logger.info("watcher.initial_sync")
        try:
            all_files = self._connector.list_invoice_files()
            if not all_files:
                logger.info("watcher.no_existing_files")
                return

            logger.info("watcher.syncing_existing", count=len(all_files))
            pipeline = self._ensure_pipeline()
            tmp_dir = tempfile.mkdtemp(prefix="invoice_sync_")

            for file_info in all_files:
                url = str(file_info["server_relative_url"])
                try:
                    local_path = self._connector.download_file(url, tmp_dir)
                    pipeline.process_file(local_path)
                except Exception:
                    logger.exception("watcher.sync_file_error", file=url)

            self._last_check = datetime.now(timezone.utc).isoformat()
            logger.info("watcher.initial_sync_complete")

        except Exception:
            logger.exception("watcher.initial_sync_error")

    def start(self, run_initial_sync: bool = True) -> None:
        logger.info(
            "watcher.starting",
            interval=self._settings.sharepoint_poll_interval_seconds,
        )

        self._connector.connect()

        if run_initial_sync:
            self._initial_sync()

        self._scheduler.add_job(
            self._poll_and_process,
            "interval",
            seconds=self._settings.sharepoint_poll_interval_seconds,
            id="sharepoint_poll",
            max_instances=1,
        )

        def _shutdown(signum: int, frame: object) -> None:
            logger.info("watcher.shutting_down", signal=signum)
            self._scheduler.shutdown(wait=False)
            if self._pipeline:
                self._pipeline.close()

        signal.signal(signal.SIGINT, _shutdown)
        signal.signal(signal.SIGTERM, _shutdown)

        self._running = True
        logger.info("watcher.running")
        self._scheduler.start()

    def stop(self) -> None:
        if self._running:
            self._scheduler.shutdown(wait=False)
            if self._pipeline:
                self._pipeline.close()
            self._running = False
            logger.info("watcher.stopped")
