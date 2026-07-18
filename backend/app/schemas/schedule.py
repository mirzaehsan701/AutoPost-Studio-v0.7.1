from datetime import datetime

from pydantic import BaseModel, Field, field_validator


class AutopilotSettingsResponse(BaseModel):
    enabled: bool
    posting_times: list[str]
    default_page_id: str
    auto_caption: bool
    loop_running: bool


class AutopilotSettingsUpdate(BaseModel):
    enabled: bool
    posting_times: list[str] = Field(min_length=1, max_length=12)
    default_page_id: str = Field(default="", max_length=64)
    auto_caption: bool = True

    @field_validator("posting_times")
    @classmethod
    def validate_times(cls, values: list[str]) -> list[str]:
        cleaned = []
        for value in values:
            hours, sep, minutes = value.strip().partition(":")
            if not sep or not hours.isdigit() or not minutes.isdigit():
                raise ValueError(f"Invalid time: {value}. Use HH:MM.")
            h, m = int(hours), int(minutes)
            if not (0 <= h <= 23 and 0 <= m <= 59):
                raise ValueError(f"Invalid time: {value}.")
            cleaned.append(f"{h:02d}:{m:02d}")
        return sorted(set(cleaned))


class AutopilotRunResponse(BaseModel):
    scanned_added: int
    captions_generated: int
    planned: int
    pushed: int
    failed: int
    skipped: int
    errors: list[str]


class ScheduleItemResponse(BaseModel):
    id: int
    media_id: int | None
    filename: str
    media_type: str
    page_name: str
    scheduled_for: datetime
    status: str
    notes: str | None


class PostHistoryItemResponse(BaseModel):
    id: int
    filename: str
    page_name: str
    meta_post_id: str | None
    status: str
    published_at: datetime | None
    error_message: str | None
    created_at: datetime
