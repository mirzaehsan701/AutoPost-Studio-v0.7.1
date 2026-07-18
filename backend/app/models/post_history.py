from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.mixins import TimestampMixin


class PostHistory(TimestampMixin, Base):
    __tablename__ = "post_history"

    id: Mapped[int] = mapped_column(primary_key=True)
    schedule_id: Mapped[int | None] = mapped_column(
        ForeignKey("schedules.id"), unique=True, nullable=True
    )
    page_id: Mapped[int] = mapped_column(ForeignKey("connected_pages.id"), index=True)
    meta_post_id: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    status: Mapped[str] = mapped_column(String(40), index=True)
    published_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    schedule: Mapped["Schedule | None"] = relationship(back_populates="post_history")
    page: Mapped["ConnectedPage"] = relationship(back_populates="post_history")
