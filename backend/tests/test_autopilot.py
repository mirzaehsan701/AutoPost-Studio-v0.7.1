from datetime import datetime, timedelta
from pathlib import Path

from fastapi.testclient import TestClient

from app.core.security import encrypt_secret
from app.db.session import SessionLocal
from app.main import app
from app.models.connected_page import ConnectedPage
from app.services.autopilot import next_slots
from app.services import autopilot as autopilot_service
from app.services.meta import MetaApiError


def _folders(tmp_path: Path) -> dict[str, str]:
    values = {}
    for name in ("images", "videos", "posted", "failed"):
        folder = tmp_path / name
        folder.mkdir()
        values[f"{name.removesuffix('s')}_folder_path"] = str(folder)
    return values


def _make_active_page(page_id: str = "111222333") -> None:
    with SessionLocal() as db:
        page = ConnectedPage(
            user_id=1,
            meta_page_id=page_id,
            page_name="Demo Page",
            page_access_token_encrypted=encrypt_secret("fake-page-token"),
            connection_status="active",
            posting_enabled=True,
            is_active=True,
        )
        db.add(page)
        db.commit()


class FakeMetaClient:
    def __init__(self, fail_names: set[str] | None = None) -> None:
        self.calls: list[dict] = []
        self.fail_names = fail_names or set()

    async def create_scheduled_photo_post(
        self, page_id, token, file_path, caption, scheduled_publish_time=None
    ):
        name = Path(file_path).name
        self.calls.append(
            {
                "kind": "photo",
                "page_id": page_id,
                "file": name,
                "caption": caption,
                "scheduled": scheduled_publish_time,
            }
        )
        if name in self.fail_names:
            raise MetaApiError("Simulated Graph API failure.")
        return {"id": f"photo_{len(self.calls)}", "post_id": f"{page_id}_{len(self.calls)}"}

    async def create_scheduled_video_post(
        self, page_id, token, file_path, caption, scheduled_publish_time=None
    ):
        name = Path(file_path).name
        self.calls.append(
            {
                "kind": "video",
                "page_id": page_id,
                "file": name,
                "caption": caption,
                "scheduled": scheduled_publish_time,
            }
        )
        return {"id": f"video_{len(self.calls)}"}


def test_next_slots_respect_min_lead_and_daily_times() -> None:
    now = datetime.now().astimezone().replace(microsecond=0)
    slots = next_slots(["10:00", "14:00", "18:00"], count=6, taken=set(), now=now)
    assert len(slots) == 6
    assert all(slot >= now + timedelta(minutes=12) for slot in slots)
    assert slots == sorted(slots)
    assert all(slot.strftime("%H:%M") in {"10:00", "14:00", "18:00"} for slot in slots)
    # No duplicate slots
    assert len(set(slots)) == 6


def test_autopilot_full_cycle_pushes_scheduled_posts(
    tmp_path: Path, monkeypatch
) -> None:
    folders = _folders(tmp_path)
    image_folder = Path(folders["image_folder_path"])
    for index in range(3):
        (image_folder / f"batch_photo_{index}.jpg").write_bytes(
            f"unique-photo-{index}-{tmp_path}".encode()
        )
    (Path(folders["video_folder_path"]) / "clip.mp4").write_bytes(
        f"unique-video-{tmp_path}".encode()
    )

    fake = FakeMetaClient()
    with TestClient(app) as client:
        _make_active_page()
        assert client.put("/media/settings", json=folders).status_code == 200
        saved = client.put(
            "/schedule/settings",
            json={
                "enabled": False,
                "posting_times": ["09:00", "13:00", "17:00"],
                "default_page_id": "111222333",
                "auto_caption": True,
            },
        )
        assert saved.status_code == 200
        assert saved.json()["enabled"] is False

        # Run one AutoPilot cycle with the fake client injected.
        import asyncio

        with SessionLocal() as db:
            result = asyncio.run(autopilot_service.run_autopilot(db, client=fake))

        assert result.scanned_added == 4
        assert result.captions_generated == 4  # mock captions, no Gemini key
        assert result.planned == 4
        assert result.pushed == 4
        assert result.failed == 0

        kinds = sorted(call["kind"] for call in fake.calls)
        assert kinds == ["photo", "photo", "photo", "video"]
        assert all(call["scheduled"] is not None for call in fake.calls)
        assert all(call["caption"] for call in fake.calls)

        # Files moved to the posted folder
        posted = list(Path(folders["posted_folder_path"]).iterdir())
        assert len(posted) == 4
        assert not list(image_folder.iterdir())

        upcoming = client.get("/schedule/upcoming").json()
        pushed_items = [i for i in upcoming if i["status"] == "pushed"]
        assert len(pushed_items) >= 4

        history = client.get("/history").json()
        scheduled = [h for h in history if h["status"] == "scheduled_on_facebook"]
        assert len(scheduled) >= 4
        assert all(h["meta_post_id"] for h in scheduled)


def test_autopilot_moves_failed_uploads_to_failed_folder(
    tmp_path: Path,
) -> None:
    folders = _folders(tmp_path)
    image_folder = Path(folders["image_folder_path"])
    (image_folder / "will_fail.jpg").write_bytes(
        f"fail-photo-{tmp_path}".encode()
    )

    fake = FakeMetaClient(fail_names={"will_fail.jpg"})
    with TestClient(app) as client:
        _make_active_page(page_id="999888777")
        assert client.put("/media/settings", json=folders).status_code == 200
        client.put(
            "/schedule/settings",
            json={
                "enabled": False,
                "posting_times": ["11:00"],
                "default_page_id": "999888777",
                "auto_caption": True,
            },
        )

        import asyncio

        # First two cycles: the push fails but stays planned for retry.
        for attempt in (1, 2):
            with SessionLocal() as db:
                result = asyncio.run(autopilot_service.run_autopilot(db, client=fake))
            assert result.failed == 0
            assert any("will retry" in e for e in result.errors)

        # Third cycle: retry limit reached, item finally fails.
        with SessionLocal() as db:
            result = asyncio.run(autopilot_service.run_autopilot(db, client=fake))

        assert result.failed == 1
        failed_files = list(Path(folders["failed_folder_path"]).iterdir())
        assert [f.name for f in failed_files] == ["will_fail.jpg"]

        history = client.get("/history").json()
        failures = [h for h in history if h["status"] == "failed"]
        assert any("Simulated Graph API failure" in (h["error_message"] or "") for h in failures)
