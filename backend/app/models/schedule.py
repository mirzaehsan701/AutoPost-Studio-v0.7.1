from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.mixins import TimestampMixin


class Schedule(TimestampMixin, Base):
    __tablename__ = "schedules"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    page_id: Mapped[int] = mapped_column(ForeignKey("connected_pages.id"), index=True)
    media_file_id: Mapped[int | None] = mapped_column(
        ForeignKey("media_files.id"), nullable=True
    )
    caption_id: Mapped[int | None] = mapped_column(ForeignKey("captions.id"), nullable=True)
    scheduled_for: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    status: Mapped[str] = mapped_column(String(40), default="draft", index=True)
    post_type: Mapped[str] = mapped_column(String(40), default="feed")
    retry_count: Mapped[int] = mapped_column(Integer, default=0)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    user: Mapped["User"] = relationship(back_populates="schedules")
    page: Mapped["ConnectedPage"] = relationship(back_populates="schedules")
    media_file: Mapped["MediaFile | None"] = relationship(back_populates="schedules")
    caption: Mapped["Caption | None"] = relationship(back_populates="schedules")
    post_history: Mapped["PostHistory | None"] = relationship(back_populates="schedule")
