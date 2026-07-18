import hashlib
import logging
import mimetypes
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from watchdog.events import FileSystemEvent, FileSystemEventHandler
from watchdog.observers import Observer

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.models.media_file import MediaFile
from app.services.app_settings import (
    FAILED_FOLDER_PATH_KEY,
    IMAGE_FOLDER_PATH_KEY,
    MEDIA_FOLDER_KEYS,
    POSTED_FOLDER_PATH_KEY,
    VIDEO_FOLDER_PATH_KEY,
    get_plain_setting,
)


logger = logging.getLogger(__name__)
LOCAL_USER_ID = 1
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
VIDEO_EXTENSIONS = {".mp4", ".mov"}
SUPPORTED_EXTENSIONS = IMAGE_EXTENSIONS | VIDEO_EXTENSIONS
# Statuses that must never be reverted or auto-removed by folder syncing.
PROTECTED_STATUSES = {"posted", "failed"}
# Large files copied over slow links can take a while to settle; the watchdog
# retries generously, while manual scans skip the wait entirely.
STABILITY_ATTEMPTS_WATCHDOG = 30
STABILITY_INTERVAL_SECONDS = 0.4


@dataclass
class ScanResult:
    scanned: int = 0
    added: int = 0
    duplicates: int = 0
    unsupported: int = 0
    removed: int = 0
    errors: list[str] = field(default_factory=list)


def get_media_folder_settings(db: Session) -> dict[str, str]:
    return {
        key: (get_plain_setting(db, key) or "")
        for key in MEDIA_FOLDER_KEYS
    }


def validate_media_folders(values: dict[str, str]) -> dict[str, str]:
    normalized: dict[str, str] = {}
    for key in MEDIA_FOLDER_KEYS:
        raw = values.get(key, "").strip()
        path = Path(raw).expanduser()
        if not path.exists():
            raise ValueError(f"{key} does not exist: {path}")
        if not path.is_dir():
            raise ValueError(f"{key} is not a folder: {path}")
        normalized[key] = str(path.resolve())
    if len(set(normalized.values())) != len(normalized):
        raise ValueError("Media folder paths must be different from each other.")
    return normalized


def hash_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _media_type(extension: str) -> str:
    return "image" if extension in IMAGE_EXTENSIONS else "video"


def _mime_type(path: Path, media_type: str) -> str:
    guessed, _ = mimetypes.guess_type(path.name)
    if guessed:
        return guessed
    return "image/jpeg" if media_type == "image" else "video/mp4"


def wait_until_stable(
    path: Path, attempts: int = STABILITY_ATTEMPTS_WATCHDOG
) -> bool:
    """Wait until the file size stops changing (file finished copying)."""
    previous_size = -1
    for _ in range(attempts):
        try:
            current_size = path.stat().st_size
        except OSError:
            return False
        if current_size == previous_size:
            return True
        previous_size = current_size
        time.sleep(STABILITY_INTERVAL_SECONDS)
    return False


def add_media_file(
    db: Session, path: Path, *, check_stability: bool = True
) -> str:
    resolved = path.resolve()
    extension = resolved.suffix.lower()
    if extension not in SUPPORTED_EXTENSIONS:
        return "unsupported"
    if not resolved.is_file():
        return "error"
    if check_stability and not wait_until_stable(resolved):
        logger.warning("Media file did not stabilize: %s", resolved)
        return "error"

    stat = resolved.stat()

    # Fast path: if this exact path is already tracked with the same size and
    # mtime, skip the expensive re-hash entirely (matters for large videos).
    tracked = db.scalar(
        select(MediaFile).where(MediaFile.storage_path == str(resolved))
    )
    if (
        tracked is not None
        and tracked.size_bytes == stat.st_size
        and tracked.source_mtime == int(stat.st_mtime)
        and tracked.file_hash
    ):
        return "duplicate"

    file_hash = hash_file(resolved)
    existing = db.scalar(
        select(MediaFile).where(MediaFile.file_hash == file_hash)
    )
    if existing is not None:
        if existing.storage_path != str(resolved):
            # Same content at a new location: the file was renamed or moved.
            # Keep the record but point it at the new path so posting later
            # never targets a dead path.
            if not Path(existing.storage_path).exists():
                existing.storage_path = str(resolved)
                existing.original_path = str(resolved)
                existing.filename = resolved.name
                existing.folder_name = resolved.parent.name
                existing.source_mtime = int(stat.st_mtime)
                db.commit()
                logger.info("Relinked moved media file: %s", resolved.name)
                return "added"
        else:
            existing.source_mtime = int(stat.st_mtime)
            db.commit()
        return "duplicate"

    media_type = _media_type(extension)
    if tracked is not None:
        # Same path, new content: refresh the record in place.
        tracked.original_path = str(resolved)
        tracked.filename = resolved.name
        tracked.media_type = media_type
        tracked.mime_type = _mime_type(resolved, media_type)
        tracked.size_bytes = stat.st_size
        tracked.source_mtime = int(stat.st_mtime)
        tracked.folder_name = resolved.parent.name
        tracked.file_hash = file_hash
        if tracked.status not in PROTECTED_STATUSES:
            tracked.status = "queued"
        db.commit()
        logger.info("Refreshed changed media file: %s", resolved.name)
        return "added"

    item = MediaFile(
        user_id=LOCAL_USER_ID,
        filename=resolved.name,
        storage_path=str(resolved),
        original_path=str(resolved),
        media_type=media_type,
        mime_type=_mime_type(resolved, media_type),
        size_bytes=stat.st_size,
        source_mtime=int(stat.st_mtime),
        folder_name=resolved.parent.name,
        file_hash=file_hash,
        status="queued",
    )
    db.add(item)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        return "duplicate"
    logger.info("Queued %s media file: %s", media_type, resolved.name)
    return "added"


def remove_missing_media(db: Session) -> int:
    """Mark queue entries whose source file no longer exists on disk.

    Entries that were already posted or failed are left untouched because
    their history matters even after the source file is archived.
    """
    removed = 0
    items = db.scalars(select(MediaFile)).all()
    for item in items:
        if item.status in PROTECTED_STATUSES:
            continue
        if item.status == "missing":
            continue
        if not Path(item.storage_path).exists():
            item.status = "missing"
            removed += 1
            logger.info("Marked missing media file: %s", item.filename)
    if removed:
        db.commit()
    return removed


def scan_media_folders(db: Session) -> ScanResult:
    settings = get_media_folder_settings(db)
    monitored = (
        (IMAGE_FOLDER_PATH_KEY, settings[IMAGE_FOLDER_PATH_KEY]),
        (VIDEO_FOLDER_PATH_KEY, settings[VIDEO_FOLDER_PATH_KEY]),
    )
    result = ScanResult()
    for key, raw_path in monitored:
        if not raw_path:
            result.errors.append(f"{key} is not configured.")
            continue
        folder = Path(raw_path)
        if not folder.exists() or not folder.is_dir():
            result.errors.append(f"{key} is missing: {folder}")
            continue
        for path in folder.rglob("*"):
            if not path.is_file():
                continue
            result.scanned += 1
            try:
                # Manual scans only see files that already exist on disk, so
                # the copy-in-progress stability wait is skipped for speed.
                outcome = add_media_file(db, path, check_stability=False)
            except OSError as exc:
                db.rollback()
                result.errors.append(f"{path.name}: {exc}")
                continue
            if outcome == "added":
                result.added += 1
            elif outcome == "duplicate":
                result.duplicates += 1
            elif outcome == "unsupported":
                result.unsupported += 1
            else:
                result.errors.append(f"Could not read {path}")
    result.removed = remove_missing_media(db)
    return result


class MediaEventHandler(FileSystemEventHandler):
    """Queues new files with true per-path debouncing.

    Repeated events for the same path cancel the previous timer, so a file
    that emits many events while being written is processed exactly once
    after it goes quiet.
    """

    def __init__(self) -> None:
        super().__init__()
        self._pending: dict[str, threading.Timer] = {}
        self._pending_lock = threading.Lock()

    def on_created(self, event: FileSystemEvent) -> None:
        self._queue_event(event)

    def on_modified(self, event: FileSystemEvent) -> None:
        self._queue_event(event)

    def on_moved(self, event: FileSystemEvent) -> None:
        self._queue_event(event, destination=True)

    def on_deleted(self, event: FileSystemEvent) -> None:
        if event.is_directory:
            return
        path = Path(event.src_path)
        if path.suffix.lower() not in SUPPORTED_EXTENSIONS:
            return
        delay = get_settings().media_watchdog_debounce_seconds
        timer = threading.Timer(delay, self._process_delete, args=(path,))
        timer.daemon = True
        timer.start()

    def _queue_event(
        self, event: FileSystemEvent, destination: bool = False
    ) -> None:
        if event.is_directory:
            return
        raw_path = event.dest_path if destination else event.src_path
        path = Path(raw_path)
        if path.suffix.lower() not in SUPPORTED_EXTENSIONS:
            return
        delay = get_settings().media_watchdog_debounce_seconds
        key = str(path)
        with self._pending_lock:
            existing = self._pending.pop(key, None)
            if existing is not None:
                existing.cancel()
            timer = threading.Timer(delay, self._process, args=(path, key))
            timer.daemon = True
            self._pending[key] = timer
            timer.start()

    def _process(self, path: Path, key: str) -> None:
        with self._pending_lock:
            self._pending.pop(key, None)
        with SessionLocal() as db:
            try:
                add_media_file(db, path)
            except Exception:
                db.rollback()
                logger.exception("Watchdog failed to queue media file: %s", path)

    @staticmethod
    def _process_delete(path: Path) -> None:
        if path.exists():
            return
        with SessionLocal() as db:
            try:
                item = db.scalar(
                    select(MediaFile).where(
                        MediaFile.storage_path == str(path.resolve())
                        if path.is_absolute()
                        else MediaFile.storage_path == str(path)
                    )
                )
                if item is None:
                    item = db.scalar(
                        select(MediaFile).where(
                            MediaFile.storage_path == str(path)
                        )
                    )
                if item is not None and item.status not in PROTECTED_STATUSES:
                    item.status = "missing"
                    db.commit()
                    logger.info("Marked deleted media file: %s", path.name)
            except Exception:
                db.rollback()
                logger.exception("Watchdog failed to mark deletion: %s", path)


class MediaWatchManager:
    def __init__(self) -> None:
        self._observer = None
        self._lock = threading.Lock()

    @property
    def running(self) -> bool:
        return bool(self._observer and self._observer.is_alive())

    def start(self) -> None:
        if not get_settings().media_watchdog_enabled:
            return
        with self._lock:
            self._stop_unlocked()
            with SessionLocal() as db:
                paths = get_media_folder_settings(db)
                from app.models.connected_page import ConnectedPage
                from sqlalchemy import select as _select

                page_folders = db.scalars(
                    _select(ConnectedPage.content_folder).where(
                        ConnectedPage.connection_status == "active",
                        ConnectedPage.content_folder.is_not(None),
                    )
                ).all()
            folders = {
                paths[IMAGE_FOLDER_PATH_KEY],
                paths[VIDEO_FOLDER_PATH_KEY],
                *[folder for folder in page_folders if folder],
            }
            valid = [
                Path(path)
                for path in folders
                if path and Path(path).exists() and Path(path).is_dir()
            ]
            if not valid:
                logger.info("Media watchdog idle: no valid folders configured")
                return
            observer = Observer()
            handler = MediaEventHandler()
            for folder in valid:
                observer.schedule(handler, str(folder), recursive=True)
            observer.start()
            self._observer = observer
            logger.info("Media watchdog monitoring %s folder(s)", len(valid))

    def reload(self) -> None:
        self.start()

    def stop(self) -> None:
        with self._lock:
            self._stop_unlocked()

    def _stop_unlocked(self) -> None:
        if self._observer:
            self._observer.stop()
            self._observer.join(timeout=5)
            self._observer = None


media_watch_manager = MediaWatchManager()
