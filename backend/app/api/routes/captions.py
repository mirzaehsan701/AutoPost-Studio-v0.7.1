import json
import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.core.security import SecurityConfigurationError, mask_token
from app.db.session import get_db
from app.models.caption import Caption
from app.models.media_file import MediaFile
from app.schemas.caption import (
    CaptionGenerateRequest,
    CaptionResponse,
    CaptionSettingsResponse,
    CaptionSettingsUpdate,
    CaptionUpdateRequest,
)
from app.services.app_settings import (
    DEFAULT_CAPTION_LANGUAGE_KEY,
    DEFAULT_CAPTION_TONE_KEY,
    DEFAULT_HASHTAG_COUNT_KEY,
    GEMINI_API_KEY_KEY,
    get_gemini_api_key,
    get_plain_setting,
    set_setting,
)
from app.services.gemini import GeminiServiceError, generate_caption


router = APIRouter(tags=["AI Captions"])
logger = logging.getLogger(__name__)
LOCAL_USER_ID = 1


def _caption_response(caption: Caption) -> CaptionResponse:
    return CaptionResponse(
        id=caption.id,
        media_id=caption.media_id,
        filename=caption.media.filename if caption.media else "",
        short_caption=caption.short_caption or "",
        medium_caption=caption.medium_caption or "",
        long_caption=caption.long_caption or "",
        variations=json.loads(caption.variations_json or "[]"),
        hashtags=json.loads(caption.hashtags_json or "[]"),
        cta=caption.cta or "",
        detected_category=caption.detected_category or "General",
        selected_caption=caption.content,
        language=caption.language,
        tone=caption.tone or "Professional",
        user_topic=caption.user_topic or "",
        brand_tone=caption.brand_tone or "",
        user_notes=caption.user_notes or "",
        prompt_tokens=caption.prompt_tokens,
        output_tokens=caption.output_tokens,
        total_tokens=caption.total_tokens,
        estimated_cost_usd=caption.estimated_cost_usd,
        model_name=caption.model_name or "",
        provider=caption.provider,
        created_at=caption.created_at,
        updated_at=caption.updated_at,
    )


def _caption_by_media(db: Session, media_id: int) -> Caption | None:
    return db.scalar(
        select(Caption)
        .options(joinedload(Caption.media))
        .where(Caption.media_id == media_id)
    )


async def _generate_for_media(
    media_id: int,
    payload: CaptionGenerateRequest,
    db: Session,
) -> CaptionResponse:
    media = db.scalar(
        select(MediaFile)
        .options(joinedload(MediaFile.caption))
        .where(MediaFile.id == media_id)
    )
    if media is None:
        raise HTTPException(status_code=404, detail="Media item not found.")

    previous_status = media.status
    media.status = "caption_pending"
    db.commit()
    try:
        result = await generate_caption(media, payload, get_gemini_api_key(db))
    except GeminiServiceError as exc:
        media.status = previous_status
        db.commit()
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except Exception:
        # Any unexpected failure must never leave the item stuck in
        # "caption_pending" forever.
        db.rollback()
        media.status = previous_status
        db.commit()
        raise

    caption = media.caption
    if caption is None:
        caption = Caption(
            user_id=LOCAL_USER_ID,
            media_id=media.id,
            title=f"Caption for {media.filename}",
            content=result.payload.medium_caption,
        )
        db.add(caption)

    selected_content = (
        f"{result.payload.medium_caption}\n\n"
        f"{result.payload.cta}\n\n"
        f"{' '.join(result.payload.hashtags)}"
    )
    caption.title = f"Caption for {media.filename}"
    caption.content = selected_content
    caption.language = payload.language
    caption.tone = payload.tone
    caption.short_caption = result.payload.short_caption
    caption.medium_caption = result.payload.medium_caption
    caption.long_caption = result.payload.long_caption
    caption.variations_json = json.dumps(
        result.payload.variations, ensure_ascii=False
    )
    caption.hashtags_json = json.dumps(
        result.payload.hashtags, ensure_ascii=False
    )
    caption.cta = result.payload.cta
    caption.detected_category = result.payload.detected_category
    caption.user_topic = payload.user_topic
    caption.brand_tone = payload.brand_tone
    caption.user_notes = payload.user_notes
    caption.prompt_tokens = result.prompt_tokens
    caption.output_tokens = result.output_tokens
    caption.total_tokens = result.total_tokens
    caption.estimated_cost_usd = result.estimated_cost_usd
    caption.model_name = result.model_name
    caption.provider = result.provider
    caption.source = "ai"
    media.status = (
        previous_status
        if previous_status in {"scheduled", "posted", "failed"}
        else "ready"
    )
    db.commit()
    saved = _caption_by_media(db, media_id)
    logger.info(
        "Generated caption for media %s using %s (%s tokens)",
        media_id,
        result.provider,
        result.total_tokens,
    )
    return _caption_response(saved)


@router.post(
    "/captions/generate/{media_id}",
    response_model=CaptionResponse,
)
async def generate_media_caption(
    media_id: int,
    payload: CaptionGenerateRequest,
    db: Session = Depends(get_db),
) -> CaptionResponse:
    if _caption_by_media(db, media_id) is not None:
        raise HTTPException(
            status_code=409,
            detail="A caption already exists. Use regenerate instead.",
        )
    return await _generate_for_media(media_id, payload, db)


@router.post(
    "/captions/regenerate/{media_id}",
    response_model=CaptionResponse,
)
async def regenerate_media_caption(
    media_id: int,
    payload: CaptionGenerateRequest,
    db: Session = Depends(get_db),
) -> CaptionResponse:
    return await _generate_for_media(media_id, payload, db)


@router.get("/captions/{media_id}", response_model=CaptionResponse)
def get_media_caption(
    media_id: int, db: Session = Depends(get_db)
) -> CaptionResponse:
    caption = _caption_by_media(db, media_id)
    if caption is None:
        raise HTTPException(status_code=404, detail="Caption not found.")
    return _caption_response(caption)


@router.patch("/captions/{media_id}", response_model=CaptionResponse)
def update_caption(
    media_id: int,
    payload: CaptionUpdateRequest,
    db: Session = Depends(get_db),
) -> CaptionResponse:
    caption = _caption_by_media(db, media_id)
    if caption is None:
        raise HTTPException(status_code=404, detail="Caption not found.")
    caption.content = payload.selected_caption.strip()
    db.commit()
    db.refresh(caption)
    return _caption_response(caption)


@router.get(
    "/settings/captions",
    response_model=CaptionSettingsResponse,
    tags=["Settings"],
)
def get_caption_settings(
    db: Session = Depends(get_db),
) -> CaptionSettingsResponse:
    settings = get_settings()
    api_key = get_gemini_api_key(db)
    language = get_plain_setting(db, DEFAULT_CAPTION_LANGUAGE_KEY) or "English"
    tone = get_plain_setting(db, DEFAULT_CAPTION_TONE_KEY) or "Professional"
    hashtag_count = int(
        get_plain_setting(db, DEFAULT_HASHTAG_COUNT_KEY) or "5"
    )
    return CaptionSettingsResponse(
        api_key_configured=bool(api_key),
        api_key_masked=mask_token(api_key),
        model_name=settings.gemini_model,
        default_language=language,
        default_tone=tone,
        default_hashtag_count=hashtag_count,
    )


@router.put(
    "/settings/captions",
    response_model=CaptionSettingsResponse,
    tags=["Settings"],
)
def update_caption_settings(
    payload: CaptionSettingsUpdate,
    db: Session = Depends(get_db),
) -> CaptionSettingsResponse:
    if payload.gemini_api_key:
        try:
            set_setting(
                db,
                GEMINI_API_KEY_KEY,
                payload.gemini_api_key.strip(),
                encrypted=True,
                description="Encrypted Gemini API key",
            )
        except SecurityConfigurationError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
    set_setting(
        db,
        DEFAULT_CAPTION_LANGUAGE_KEY,
        payload.default_language,
        description="Default AI caption language",
    )
    set_setting(
        db,
        DEFAULT_CAPTION_TONE_KEY,
        payload.default_tone,
        description="Default AI caption tone",
    )
    set_setting(
        db,
        DEFAULT_HASHTAG_COUNT_KEY,
        str(payload.default_hashtag_count),
        description="Default AI caption hashtag count",
    )
    db.commit()
    return get_caption_settings(db)
