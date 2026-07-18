from __future__ import annotations

from sqlalchemy import BigInteger, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.mixins import TimestampMixin


class MediaFile(TimestampMixin, Base):
    __tablename__ = "media_files"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    filename: Mapped[str] = mapped_column(String(255))
    storage_path: Mapped[str] = mapped_column(String(1024), unique=True)
    original_path: Mapped[str] = mapped_column(String(1024), index=True)
    media_type: Mapped[str] = mapped_column(String(50))
    mime_type: Mapped[str] = mapped_column(String(120))
    source_mtime: Mapped[int | None] = mapped_column(nullable=True)
    size_bytes: Mapped[int] = mapped_column(BigInteger)
    folder_name: Mapped[str] = mapped_column(String(255), default="Unsorted")
    file_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    status: Mapped[str] = mapped_column(String(40), default="queued", index=True)
    assigned_page_id: Mapped[int | None] = mapped_column(
        ForeignKey("connected_pages.id"), nullable=True, index=True
    )

    user: Mapped["User"] = relationship(back_populates="media_files")
    assigned_page: Mapped["ConnectedPage | None"] = relationship(
        back_populates="media_files"
    )
    caption: Mapped["Caption | None"] = relationship(
        back_populates="media", uselist=False, cascade="all, delete-orphan"
    )
    schedules: Mapped[list["Schedule"]] = relationship(back_populates="media_file")
