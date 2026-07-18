"""AutoPilot: turns a folder of media into Facebook-scheduled posts.

The key design decision: posts are scheduled ON FACEBOOK'S SERVERS using
scheduled_publish_time. The app pushes every planned post to Facebook as
soon as it can; after that, publishing happens even when this computer is
completely offline. The local machine only needs to be on long enough to
upload the batch.

Facebook constraints honoured here:
- scheduled_publish_time must be at least ~10 minutes in the future
- and at most ~30 days in the future (later slots wait locally until
  they fall inside the window, then get pushed on a later run)
"""

import asyncio
import json
import logging
import shutil
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.security import SecurityConfigurationError, decrypt_secret
from app.db.session import SessionLocal
from app.models.caption import Caption
from app.models.connected_page import ConnectedPage
from app.models.media_file import MediaFile
from app.models.post_history import PostHistory
from app.models.schedule import Schedule
from app.schemas.caption import CaptionGenerateRequest
from app.services.app_settings import (
    DEFAULT_CAPTION_LANGUAGE_KEY,
    DEFAULT_CAPTION_TONE_KEY,
    DEFAULT_HASHTAG_COUNT_KEY,
    FAILED_FOLDER_PATH_KEY,
    POSTED_FOLDER_PATH_KEY,
    get_gemini_api_key,
    get_meta_credentials,
    get_plain_setting,
    set_setting,
)
from app.services.gemini import GeminiServiceError, generate_caption
from app.services.media import scan_media_folders
from app.services.meta import MetaApiError, MetaClient


logger = logging.getLogger(__name__)
LOCAL_USER_ID = 1

AUTOPILOT_ENABLED_KEY = "autopilot_enabled"
AUTOPILOT_TIMES_KEY = "autopilot_posting_times"
AUTOPILOT_PAGE_KEY = "autopilot_default_page_id"
AUTOPILOT_AUTO_CAPTION_KEY = "autopilot_auto_caption"

DEFAULT_POSTING_TIMES = "10:00,14:00,18:00"
# Facebook requires scheduled_publish_time to be >=10 minutes ahead;
# a small buffer avoids clock-skew rejections.
MIN_LEAD = timedelta(minutes=12)
MAX_LEAD = timedelta(days=30)
SCHEDULABLE_MEDIA_STATUSES = ("queued", "ready")
MAX_PUSH_RETRIES = 3


@dataclass
class AutopilotSettings:
    enabled: bool = False
    posting_times: list[str] = field(default_factory=lambda: ["10:00", "14:00", "18:00"])
    default_page_id: str = ""
    auto_caption: bool = True


@dataclass
class AutopilotRunResult:
    scanned_added: int = 0
    captions_generated: int = 0
    planned: int = 0
    pushed: int = 0
    failed: int = 0
    skipped: int = 0
    errors: list[str] = field(default_factory=list)


def _parse_times(raw: str) -> list[str]:
    values = []
    for chunk in raw.split(","):
        chunk = chunk.strip()
        if not chunk:
            continue
        hours, _, minutes = chunk.partition(":")
        values.append(f"{int(hours):02d}:{int(minutes):02d}")
    return sorted(set(values)) or ["10:00"]


def get_autopilot_settings(db: Session) -> AutopilotSettings:
    return AutopilotSettings(
        enabled=(get_plain_setting(db, AUTOPILOT_ENABLED_KEY) or "false") == "true",
        posting_times=_parse_times(
            get_plain_setting(db, AUTOPILOT_TIMES_KEY) or DEFAULT_POSTING_TIMES
        ),
        default_page_id=get_plain_setting(db, AUTOPILOT_PAGE_KEY) or "",
        auto_caption=(
            get_plain_setting(db, AUTOPILOT_AUTO_CAPTION_KEY) or "true"
        ) == "true",
    )


def save_autopilot_settings(db: Session, values: AutopilotSettings) -> None:
    set_setting(
        db,
        AUTOPILOT_ENABLED_KEY,
        "true" if values.enabled else "false",
        description="AutoPilot on/off",
    )
    set_setting(
        db,
        AUTOPILOT_TIMES_KEY,
        ",".join(values.posting_times),
        description="AutoPilot daily posting times",
    )
    set_setting(
        db,
        AUTOPILOT_PAGE_KEY,
        values.default_page_id,
        description="AutoPilot default Facebook Page",
    )
    set_setting(
        db,
        AUTOPILOT_AUTO_CAPTION_KEY,
        "true" if values.auto_caption else "false",
        description="AutoPilot automatic captions",
    )
    db.commit()


def _taken_slots(db: Session, page_db_id: int) -> set[datetime]:
    rows = db.scalars(
        select(Schedule.scheduled_for).where(
            Schedule.status.in_(("planned", "pushed")),
            Schedule.page_id == page_db_id,
        )
    ).all()
    normalized = set()
    for value in rows:
        if value.tzinfo is None:
            value = value.replace(tzinfo=datetime.now().astimezone().tzinfo)
        normalized.add(value)
    return normalized


def next_slots(
    posting_times: list[str],
    count: int,
    taken: set[datetime],
    now: datetime | None = None,
) -> list[datetime]:
    """Yield the next free local-time slots from the daily posting times."""
    now = now or datetime.now().astimezone()
    earliest = now + MIN_LEAD
    slots: list[datetime] = []
    day = now.date()
    for _ in range(120):  # scan up to ~4 months of days
        for value in posting_times:
            hours, _, minutes = value.partition(":")
            candidate = datetime(
                day.year, day.month, day.day, int(hours), int(minutes)
            ).astimezone()
            if candidate < earliest or candidate in taken:
                continue
            slots.append(candidate)
            taken.add(candidate)
            if len(slots) == count:
                return slots
        day = day + timedelta(days=1)
    return slots


async def _auto_caption(db: Session, media: MediaFile) -> bool:
    language = get_plain_setting(db, DEFAULT_CAPTION_LANGUAGE_KEY) or "English"
    tone = get_plain_setting(db, DEFAULT_CAPTION_TONE_KEY) or "Professional"
    # A Page's own language/tone wins over the global defaults, so each of
    # your Pages can speak its own language.
    if media.assigned_page is not None:
        language = media.assigned_page.caption_language or language
        tone = media.assigned_page.caption_tone or tone
    hashtag_count = int(get_plain_setting(db, DEFAULT_HASHTAG_COUNT_KEY) or "5")
    request = CaptionGenerateRequest(
        language=language, tone=tone, hashtag_count=hashtag_count
    )
    try:
        result = await generate_caption(media, request, get_gemini_api_key(db))
    except GeminiServiceError as exc:
        logger.warning("AutoPilot caption failed for %s: %s", media.filename, exc)
        return False
    content = (
        f"{result.payload.medium_caption}\n\n"
        f"{result.payload.cta}\n\n"
        f"{' '.join(result.payload.hashtags)}"
    )
    caption = Caption(
        user_id=LOCAL_USER_ID,
        media_id=media.id,
        title=f"Caption for {media.filename}",
        content=content,
        language=request.language,
        tone=request.tone,
        short_caption=result.payload.short_caption,
        medium_caption=result.payload.medium_caption,
        long_caption=result.payload.long_caption,
        variations_json=json.dumps(result.payload.variations, ensure_ascii=False),
        hashtags_json=json.dumps(result.payload.hashtags, ensure_ascii=False),
        cta=result.payload.cta,
        detected_category=result.payload.detected_category,
        prompt_tokens=result.prompt_tokens,
        output_tokens=result.output_tokens,
        total_tokens=result.total_tokens,
        estimated_cost_usd=result.estimated_cost_usd,
        model_name=result.model_name,
        provider=result.provider,
        source="ai",
    )
    db.add(caption)
    db.commit()
    return True


def _resolve_page(db: Session, settings: AutopilotSettings) -> ConnectedPage | None:
    query = select(ConnectedPage).where(
        ConnectedPage.connection_status == "active",
        ConnectedPage.posting_enabled.is_(True),
    )
    if settings.default_page_id:
        query = query.where(ConnectedPage.meta_page_id == settings.default_page_id)
    return db.scalar(query.order_by(ConnectedPage.id))


def page_posting_times(page: ConnectedPage, fallback: list[str]) -> list[str]:
    if page.posting_times:
        return _parse_times(page.posting_times)
    return fallback


def assign_media_to_pages(db: Session) -> int:
    """Route unassigned media to Pages by their per-page content folders.

    A file living under a Page's content_folder belongs to that Page. This
    is what makes 'one folder per Page' work: content/page-a/photo.jpg is
    posted to Page A, content/page-b/photo.jpg to Page B — never both.
    """
    pages = db.scalars(
        select(ConnectedPage).where(
            ConnectedPage.connection_status == "active",
            ConnectedPage.content_folder.is_not(None),
        )
    ).all()
    routes = []
    for page in pages:
        folder = (page.content_folder or "").strip()
        if folder:
            routes.append((str(Path(folder).resolve()), page))
    if not routes:
        return 0

    assigned = 0
    unrouted = db.scalars(
        select(MediaFile).where(
            MediaFile.status.in_(SCHEDULABLE_MEDIA_STATUSES),
            MediaFile.assigned_page_id.is_(None),
        )
    ).all()
    for media in unrouted:
        media_path = str(Path(media.storage_path).resolve())
        for folder, page in routes:
            if media_path.startswith(folder + "/") or media_path.startswith(
                folder + "\\"
            ):
                media.assigned_page = page
                assigned += 1
                break
    if assigned:
        db.commit()
    return assigned


def scan_page_folders(db: Session) -> tuple[int, list[str]]:
    """Scan each Page's own content folder for new media."""
    from app.services.media import add_media_file

    errors: list[str] = []
    added = 0
    pages = db.scalars(
        select(ConnectedPage).where(
            ConnectedPage.connection_status == "active",
            ConnectedPage.content_folder.is_not(None),
        )
    ).all()
    for page in pages:
        folder = Path((page.content_folder or "").strip())
        if not folder.name:
            continue
        if not folder.is_dir():
            errors.append(f"{page.page_name}: content folder missing: {folder}")
            continue
        for path in folder.rglob("*"):
            if not path.is_file():
                continue
            try:
                if add_media_file(db, path, check_stability=False) == "added":
                    added += 1
            except OSError as exc:
                db.rollback()
                errors.append(f"{path.name}: {exc}")
    return added, errors


def plan_schedules(db: Session, settings: AutopilotSettings) -> tuple[int, list[str]]:
    """Assign a future slot to every unscheduled queue item, per Page."""
    errors: list[str] = []
    default_page = _resolve_page(db, settings)
    scheduled_media_ids = set(
        db.scalars(
            select(Schedule.media_file_id).where(
                Schedule.status.in_(("planned", "pushed"))
            )
        ).all()
    )
    pending = [
        media
        for media in db.scalars(
            select(MediaFile)
            .options(joinedload(MediaFile.caption), joinedload(MediaFile.assigned_page))
            .where(MediaFile.status.in_(SCHEDULABLE_MEDIA_STATUSES))
            .order_by(MediaFile.created_at, MediaFile.id)
        ).unique()
        if media.id not in scheduled_media_ids
    ]
    if not pending:
        return 0, errors

    # Group by destination Page so every Page gets its own timeline.
    by_page: dict[int, tuple[ConnectedPage, list[MediaFile]]] = {}
    for media in pending:
        page = media.assigned_page or default_page
        if page is None or page.connection_status != "active":
            errors.append(
                f"{media.filename}: no active Facebook Page assigned or set as default."
            )
            continue
        if not page.posting_enabled:
            errors.append(f"{media.filename}: posting is disabled for {page.page_name}.")
            continue
        by_page.setdefault(page.id, (page, []))[1].append(media)

    planned = 0
    for page, media_list in by_page.values():
        times = page_posting_times(page, settings.posting_times)
        taken = _taken_slots(db, page.id)
        slots = next_slots(times, len(media_list), taken)
        for media, slot in zip(media_list, slots):
            db.add(
                Schedule(
                    user_id=LOCAL_USER_ID,
                    page_id=page.id,
                    media_file_id=media.id,
                    caption_id=media.caption.id if media.caption else None,
                    scheduled_for=slot,
                    status="planned",
                    post_type=media.media_type,
                )
            )
            media.status = "scheduled"
            planned += 1
    db.commit()
    return planned, errors


def _move_to_folder(db: Session, media: MediaFile, folder_key: str) -> None:
    target_raw = get_plain_setting(db, folder_key)
    if not target_raw:
        return
    target_dir = Path(target_raw)
    if not target_dir.is_dir():
        return
    source = Path(media.storage_path)
    if not source.is_file():
        return
    destination = target_dir / source.name
    counter = 1
    while destination.exists():
        destination = target_dir / f"{source.stem}_{counter}{source.suffix}"
        counter += 1
    try:
        shutil.move(str(source), str(destination))
        media.storage_path = str(destination)
        media.folder_name = destination.parent.name
    except OSError as exc:
        logger.warning("Could not move %s: %s", source.name, exc)


async def dispatch_planned(
    db: Session, client: MetaClient | None = None
) -> tuple[int, int, int, list[str]]:
    """Push every planned schedule inside Facebook's 30-day window.

    Returns (pushed, failed, waiting, errors). "Waiting" schedules are
    beyond the 30-day window and will be pushed automatically on a later
    run once they fall inside it.
    """
    errors: list[str] = []
    pushed = failed = waiting = 0
    now = datetime.now().astimezone()

    planned = db.scalars(
        select(Schedule)
        .options(
            joinedload(Schedule.media_file).joinedload(MediaFile.caption),
            joinedload(Schedule.page),
        )
        .where(Schedule.status == "planned")
        .order_by(Schedule.scheduled_for)
    ).unique().all()
    if not planned:
        return 0, 0, 0, errors

    if client is None:
        app_id, app_secret = get_meta_credentials(db)
        if not app_id or not app_secret:
            return 0, 0, len(planned), ["Meta credentials are not configured."]
        client = MetaClient(app_id, app_secret)

    for item in planned:
        media = item.media_file
        page = item.page
        slot = item.scheduled_for
        if slot.tzinfo is None:
            slot = slot.replace(tzinfo=now.tzinfo)

        if slot - now > MAX_LEAD:
            waiting += 1
            continue  # Facebook only accepts up to ~30 days ahead.

        if media is None or not Path(media.storage_path).is_file():
            item.status = "failed"
            item.notes = "Source file is missing on disk."
            if media is not None:
                media.status = "failed"
            failed += 1
            errors.append(f"Schedule #{item.id}: source file missing.")
            db.commit()
            continue

        if not page.page_access_token_encrypted:
            item.status = "failed"
            item.notes = "Page token missing. Reconnect the Page."
            media.status = "failed"
            failed += 1
            errors.append(f"{media.filename}: Page token missing.")
            db.commit()
            continue

        publish_time = slot
        if publish_time - now < MIN_LEAD:
            publish_time = now + MIN_LEAD  # too close: bump just past the minimum

        caption_text = media.caption.content if media.caption else media.filename
        try:
            page_token = decrypt_secret(page.page_access_token_encrypted)
            unix_time = int(publish_time.timestamp())
            if media.media_type == "video":
                response = await client.create_scheduled_video_post(
                    page.meta_page_id,
                    page_token,
                    media.storage_path,
                    caption_text,
                    scheduled_publish_time=unix_time,
                )
            else:
                response = await client.create_scheduled_photo_post(
                    page.meta_page_id,
                    page_token,
                    media.storage_path,
                    caption_text,
                    scheduled_publish_time=unix_time,
                )
        except (MetaApiError, SecurityConfigurationError) as exc:
            item.retry_count = (item.retry_count or 0) + 1
            if item.retry_count < MAX_PUSH_RETRIES:
                # Keep it planned; the next cycle tries again automatically.
                item.notes = (
                    f"Attempt {item.retry_count}/{MAX_PUSH_RETRIES} failed: {exc}"
                )
                waiting += 1
                errors.append(
                    f"{media.filename}: attempt {item.retry_count} failed, will retry."
                )
                db.commit()
                continue
            item.status = "failed"
            item.notes = str(exc)
            media.status = "failed"
            _move_to_folder(db, media, FAILED_FOLDER_PATH_KEY)
            db.add(
                PostHistory(
                    schedule_id=item.id,
                    page_id=page.id,
                    status="failed",
                    error_message=str(exc),
                )
            )
            failed += 1
            errors.append(f"{media.filename}: {exc}")
            db.commit()
            continue

        meta_post_id = str(
            response.get("post_id") or response.get("id") or ""
        ) or None
        item.status = "pushed"
        item.notes = f"Scheduled on Facebook for {publish_time.isoformat()}"
        media.status = "posted"
        _move_to_folder(db, media, POSTED_FOLDER_PATH_KEY)
        db.add(
            PostHistory(
                schedule_id=item.id,
                page_id=page.id,
                meta_post_id=meta_post_id,
                status="scheduled_on_facebook",
                published_at=publish_time,
            )
        )
        pushed += 1
        logger.info(
            "Pushed %s to Facebook, publishes at %s (post %s)",
            media.filename,
            publish_time.isoformat(),
            meta_post_id,
        )
        db.commit()

    return pushed, failed, waiting, errors


async def run_autopilot(
    db: Session, client: MetaClient | None = None
) -> AutopilotRunResult:
    """One full cycle: scan -> caption -> plan -> push to Facebook."""
    result = AutopilotRunResult()
    settings = get_autopilot_settings(db)

    scan = scan_media_folders(db)
    result.scanned_added = scan.added
    result.errors.extend(scan.errors)

    page_added, page_errors = scan_page_folders(db)
    result.scanned_added += page_added
    result.errors.extend(page_errors)

    assign_media_to_pages(db)

    if settings.auto_caption:
        uncaptioned = db.scalars(
            select(MediaFile)
            .options(joinedload(MediaFile.caption), joinedload(MediaFile.assigned_page))
            .where(MediaFile.status.in_(SCHEDULABLE_MEDIA_STATUSES))
        ).unique().all()
        for media in uncaptioned:
            if media.caption is None:
                if await _auto_caption(db, media):
                    result.captions_generated += 1

    planned, plan_errors = plan_schedules(db, settings)
    result.planned = planned
    result.errors.extend(plan_errors)

    pushed, failed, waiting, push_errors = await dispatch_planned(db, client)
    result.pushed = pushed
    result.failed = failed
    result.skipped = waiting
    result.errors.extend(push_errors)
    return result


class AutopilotLoop:
    """Background loop that runs AutoPilot while the app is open."""

    def __init__(self, interval_seconds: int = 120) -> None:
        self.interval = interval_seconds
        self._task: asyncio.Task | None = None
        self._loop_ref: asyncio.AbstractEventLoop | None = None

    @property
    def running(self) -> bool:
        return bool(self._task and not self._task.done())

    def bind_loop(self) -> None:
        """Remember the app's event loop (call from async startup)."""
        self._loop_ref = asyncio.get_running_loop()

    def start(self) -> None:
        if self.running:
            return
        try:
            asyncio.get_running_loop()
            self._task = asyncio.create_task(self._loop())
            return
        except RuntimeError:
            pass
        # Called from a worker thread (sync route): hand the coroutine to
        # the app's main event loop instead.
        if self._loop_ref is not None and self._loop_ref.is_running():
            self._task = asyncio.run_coroutine_threadsafe(
                self._loop(), self._loop_ref
            )

    def stop(self) -> None:
        if self._task:
            self._task.cancel()
            self._task = None

    async def _loop(self) -> None:
        while True:
            try:
                with SessionLocal() as db:
                    if get_autopilot_settings(db).enabled:
                        outcome = await run_autopilot(db)
                        if outcome.pushed or outcome.failed or outcome.planned:
                            logger.info(
                                "AutoPilot cycle: +%s scanned, %s captions, "
                                "%s planned, %s pushed, %s failed, %s waiting",
                                outcome.scanned_added,
                                outcome.captions_generated,
                                outcome.planned,
                                outcome.pushed,
                                outcome.failed,
                                outcome.skipped,
                            )
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("AutoPilot cycle crashed; will retry")
            await asyncio.sleep(self.interval)


autopilot_loop = AutopilotLoop()
