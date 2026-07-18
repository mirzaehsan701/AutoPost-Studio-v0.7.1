from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


CaptionLanguage = Literal["English", "Roman Urdu", "Urdu", "Norwegian"]
CaptionTone = Literal[
    "Viral",
    "Professional",
    "Emotional",
    "Funny",
    "Product promotion",
    "Storytelling",
    "News style",
]


class CaptionGenerateRequest(BaseModel):
    language: CaptionLanguage = "English"
    tone: CaptionTone = "Professional"
    hashtag_count: int = Field(default=5, ge=3, le=8)
    user_topic: str = Field(default="", max_length=1000)
    brand_tone: str = Field(default="", max_length=255)
    user_notes: str = Field(default="", max_length=2000)


class CaptionResponse(BaseModel):
    id: int
    media_id: int
    filename: str
    short_caption: str
    medium_caption: str
    long_caption: str
    variations: list[str]
    hashtags: list[str]
    cta: str
    detected_category: str
    selected_caption: str
    language: str
    tone: str
    user_topic: str
    brand_tone: str
    user_notes: str
    prompt_tokens: int
    output_tokens: int
    total_tokens: int
    estimated_cost_usd: float
    model_name: str
    provider: str
    created_at: datetime
    updated_at: datetime


class CaptionUpdateRequest(BaseModel):
    selected_caption: str = Field(min_length=1, max_length=10000)


class CaptionSettingsResponse(BaseModel):
    api_key_configured: bool
    api_key_masked: str | None
    model_name: str
    default_language: CaptionLanguage
    default_tone: CaptionTone
    default_hashtag_count: int


class CaptionSettingsUpdate(BaseModel):
    gemini_api_key: str | None = Field(default=None, min_length=8, max_length=512)
    default_language: CaptionLanguage
    default_tone: CaptionTone
    default_hashtag_count: int = Field(ge=3, le=8)
