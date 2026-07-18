from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


MediaStatus = Literal[
    "queued",
    "caption_pending",
    "ready",
    "scheduled",
    "posted",
    "failed",
    "missing",
]


class MediaFolderSettings(BaseModel):
    image_folder_path: str = ""
    video_folder_path: str = ""
    posted_folder_path: str = ""
    failed_folder_path: str = ""
    watcher_running: bool = False


class MediaFolderSettingsUpdate(BaseModel):
    image_folder_path: str = Field(min_length=1, max_length=1024)
    video_folder_path: str = Field(min_length=1, max_length=1024)
    posted_folder_path: str = Field(min_length=1, max_length=1024)
    failed_folder_path: str = Field(min_length=1, max_length=1024)


class MediaPageSummary(BaseModel):
    page_id: str
    page_name: str


class MediaItemResponse(BaseModel):
    id: int
    filename: str
    original_path: str
    media_type: str
    mime_type: str
    file_hash: str
    size: int
    status: MediaStatus
    caption_status: str
    assigned_page: MediaPageSummary | None = None
    created_at: datetime


class MediaUpdateRequest(BaseModel):
    status: MediaStatus | None = None
    assigned_page_id: str | None = Field(default=None, max_length=64)


class MediaScanResponse(BaseModel):
    scanned: int
    added: int
    duplicates: int
    unsupported: int
    removed: int
    errors: list[str]


class MediaStatsResponse(BaseModel):
    queue_count: int
    new_media_detected_count: int
