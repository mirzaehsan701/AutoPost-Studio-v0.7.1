from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.db.session import get_db
from app.models.connected_page import ConnectedPage
from app.models.media_file import MediaFile
from app.schemas.media import (
    MediaFolderSettings,
    MediaFolderSettingsUpdate,
    MediaItemResponse,
    MediaPageSummary,
    MediaScanResponse,
    MediaStatsResponse,
    MediaUpdateRequest,
)
from app.services.app_settings import MEDIA_FOLDER_KEYS, set_setting
from app.services.media import (
    get_media_folder_settings,
    media_watch_manager,
    scan_media_folders,
    validate_media_folders,
)


router = APIRouter(prefix="/media", tags=["Media Queue"])
ACTIVE_QUEUE_STATUSES = ("queued", "caption_pending", "ready", "scheduled")


def _media_response(item: MediaFile) -> MediaItemResponse:
    assigned = (
        MediaPageSummary(
            page_id=item.assigned_page.meta_page_id,
            page_name=item.assigned_page.page_name,
        )
        if item.assigned_page
        else None
    )
    return MediaItemResponse(
        id=item.id,
        filename=item.filename,
        original_path=item.original_path or item.storage_path,
        media_type=item.media_type,
        mime_type=item.mime_type,
        file_hash=item.file_hash,
        size=item.size_bytes,
        status=item.status,
        caption_status=(
            "saved"
            if item.caption
            else "pending"
            if item.status == "caption_pending"
            else "not_generated"
        ),
        assigned_page=assigned,
        created_at=item.created_at,
    )


def _get_media_or_404(db: Session, media_id: int) -> MediaFile:
    item = db.scalar(
        select(MediaFile)
        .options(
            joinedload(MediaFile.assigned_page),
            joinedload(MediaFile.caption),
        )
        .where(MediaFile.id == media_id)
    )
    if item is None:
        raise HTTPException(status_code=404, detail="Media item not found.")
    return item


@router.get("/settings", response_model=MediaFolderSettings)
def get_folder_settings(db: Session = Depends(get_db)) -> MediaFolderSettings:
    return MediaFolderSettings(
        **get_media_folder_settings(db),
        watcher_running=media_watch_manager.running,
    )


@router.put("/settings", response_model=MediaFolderSettings)
def update_folder_settings(
    payload: MediaFolderSettingsUpdate,
    db: Session = Depends(get_db),
) -> MediaFolderSettings:
    try:
        normalized = validate_media_folders(payload.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    for key in MEDIA_FOLDER_KEYS:
        set_setting(
            db,
            key,
            normalized[key],
            description="AutoPost Studio media folder",
        )
    db.commit()
    media_watch_manager.reload()
    return MediaFolderSettings(
        **normalized, watcher_running=media_watch_manager.running
    )


@router.post("/scan", response_model=MediaScanResponse)
def scan_folders(db: Session = Depends(get_db)) -> MediaScanResponse:
    result = scan_media_folders(db)
    if result.errors and result.scanned == 0:
        raise HTTPException(status_code=400, detail="; ".join(result.errors))
    return MediaScanResponse(**result.__dict__)


@router.get("/queue", response_model=list[MediaItemResponse])
def get_media_queue(db: Session = Depends(get_db)) -> list[MediaItemResponse]:
    items = db.scalars(
        select(MediaFile)
        .options(
            joinedload(MediaFile.assigned_page),
            joinedload(MediaFile.caption),
        )
        .order_by(MediaFile.created_at.desc(), MediaFile.id.desc())
    ).all()
    return [_media_response(item) for item in items]


@router.get("/stats", response_model=MediaStatsResponse)
def get_media_stats(db: Session = Depends(get_db)) -> MediaStatsResponse:
    queue_count = db.scalar(
        select(func.count(MediaFile.id)).where(
            MediaFile.status.in_(ACTIVE_QUEUE_STATUSES)
        )
    )
    since = datetime.now(UTC) - timedelta(hours=24)
    new_count = db.scalar(
        select(func.count(MediaFile.id)).where(MediaFile.created_at >= since)
    )
    return MediaStatsResponse(
        queue_count=int(queue_count or 0),
        new_media_detected_count=int(new_count or 0),
    )


@router.get("/{media_id}", response_model=MediaItemResponse)
def get_media(media_id: int, db: Session = Depends(get_db)) -> MediaItemResponse:
    return _media_response(_get_media_or_404(db, media_id))


@router.patch("/{media_id}", response_model=MediaItemResponse)
def update_media(
    media_id: int,
    payload: MediaUpdateRequest,
    db: Session = Depends(get_db),
) -> MediaItemResponse:
    item = _get_media_or_404(db, media_id)
    provided = payload.model_fields_set
    if "status" in provided and payload.status is not None:
        item.status = payload.status
    if "assigned_page_id" in provided:
        if payload.assigned_page_id is None:
            item.assigned_page = None
        else:
            page = db.scalar(
                select(ConnectedPage).where(
                    ConnectedPage.meta_page_id == payload.assigned_page_id,
                    ConnectedPage.connection_status == "active",
                )
            )
            if page is None:
                raise HTTPException(
                    status_code=400,
                    detail="Assigned Facebook Page is not actively connected.",
                )
            item.assigned_page = page
    db.commit()
    return _media_response(_get_media_or_404(db, media_id))


@router.delete("/{media_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_media(media_id: int, db: Session = Depends(get_db)) -> None:
    item = _get_media_or_404(db, media_id)
    db.delete(item)
    db.commit()
