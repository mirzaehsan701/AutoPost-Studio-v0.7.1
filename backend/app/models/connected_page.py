from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.mixins import TimestampMixin


class ConnectedPage(TimestampMixin, Base):
    __tablename__ = "connected_pages"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    meta_page_id: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    page_name: Mapped[str] = mapped_column(String(255))
    category: Mapped[str | None] = mapped_column(String(120), nullable=True)
    picture_url: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    page_access_token_encrypted: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )
    token_expiry: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    connection_status: Mapped[str] = mapped_column(
        String(40), default="active", index=True
    )
    posting_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    content_folder: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    posting_times: Mapped[str | None] = mapped_column(String(255), nullable=True)
    caption_language: Mapped[str | None] = mapped_column(String(40), nullable=True)
    caption_tone: Mapped[str | None] = mapped_column(String(40), nullable=True)

    user: Mapped["User"] = relationship(back_populates="connected_pages")
    media_files: Mapped[list["MediaFile"]] = relationship(
        back_populates="assigned_page"
    )
    schedules: Mapped[list["Schedule"]] = relationship(back_populates="page")
    post_history: Mapped[list["PostHistory"]] = relationship(back_populates="page")
