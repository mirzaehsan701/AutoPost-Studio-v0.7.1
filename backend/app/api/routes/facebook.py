import logging
from datetime import UTC, datetime
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import (
    SecurityConfigurationError,
    create_oauth_state,
    decrypt_secret,
    encrypt_secret,
    mask_token,
    read_oauth_state,
)
from app.db.session import get_db
from app.models.connected_page import ConnectedPage
from app.schemas.facebook import (
    AvailablePage,
    PageAutopilotResponse,
    PageAutopilotSettings,
    PageInsights,
    ConnectedPageResponse,
    ConnectPageRequest,
    FacebookPagesResponse,
    MetaSettingsResponse,
    MetaSettingsUpdate,
    UpdatePageRequest,
)
from app.services.app_settings import (
    META_APP_ID_KEY,
    META_APP_SECRET_KEY,
    META_USER_TOKEN_EXPIRY_KEY,
    META_USER_TOKEN_KEY,
    delete_setting,
    get_meta_credentials,
    get_plain_setting,
    get_setting,
    set_setting,
)
from app.services.meta import META_PERMISSIONS, MetaApiError, MetaClient


router = APIRouter()
logger = logging.getLogger(__name__)
LOCAL_USER_ID = 1


def _credentials_or_error(db: Session) -> tuple[str, str]:
    app_id, app_secret = get_meta_credentials(db)
    if not app_id or not app_secret:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Configure the Meta App ID and App Secret in Settings first.",
        )
    return app_id, app_secret


def _connected_response(page: ConnectedPage) -> ConnectedPageResponse:
    return ConnectedPageResponse(
        page_id=page.meta_page_id,
        page_name=page.page_name,
        category=page.category,
        picture_url=page.picture_url,
        token_expiry=page.token_expiry,
        connection_status=page.connection_status,
        posting_enabled=page.posting_enabled,
    )


def _picture_url(page: dict) -> str | None:
    return page.get("picture", {}).get("data", {}).get("url")


def _frontend_redirect(message: str) -> RedirectResponse:
    frontend = get_settings().frontend_url.split(",")[0].rstrip("/")
    return RedirectResponse(f"{frontend}/pages?{message}", status_code=302)


@router.get("/auth/facebook/login", tags=["Meta OAuth"])
def facebook_login(db: Session = Depends(get_db)) -> RedirectResponse:
    app_id, app_secret = _credentials_or_error(db)
    try:
        state = create_oauth_state(LOCAL_USER_ID)
    except SecurityConfigurationError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)
        ) from exc
    client = MetaClient(app_id, app_secret)
    return RedirectResponse(client.authorization_url(state), status_code=302)


@router.get("/auth/facebook/callback", tags=["Meta OAuth"])
async def facebook_callback(
    code: str | None = Query(default=None),
    state: str | None = Query(default=None),
    error: str | None = Query(default=None),
    error_description: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> RedirectResponse:
    if error:
        logger.warning("Meta OAuth denied: %s", error)
        return _frontend_redirect(
            f"oauth=error&message={quote(error_description or error)}"
        )
    if not code or not state:
        return _frontend_redirect("oauth=error&message=Missing+OAuth+response")

    try:
        user_id = read_oauth_state(state)
        if user_id != LOCAL_USER_ID:
            raise ValueError("OAuth user does not match the local workspace.")
        app_id, app_secret = _credentials_or_error(db)
        token = await MetaClient(app_id, app_secret).exchange_code(code)
        set_setting(
            db,
            META_USER_TOKEN_KEY,
            token.access_token,
            encrypted=True,
            description="Long-lived Meta user access token",
        )
        if token.expires_at:
            set_setting(
                db,
                META_USER_TOKEN_EXPIRY_KEY,
                token.expires_at.isoformat(),
                description="Long-lived Meta user token expiry",
            )
        else:
            delete_setting(db, META_USER_TOKEN_EXPIRY_KEY)
        db.commit()
    except (ValueError, MetaApiError, SecurityConfigurationError, HTTPException) as exc:
        db.rollback()
        logger.warning("Meta OAuth callback failed: %s", exc)
        return _frontend_redirect(f"oauth=error&message={quote(str(exc))}")

    logger.info("Meta OAuth completed for local user %s", LOCAL_USER_ID)
    return _frontend_redirect("oauth=success")


def _user_token_expired(db: Session) -> bool:
    raw = get_plain_setting(db, META_USER_TOKEN_EXPIRY_KEY)
    if not raw:
        return False
    try:
        expiry = datetime.fromisoformat(raw)
    except ValueError:
        return False
    if expiry.tzinfo is None:
        expiry = expiry.replace(tzinfo=UTC)
    return expiry <= datetime.now(UTC)


async def _managed_pages(db: Session) -> list[dict]:
    user_token = get_plain_setting(db, META_USER_TOKEN_KEY)
    if not user_token:
        return []
    if _user_token_expired(db):
        raise MetaApiError(
            "Your Facebook login has expired. Click Connect Facebook to log in again."
        )
    app_id, app_secret = _credentials_or_error(db)
    return await MetaClient(app_id, app_secret).fetch_pages(user_token)


@router.get(
    "/facebook/pages",
    response_model=FacebookPagesResponse,
    tags=["Facebook Pages"],
)
async def list_facebook_pages(
    db: Session = Depends(get_db),
) -> FacebookPagesResponse:
    connected = list(
        db.scalars(
            select(ConnectedPage)
            .where(ConnectedPage.user_id == LOCAL_USER_ID)
            .order_by(ConnectedPage.page_name)
        )
    )
    connected_ids = {
        page.meta_page_id
        for page in connected
        if page.connection_status == "active"
    }

    available: list[AvailablePage] = []
    try:
        for page in await _managed_pages(db):
            available.append(
                AvailablePage(
                    page_id=page["id"],
                    page_name=page["name"],
                    category=page.get("category"),
                    picture_url=_picture_url(page),
                    tasks=page.get("tasks", []),
                    connected=page["id"] in connected_ids,
                )
            )
    except MetaApiError as exc:
        logger.warning("Could not refresh managed Pages: %s", exc)

    app_id, app_secret = get_meta_credentials(db)
    return FacebookPagesResponse(
        oauth_ready=bool(app_id and app_secret),
        user_token_expired=_user_token_expired(db),
        available_pages=available,
        connected_pages=[_connected_response(page) for page in connected],
    )


@router.post(
    "/facebook/pages/connect",
    response_model=ConnectedPageResponse,
    tags=["Facebook Pages"],
)
async def connect_facebook_page(
    payload: ConnectPageRequest,
    db: Session = Depends(get_db),
) -> ConnectedPageResponse:
    try:
        pages = await _managed_pages(db)
    except MetaApiError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    selected = next(
        (page for page in pages if str(page.get("id")) == payload.page_id), None
    )
    if selected is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Page was not found in the authenticated user's managed Pages.",
        )
    page_token = selected.get("access_token")
    if not page_token:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Meta did not provide a Page access token for this Page.",
        )

    page = db.scalar(
        select(ConnectedPage).where(
            ConnectedPage.meta_page_id == payload.page_id
        )
    )
    if page is None:
        page = ConnectedPage(
            user_id=LOCAL_USER_ID,
            meta_page_id=payload.page_id,
            page_name=selected["name"],
        )
        db.add(page)

    try:
        page.page_access_token_encrypted = encrypt_secret(page_token)
    except SecurityConfigurationError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    page.page_name = selected["name"]
    page.category = selected.get("category")
    page.picture_url = _picture_url(selected)
    page.token_expiry = None
    page.connection_status = "active"
    page.is_active = True
    db.commit()
    db.refresh(page)
    logger.info(
        "Connected Facebook Page %s with token %s",
        page.meta_page_id,
        mask_token(page_token),
    )
    return _connected_response(page)


@router.patch(
    "/facebook/pages/{page_id}",
    response_model=ConnectedPageResponse,
    tags=["Facebook Pages"],
)
def update_facebook_page(
    page_id: str,
    payload: UpdatePageRequest,
    db: Session = Depends(get_db),
) -> ConnectedPageResponse:
    page = db.scalar(
        select(ConnectedPage).where(
            ConnectedPage.meta_page_id == page_id,
            ConnectedPage.user_id == LOCAL_USER_ID,
        )
    )
    if page is None:
        raise HTTPException(status_code=404, detail="Connected Page not found.")
    if payload.posting_enabled and page.connection_status != "active":
        raise HTTPException(
            status_code=409, detail="Reconnect this Page before enabling posting."
        )
    page.posting_enabled = payload.posting_enabled
    db.commit()
    db.refresh(page)
    return _connected_response(page)


@router.delete(
    "/facebook/pages/{page_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["Facebook Pages"],
)
def disconnect_facebook_page(
    page_id: str,
    db: Session = Depends(get_db),
) -> None:
    page = db.scalar(
        select(ConnectedPage).where(
            ConnectedPage.meta_page_id == page_id,
            ConnectedPage.user_id == LOCAL_USER_ID,
        )
    )
    if page is None:
        raise HTTPException(status_code=404, detail="Connected Page not found.")
    page.page_access_token_encrypted = None
    page.connection_status = "disconnected"
    page.posting_enabled = False
    page.is_active = False
    db.commit()
    logger.info("Disconnected Facebook Page %s", page.meta_page_id)


@router.get(
    "/settings/meta",
    response_model=MetaSettingsResponse,
    tags=["Settings"],
)
def get_meta_settings(db: Session = Depends(get_db)) -> MetaSettingsResponse:
    settings = get_settings()
    app_id, app_secret = get_meta_credentials(db)
    return MetaSettingsResponse(
        app_id=app_id,
        app_secret_configured=bool(app_secret),
        app_secret_masked=mask_token(app_secret),
        redirect_uri=settings.meta_redirect_uri,
        graph_api_version=settings.meta_graph_api_version,
        permissions=META_PERMISSIONS,
    )


@router.put(
    "/settings/meta",
    response_model=MetaSettingsResponse,
    tags=["Settings"],
)
def update_meta_settings(
    payload: MetaSettingsUpdate,
    db: Session = Depends(get_db),
) -> MetaSettingsResponse:
    set_setting(
        db,
        META_APP_ID_KEY,
        payload.app_id.strip(),
        description="Meta Developer App ID",
    )
    if payload.app_secret:
        try:
            set_setting(
                db,
                META_APP_SECRET_KEY,
                payload.app_secret.strip(),
                encrypted=True,
                description="Encrypted Meta Developer App Secret",
            )
        except SecurityConfigurationError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
    db.commit()
    return get_meta_settings(db)

def _page_autopilot_response(page: ConnectedPage) -> PageAutopilotResponse:
    return PageAutopilotResponse(
        page_id=page.meta_page_id,
        page_name=page.page_name,
        posting_enabled=page.posting_enabled,
        content_folder=page.content_folder or "",
        posting_times=page.posting_times or "",
        caption_language=page.caption_language or "",
        caption_tone=page.caption_tone or "",
    )


@router.get(
    "/facebook/pages/autopilot",
    response_model=list[PageAutopilotResponse],
    tags=["Facebook Pages"],
)
def list_page_autopilot_settings(
    db: Session = Depends(get_db),
) -> list[PageAutopilotResponse]:
    pages = db.scalars(
        select(ConnectedPage)
        .where(ConnectedPage.connection_status == "active")
        .order_by(ConnectedPage.page_name)
    ).all()
    return [_page_autopilot_response(page) for page in pages]


@router.put(
    "/facebook/pages/{page_id}/autopilot",
    response_model=PageAutopilotResponse,
    tags=["Facebook Pages"],
)
def update_page_autopilot_settings(
    page_id: str,
    payload: PageAutopilotSettings,
    db: Session = Depends(get_db),
) -> PageAutopilotResponse:
    page = db.scalar(
        select(ConnectedPage).where(
            ConnectedPage.meta_page_id == page_id,
            ConnectedPage.user_id == LOCAL_USER_ID,
        )
    )
    if page is None:
        raise HTTPException(status_code=404, detail="Connected Page not found.")

    folder = payload.content_folder.strip()
    if folder:
        from pathlib import Path

        resolved = Path(folder).expanduser()
        if not resolved.is_dir():
            raise HTTPException(
                status_code=400, detail=f"Content folder does not exist: {resolved}"
            )
        # Guard: two Pages must never share a content folder, otherwise the
        # same file would be routed to both — the exact duplicate-content
        # pattern that gets Pages demoted.
        clash = db.scalar(
            select(ConnectedPage).where(
                ConnectedPage.content_folder == str(resolved.resolve()),
                ConnectedPage.meta_page_id != page_id,
            )
        )
        if clash is not None:
            raise HTTPException(
                status_code=409,
                detail=f"{clash.page_name} already uses this folder. Every Page needs its own folder.",
            )
        page.content_folder = str(resolved.resolve())
    else:
        page.content_folder = None
    page.posting_times = payload.posting_times.strip() or None
    page.caption_language = payload.caption_language.strip() or None
    page.caption_tone = payload.caption_tone.strip() or None
    db.commit()
    db.refresh(page)
    return _page_autopilot_response(page)


@router.get(
    "/facebook/insights",
    response_model=list[PageInsights],
    tags=["Facebook Pages"],
)
async def get_page_insights(db: Session = Depends(get_db)) -> list[PageInsights]:
    pages = db.scalars(
        select(ConnectedPage)
        .where(ConnectedPage.connection_status == "active")
        .order_by(ConnectedPage.page_name)
    ).all()
    app_id, app_secret = get_meta_credentials(db)
    results: list[PageInsights] = []
    for page in pages:
        entry = PageInsights(page_id=page.meta_page_id, page_name=page.page_name)
        if not page.page_access_token_encrypted or not app_id:
            entry.error = "Not connected."
            results.append(entry)
            continue
        try:
            token = decrypt_secret(page.page_access_token_encrypted)
            data = await MetaClient(app_id, app_secret).fetch_page_overview(
                page.meta_page_id, token
            )
            entry.followers = int(data.get("followers", 0))
            entry.impressions_28d = int(data.get("page_impressions_unique", 0))
            entry.engagements_28d = int(data.get("page_post_engagements", 0))
            entry.video_views_28d = int(data.get("page_video_views", 0))
        except (MetaApiError, SecurityConfigurationError) as exc:
            entry.error = str(exc)
        results.append(entry)
    return results
