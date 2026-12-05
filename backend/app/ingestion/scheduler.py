import logging
import threading
from datetime import datetime, timezone
from app.config import settings
from app.db.session import SessionLocal
from app.ingestion.argo_fetcher import fetch_recent_argo_dataset
from app.ingestion.qc_processor import extract_qc_records
from app.ingestion.loader import get_latest_profile_timestamp, upsert_argo_records

logger = logging.getLogger("floatchat.scheduler")


class ArgoSyncScheduler:
    """
    Runs periodic incremental real-time ARGO syncs in a daemon background thread
    without blocking FastAPI request handling.
    """

    def __init__(
        self,
        interval_seconds: int = 900,  # default: every 15 minutes
        lon_min: float = 50.0,
        lon_max: float = 100.0,
        lat_min: float = -10.0,
        lat_max: float = 25.0,
        strict_qc: bool = True,
    ):
        self.interval_seconds = interval_seconds
        self.lon_min = lon_min
        self.lon_max = lon_max
        self.lat_min = lat_min
        self.lat_max = lat_max
        self.strict_qc = strict_qc

        self._stop_event = threading.Event()
        self._lock = threading.Lock()
        self._thread: threading.Thread | None = None

        self.is_running: bool = False
        self.last_run_started_at: datetime | None = None
        self.last_run_completed_at: datetime | None = None
        self.last_status: str = "idle"
        self.last_error: str | None = None
        self.last_stats: dict = {"profiles_upserted": 0, "measurements_upserted": 0}

    def run_once(self) -> dict:
        """Execute a single incremental sync pass safely."""
        if not self._lock.acquire(blocking=False):
            logger.info("ARGO sync already in progress; skipping overlapping trigger.")
            return {"status": "skipped_in_progress", **self.last_stats}

        started = datetime.now(timezone.utc)
        self.last_run_started_at = started
        self.last_status = "running"
        self.last_error = None

        db = SessionLocal()
        try:
            since_ts = get_latest_profile_timestamp(db)
            ds = fetch_recent_argo_dataset(
                lon_min=self.lon_min,
                lon_max=self.lon_max,
                lat_min=self.lat_min,
                lat_max=self.lat_max,
                since_ts=since_ts,
            )
            records = extract_qc_records(ds, strict_qc=self.strict_qc)
            stats = upsert_argo_records(db, records)

            self.last_stats = stats
            self.last_status = "success"
            self.last_run_completed_at = datetime.now(timezone.utc)
            logger.info(
                "ARGO sync completed: %d profiles, %d measurements upserted",
                stats["profiles_upserted"],
                stats["measurements_upserted"],
            )
            return {"status": "success", **stats}
        except Exception as exc:
            db.rollback()
            self.last_status = "error"
            self.last_error = str(exc)
            self.last_run_completed_at = datetime.now(timezone.utc)
            logger.exception("ARGO sync failed: %s", exc)
            return {"status": "error", "error": str(exc)}
        finally:
            db.close()
            self._lock.release()

    def _loop(self) -> None:
        # Run an initial sync shortly after startup, then wait interval_seconds
        if not self._stop_event.wait(timeout=5):
            self.run_once()

        while not self._stop_event.wait(timeout=self.interval_seconds):
            self.run_once()

    def start(self) -> None:
        if self.is_running:
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._loop, name="argo-sync-scheduler", daemon=True)
        self._thread.start()
        self.is_running = True
        logger.info("ARGO sync scheduler started (interval=%ds).", self.interval_seconds)

    def stop(self) -> None:
        if not self.is_running:
            return
        self._stop_event.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=5)
        self.is_running = False
        logger.info("ARGO sync scheduler stopped.")

    def status_snapshot(self) -> dict:
        return {
            "is_running": self.is_running,
            "interval_seconds": self.interval_seconds,
            "last_status": self.last_status,
            "last_run_started_at": self.last_run_started_at.isoformat() if self.last_run_started_at else None,
            "last_run_completed_at": self.last_run_completed_at.isoformat() if self.last_run_completed_at else None,
            "last_stats": self.last_stats,
            "last_error": self.last_error,
            "argo_src": settings.argo_src,
        }


scheduler = ArgoSyncScheduler(interval_seconds=900)