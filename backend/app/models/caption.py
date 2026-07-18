from __future__ import annotations

from sqlalchemy import Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.mixins import TimestampMixin


class Caption(TimestampMixin, Base):
    __tablename__ = "captions"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    media_id: Mapped[int | None] = mapped_column(
        ForeignKey("media_files.id"), nullable=True, unique=True, index=True
    )
    title: Mapped[str] = mapped_column(String(255))
    content: Mapped[str] = mapped_column(Text)
    tone: Mapped[str | None] = mapped_column(String(80), nullable=True)
    language: Mapped[str] = mapped_column(String(40), default="English")
    short_caption: Mapped[str | None] = mapped_column(Text, nullable=True)
    medium_caption: Mapped[str | None] = mapped_column(Text, nullable=True)
    long_caption: Mapped[str | None] = mapped_column(Text, nullable=True)
    variations_json: Mapped[str] = mapped_column(Text, default="[]")
    hashtags_json: Mapped[str] = mapped_column(Text, default="[]")
    cta: Mapped[str | None] = mapped_column(Text, nullable=True)
    detected_category: Mapped[str | None] = mapped_column(String(120), nullable=True)
    user_topic: Mapped[str | None] = mapped_column(Text, nullable=True)
    brand_tone: Mapped[str | None] = mapped_column(String(255), nullable=True)
    user_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    prompt_tokens: Mapped[int] = mapped_column(Integer, default=0)
    output_tokens: Mapped[int] = mapped_column(Integer, default=0)
    total_tokens: Mapped[int] = mapped_column(Integer, default=0)
    estimated_cost_usd: Mapped[float] = mapped_column(Float, default=0.0)
    model_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    provider: Mapped[str] = mapped_column(String(40), default="mock")
    source: Mapped[str] = mapped_column(String(50), default="manual")

    user: Mapped["User"] = relationship(back_populates="captions")
    media: Mapped["MediaFile | None"] = relationship(back_populates="caption")
    schedules: Mapped[list["Schedule"]] = relationship(back_populates="caption")
