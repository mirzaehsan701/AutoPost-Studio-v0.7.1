from datetime import datetime

from pydantic import BaseModel, Field


class AvailablePage(BaseModel):
    page_id: str
    page_name: str
    category: str | None = None
    picture_url: str | None = None
    tasks: list[str] = Field(default_factory=list)
    connected: bool = False


class ConnectedPageResponse(BaseModel):
    page_id: str
    page_name: str
    category: str | None = None
    picture_url: str | None = None
    token_expiry: datetime | None = None
    connection_status: str
    posting_enabled: bool


class FacebookPagesResponse(BaseModel):
    oauth_ready: bool
    user_token_expired: bool = False
    available_pages: list[AvailablePage]
    connected_pages: list[ConnectedPageResponse]


class ConnectPageRequest(BaseModel):
    page_id: str = Field(min_length=1, max_length=64)


class UpdatePageRequest(BaseModel):
    posting_enabled: bool


class MetaSettingsResponse(BaseModel):
    app_id: str
    app_secret_configured: bool
    app_secret_masked: str | None
    redirect_uri: str
    graph_api_version: str
    permissions: list[str]


class MetaSettingsUpdate(BaseModel):
    app_id: str = Field(min_length=1, max_length=128)
    app_secret: str | None = Field(default=None, min_length=8, max_length=512)


class PageAutopilotSettings(BaseModel):
    content_folder: str = Field(default="", max_length=1024)
    posting_times: str = Field(default="", max_length=255)
    caption_language: str = Field(default="", max_length=40)
    caption_tone: str = Field(default="", max_length=40)


class PageAutopilotResponse(PageAutopilotSettings):
    page_id: str
    page_name: str
    posting_enabled: bool


class PageInsights(BaseModel):
    page_id: str
    page_name: str
    followers: int = 0
    impressions_28d: int = 0
    engagements_28d: int = 0
    video_views_28d: int = 0
    error: str | None = None
