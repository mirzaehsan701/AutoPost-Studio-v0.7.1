import logging
from pathlib import Path

from sqlalchemy import inspect, select, text

from app.db.base import Base
from app.db.session import engine
from app.models import (
    ApiLog,
    AppSetting,
    Caption,
    ConnectedPage,
    MediaFile,
    PostHistory,
    Schedule,
    User,
)


logger = logging.getLogger(__name__)


def _run_sqlite_migrations() -> None:
    if engine.dialect.name != "sqlite":
        return

    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    with engine.begin() as connection:
        if "connected_pages" in tables:
            existing = {
                column["name"]
                for column in inspector.get_columns("connected_pages")
            }
            additions = {
                "page_access_token_encrypted": "TEXT",
                "token_expiry": "DATETIME",
                "connection_status": "VARCHAR(40) NOT NULL DEFAULT 'active'",
                "posting_enabled": "BOOLEAN NOT NULL DEFAULT 0",
                "content_folder": "VARCHAR(1024)",
                "posting_times": "VARCHAR(255)",
                "caption_language": "VARCHAR(40)",
                "caption_tone": "VARCHAR(40)",
            }
            for column, definition in additions.items():
                if column not in existing:
                    logger.info("Adding connected_pages.%s", column)
                    connection.execute(
                        text(
                            f"ALTER TABLE connected_pages ADD COLUMN {column} {definition}"
                        )
                    )
            connection.execute(
                text(
                    "UPDATE connected_pages "
                    "SET connection_status = 'disconnected', "
                    "posting_enabled = 0, is_active = 0 "
                    "WHERE page_access_token_encrypted IS NULL"
                )
            )

        if "media_files" in tables:
            existing = {
                column["name"] for column in inspector.get_columns("media_files")
            }
            additions = {
                "original_path": "VARCHAR(1024)",
                "file_hash": "VARCHAR(64)",
                "status": "VARCHAR(40) NOT NULL DEFAULT 'queued'",
                "source_mtime": "INTEGER",
                "assigned_page_id": "INTEGER REFERENCES connected_pages(id)",
            }
            for column, definition in additions.items():
                if column not in existing:
                    logger.info("Adding media_files.%s", column)
                    connection.execute(
                        text(
                            f"ALTER TABLE media_files ADD COLUMN {column} {definition}"
                        )
                    )
            connection.execute(
                text(
                    "UPDATE media_files SET original_path = storage_path "
                    "WHERE original_path IS NULL"
                )
            )
            connection.execute(
                text(
                    "CREATE UNIQUE INDEX IF NOT EXISTS "
                    "ix_media_files_file_hash ON media_files(file_hash)"
                )
            )

        if "schedules" in tables:
            existing = {
                column["name"] for column in inspector.get_columns("schedules")
            }
            if "retry_count" not in existing:
                logger.info("Adding schedules.retry_count")
                connection.execute(
                    text(
                        "ALTER TABLE schedules ADD COLUMN retry_count INTEGER NOT NULL DEFAULT 0"
                    )
                )

        if "captions" in tables:
            existing = {
                column["name"] for column in inspector.get_columns("captions")
            }
            additions = {
                "media_id": "INTEGER REFERENCES media_files(id)",
                "language": "VARCHAR(40) NOT NULL DEFAULT 'English'",
                "short_caption": "TEXT",
                "medium_caption": "TEXT",
                "long_caption": "TEXT",
                "variations_json": "TEXT NOT NULL DEFAULT '[]'",
                "hashtags_json": "TEXT NOT NULL DEFAULT '[]'",
                "cta": "TEXT",
                "detected_category": "VARCHAR(120)",
                "user_topic": "TEXT",
                "brand_tone": "VARCHAR(255)",
                "user_notes": "TEXT",
                "prompt_tokens": "INTEGER NOT NULL DEFAULT 0",
                "output_tokens": "INTEGER NOT NULL DEFAULT 0",
                "total_tokens": "INTEGER NOT NULL DEFAULT 0",
                "estimated_cost_usd": "FLOAT NOT NULL DEFAULT 0",
                "model_name": "VARCHAR(120)",
                "provider": "VARCHAR(40) NOT NULL DEFAULT 'mock'",
            }
            for column, definition in additions.items():
                if column not in existing:
                    logger.info("Adding captions.%s", column)
                    connection.execute(
                        text(f"ALTER TABLE captions ADD COLUMN {column} {definition}")
                    )
            connection.execute(
                text(
                    "CREATE UNIQUE INDEX IF NOT EXISTS "
                    "ix_captions_media_id ON captions(media_id)"
                )
            )


def _ensure_local_user() -> None:
    from app.db.session import SessionLocal

    with SessionLocal() as db:
        if db.get(User, 1) is None:
            db.add(
                User(
                    id=1,
                    email="local@autopost.studio",
                    display_name="Local User",
                )
            )
            db.commit()


def _backfill_legacy_media() -> None:
    from app.db.session import SessionLocal

    with SessionLocal() as db:
        items = db.scalars(
            select(MediaFile).where(MediaFile.file_hash.is_(None))
        ).all()
        seen_hashes = set(
            db.scalars(
                select(MediaFile.file_hash).where(MediaFile.file_hash.is_not(None))
            ).all()
        )
        for item in items:
            path = Path(item.original_path or item.storage_path)
            if path.exists() and path.is_file():
                digest = hashlib.sha256()
                with path.open("rb") as source:
                    for chunk in iter(lambda: source.read(1024 * 1024), b""):
                        digest.update(chunk)
                candidate_hash = digest.hexdigest()
                if candidate_hash in seen_hashes:
                    candidate_hash = hashlib.sha256(
                        f"legacy-duplicate:{item.id}:{candidate_hash}".encode(
                            "utf-8"
                        )
                    ).hexdigest()
                    item.status = "failed"
                item.file_hash = candidate_hash
            else:
                item.file_hash = hashlib.sha256(
                    f"missing:{item.id}:{item.storage_path}".encode("utf-8")
                ).hexdigest()
                item.status = "failed"
            seen_hashes.add(item.file_hash)
            item.original_path = item.original_path or item.storage_path
        if items:
            db.commit()
            logger.info("Backfilled %s legacy media row(s)", len(items))


def init_db() -> None:
    logger.info("Initializing database tables")
    Base.metadata.create_all(bind=engine)
    _run_sqlite_migrations()
    _ensure_local_user()
    _backfill_legacy_media()
    logger.info("Database initialization complete")


if __name__ == "__main__":
    from app.core.config import get_settings
    from app.core.logging import configure_logging

    configure_logging(get_settings().log_level)
    init_db()
