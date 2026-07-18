import asyncio
import json
from datetime import datetime
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.security import encrypt_secret
from app.db.session import SessionLocal
from app.main import app
from app.models.caption import Caption
from app.models.connected_page import ConnectedPage
from app.models.media_file import MediaFile
from app.models.schedule import Schedule
from app.services import autopilot as ap
from tests.test_autopilot import FakeMetaClient, _folders


def _make_page(page_id: str, name: str) -> None:
    with SessionLocal() as db:
        db.add(
            ConnectedPage(
                user_id=1,
                meta_page_id=page_id,
                page_name=name,
                page_access_token_encrypted=encrypt_secret(f"token-{page_id}"),
                connection_status="active",
                posting_enabled=True,
                is_active=True,
            )
        )
        db.commit()


def test_two_pages_get_own_folders_times_and_languages(tmp_path: Path) -> None:
    folders = _folders(tmp_path)
    page_a_folder = tmp_path / "page-a-content"
    page_b_folder = tmp_path / "page-b-content"
    page_a_folder.mkdir()
    page_b_folder.mkdir()
    (page_a_folder / "a_photo.jpg").write_bytes(f"page-a-{tmp_path}".encode())
    (page_b_folder / "b_photo.jpg").write_bytes(f"page-b-{tmp_path}".encode())

    fake = FakeMetaClient()
    with TestClient(app) as client:
        _make_page("page_a_1", "Page A")
        _make_page("page_b_1", "Page B")
        assert client.put("/media/settings", json=folders).status_code == 200

        # Per-page settings: own folder, own times, own language
        resp_a = client.put(
            "/facebook/pages/page_a_1/autopilot",
            json={
                "content_folder": str(page_a_folder),
                "posting_times": "09:00",
                "caption_language": "Roman Urdu",
                "caption_tone": "Emotional",
            },
        )
        assert resp_a.status_code == 200
        resp_b = client.put(
            "/facebook/pages/page_b_1/autopilot",
            json={
                "content_folder": str(page_b_folder),
                "posting_times": "21:00",
                "caption_language": "Norwegian",
                "caption_tone": "Professional",
            },
        )
        assert resp_b.status_code == 200

        # Folder-clash guard: Page B cannot claim Page A's folder.
        clash = client.put(
            "/facebook/pages/page_b_1/autopilot",
            json={"content_folder": str(page_a_folder)},
        )
        assert clash.status_code == 409

        client.put(
            "/schedule/settings",
            json={
                "enabled": False,
                "posting_times": ["12:00"],
                "default_page_id": "",
                "auto_caption": True,
            },
        )

        with SessionLocal() as db:
            result = asyncio.run(ap.run_autopilot(db, client=fake))
        assert result.pushed >= 2

        with SessionLocal() as db:
            media_a = db.scalar(
                select(MediaFile).where(MediaFile.filename == "a_photo.jpg")
            )
            media_b = db.scalar(
                select(MediaFile).where(MediaFile.filename == "b_photo.jpg")
            )
            # Routed to the correct Pages via their folders
            assert media_a.assigned_page.meta_page_id == "page_a_1"
            assert media_b.assigned_page.meta_page_id == "page_b_1"

            # Captions in each Page's own language
            caption_a = db.scalar(
                select(Caption).where(Caption.media_id == media_a.id)
            )
            caption_b = db.scalar(
                select(Caption).where(Caption.media_id == media_b.id)
            )
            assert caption_a.language == "Roman Urdu"
            assert caption_b.language == "Norwegian"

            # Slots follow each Page's own posting times
            sched_a = db.scalar(
                select(Schedule).where(Schedule.media_file_id == media_a.id)
            )
            sched_b = db.scalar(
                select(Schedule).where(Schedule.media_file_id == media_b.id)
            )
            assert sched_a.scheduled_for.strftime("%H:%M") == "09:00"
            assert sched_b.scheduled_for.strftime("%H:%M") == "21:00"

        # And each was pushed to its own Page
        targets = {call["file"]: call["page_id"] for call in fake.calls}
        assert targets["a_photo.jpg"] == "page_a_1"
        assert targets["b_photo.jpg"] == "page_b_1"
