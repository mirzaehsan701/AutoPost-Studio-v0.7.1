from pathlib import Path
import time

from fastapi.testclient import TestClient
from sqlalchemy import select
from watchdog.observers import Observer

from app.db.session import SessionLocal
from app.main import app
from app.models.connected_page import ConnectedPage
from app.models.media_file import MediaFile
from app.services.media import MediaEventHandler


def _folders(tmp_path: Path) -> dict[str, str]:
    values = {}
    for name in ("images", "videos", "posted", "failed"):
        folder = tmp_path / name
        folder.mkdir()
        values[f"{name.removesuffix('s')}_folder_path"] = str(folder)
    return {
        "image_folder_path": values["image_folder_path"],
        "video_folder_path": values["video_folder_path"],
        "posted_folder_path": values["posted_folder_path"],
        "failed_folder_path": values["failed_folder_path"],
    }


def test_scan_adds_supported_files_and_ignores_duplicates(tmp_path: Path) -> None:
    folders = _folders(tmp_path)
    image_folder = Path(folders["image_folder_path"])
    video_folder = Path(folders["video_folder_path"])

    (image_folder / "campaign.jpg").write_bytes(b"unique-image-content")
    (image_folder / "duplicate.png").write_bytes(b"same-content")
    (video_folder / "duplicate.mp4").write_bytes(b"same-content")
    (video_folder / "launch.mov").write_bytes(b"unique-video-content")
    (image_folder / "notes.txt").write_text("unsupported", encoding="utf-8")

    with TestClient(app) as client:
        saved = client.put("/media/settings", json=folders)
        assert saved.status_code == 200
        assert saved.json()["watcher_running"] is False

        scan = client.post("/media/scan")
        assert scan.status_code == 200
        result = scan.json()
        assert result["scanned"] == 5
        assert result["added"] == 3
        assert result["duplicates"] == 1
        assert result["unsupported"] == 1

        second_scan = client.post("/media/scan")
        assert second_scan.status_code == 200
        assert second_scan.json()["added"] == 0
        assert second_scan.json()["duplicates"] == 4

        queue = client.get("/media/queue")
        assert queue.status_code == 200
        items = queue.json()
        hashes = [item["file_hash"] for item in items]
        assert len(hashes) == len(set(hashes))
        assert all(len(file_hash) == 64 for file_hash in hashes)
        assert {item["media_type"] for item in items} == {"image", "video"}


def test_media_detail_update_assignment_stats_and_delete(tmp_path: Path) -> None:
    folders = _folders(tmp_path)
    image_folder = Path(folders["image_folder_path"])
    (image_folder / "assign-me.webp").write_bytes(b"assignable-image")

    with SessionLocal() as db:
        page = ConnectedPage(
            user_id=1,
            meta_page_id="media-page-1",
            page_name="Media Test Page",
            page_access_token_encrypted="test-encrypted-token",
            connection_status="active",
            is_active=True,
        )
        db.add(page)
        db.commit()

    with TestClient(app) as client:
        assert client.put("/media/settings", json=folders).status_code == 200
        assert client.post("/media/scan").status_code == 200
        item = next(
            entry
            for entry in client.get("/media/queue").json()
            if entry["filename"] == "assign-me.webp"
        )

        detail = client.get(f"/media/{item['id']}")
        assert detail.status_code == 200
        assert detail.json()["status"] == "queued"

        updated = client.patch(
            f"/media/{item['id']}",
            json={"status": "ready", "assigned_page_id": "media-page-1"},
        )
        assert updated.status_code == 200
        assert updated.json()["status"] == "ready"
        assert updated.json()["assigned_page"]["page_name"] == "Media Test Page"

        stats = client.get("/media/stats")
        assert stats.status_code == 200
        assert stats.json()["queue_count"] >= 1
        assert stats.json()["new_media_detected_count"] >= 1

        removed = client.delete(f"/media/{item['id']}")
        assert removed.status_code == 204
        assert client.get(f"/media/{item['id']}").status_code == 404
        assert (image_folder / "assign-me.webp").exists()


def test_folder_settings_reject_missing_directories(tmp_path: Path) -> None:
    missing = tmp_path / "missing"
    payload = {
        "image_folder_path": str(missing),
        "video_folder_path": str(missing / "videos"),
        "posted_folder_path": str(missing / "posted"),
        "failed_folder_path": str(missing / "failed"),
    }
    with TestClient(app) as client:
        response = client.put("/media/settings", json=payload)

    assert response.status_code == 400
    assert "does not exist" in response.json()["detail"]


def test_watchdog_event_adds_new_supported_file(tmp_path: Path) -> None:
    watched = tmp_path / "watched"
    watched.mkdir()
    observer = Observer()
    observer.schedule(MediaEventHandler(), str(watched), recursive=True)
    observer.start()
    try:
        target = watched / "watchdog-detected.jpeg"
        target.write_bytes(b"watchdog-unique-content")
        deadline = time.monotonic() + 8
        detected = False
        while time.monotonic() < deadline:
            with SessionLocal() as db:
                detected = (
                    db.scalar(
                        select(MediaFile.id).where(
                            MediaFile.filename == target.name
                        )
                    )
                    is not None
                )
            if detected:
                break
            time.sleep(0.25)
        assert detected is True
    finally:
        observer.stop()
        observer.join(timeout=5)
