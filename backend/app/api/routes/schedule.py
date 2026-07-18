from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.db.session import get_db
from app.models.media_file import MediaFile
from app.models.post_history import PostHistory
from app.models.schedule import Schedule
from app.schemas.schedule import (
    AutopilotRunResponse,
    AutopilotSettingsResponse,
    AutopilotSettingsUpdate,
    PostHistoryItemResponse,
    ScheduleItemResponse,
)
from app.services.autopilot import (
    AutopilotSettings,
    autopilot_loop,
    get_autopilot_settings,
    run_autopilot,
    save_autopilot_settings,
)


router = APIRouter(tags=["Smart Schedule"])


def _settings_response(db: Session) -> AutopilotSettingsResponse:
    values = get_autopilot_settings(db)
    return AutopilotSettingsResponse(
        enabled=values.enabled,
        posting_times=values.posting_times,
        default_page_id=values.default_page_id,
        auto_caption=values.auto_caption,
        loop_running=autopilot_loop.running,
    )


@router.get("/schedule/settings", response_model=AutopilotSettingsResponse)
def get_schedule_settings(db: Session = Depends(get_db)) -> AutopilotSettingsResponse:
    return _settings_response(db)


@router.put("/schedule/settings", response_model=AutopilotSettingsResponse)
def update_schedule_settings(
    payload: AutopilotSettingsUpdate,
    db: Session = Depends(get_db),
) -> AutopilotSettingsResponse:
    save_autopilot_settings(
        db,
        AutopilotSettings(
            enabled=payload.enabled,
            posting_times=payload.posting_times,
            default_page_id=payload.default_page_id,
            auto_caption=payload.auto_caption,
        ),
    )
    if payload.enabled:
        autopilot_loop.start()
    return _settings_response(db)


@router.post("/schedule/run", response_model=AutopilotRunResponse)
async def run_autopilot_now(db: Session = Depends(get_db)) -> AutopilotRunResponse:
    """Manually trigger one full AutoPilot cycle right now."""
    outcome = await run_autopilot(db)
    return AutopilotRunResponse(**outcome.__dict__)


@router.get("/schedule/upcoming", response_model=list[ScheduleItemResponse])
def get_upcoming(db: Session = Depends(get_db)) -> list[ScheduleItemResponse]:
    items = db.scalars(
        select(Schedule)
        .options(joinedload(Schedule.media_file), joinedload(Schedule.page))
        .where(Schedule.status.in_(("planned", "pushed", "failed")))
        .order_by(Schedule.scheduled_for)
    ).unique().all()
    return [
        ScheduleItemResponse(
            id=item.id,
            media_id=item.media_file_id,
            filename=item.media_file.filename if item.media_file else "(removed)",
            media_type=item.post_type,
            page_name=item.page.page_name,
            scheduled_for=item.scheduled_for,
            status=item.status,
            notes=item.notes,
        )
        for item in items
    ]


@router.get("/history", response_model=list[PostHistoryItemResponse])
def get_history(db: Session = Depends(get_db)) -> list[PostHistoryItemResponse]:
    rows = db.scalars(
        select(PostHistory)
        .options(
            joinedload(PostHistory.schedule).joinedload(Schedule.media_file),
            joinedload(PostHistory.page),
        )
        .order_by(PostHistory.created_at.desc())
    ).unique().all()
    responses = []
    for row in rows:
        media: MediaFile | None = (
            row.schedule.media_file if row.schedule else None
        )
        responses.append(
            PostHistoryItemResponse(
                id=row.id,
                filename=media.filename if media else "(unknown)",
                page_name=row.page.page_name,
                meta_post_id=row.meta_post_id,
                status=row.status,
                published_at=row.published_at,
                error_message=row.error_message,
                created_at=row.created_at,
            )
        )
    return responses
