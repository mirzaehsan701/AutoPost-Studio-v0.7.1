import base64
import hashlib
from pathlib import Path

from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from app.core.security import decrypt_secret, encrypt_secret
from app.main import app


def _folders(tmp_path: Path) -> dict[str, str]:
    values = {}
    for name in ("images", "videos", "posted", "failed"):
        folder = tmp_path / name
        folder.mkdir()
        values[f"{name.removesuffix('s')}_folder_path"] = str(folder)
    return values


def test_untrusted_host_header_is_rejected() -> None:
    with TestClient(app) as client:
        response = client.get("/health", headers={"Host": "evil.example.com"})
        assert response.status_code == 403

        response = client.get("/health", headers={"Host": "localhost:8000"})
        assert response.status_code == 200


def test_scan_flags_missing_files(tmp_path: Path) -> None:
    folders = _folders(tmp_path)
    image = Path(folders["image_folder_path"]) / "gone-soon.jpg"
    image.write_bytes(b"missing-test-content")

    with TestClient(app) as client:
        assert client.put("/media/settings", json=folders).status_code == 200

        first = client.post("/media/scan").json()
        assert first["added"] == 1

        image.unlink()
        second = client.post("/media/scan").json()
        assert second["removed"] == 1

        queue = client.get("/media/queue").json()
        item = next(i for i in queue if i["filename"] == "gone-soon.jpg")
        assert item["status"] == "missing"


def test_scan_relinks_renamed_files(tmp_path: Path) -> None:
    folders = _folders(tmp_path)
    image_folder = Path(folders["image_folder_path"])
    original = image_folder / "before-rename.jpg"
    original.write_bytes(b"rename-test-content")

    with TestClient(app) as client:
        assert client.put("/media/settings", json=folders).status_code == 200
        assert client.post("/media/scan").json()["added"] == 1

        renamed = image_folder / "after-rename.jpg"
        original.rename(renamed)

        result = client.post("/media/scan").json()
        assert result["removed"] == 0

        queue = client.get("/media/queue").json()
        matching = [
            i for i in queue if i["filename"] in ("before-rename.jpg", "after-rename.jpg")
        ]
        assert len(matching) == 1
        assert matching[0]["filename"] == "after-rename.jpg"
        assert matching[0]["status"] != "missing"


def test_legacy_sha256_encrypted_secrets_still_decrypt() -> None:
    passphrase = "phase-2-test-encryption-key"
    legacy_key = base64.urlsafe_b64encode(
        hashlib.sha256(passphrase.encode("utf-8")).digest()
    )
    legacy_token = Fernet(legacy_key).encrypt(b"old-secret").decode("ascii")

    assert decrypt_secret(legacy_token) == "old-secret"

    fresh = encrypt_secret("new-secret")
    assert decrypt_secret(fresh) == "new-secret"


def test_dashboard_password_protects_everything(monkeypatch) -> None:
    from app.core.config import get_settings
    import base64

    settings = get_settings()
    monkeypatch.setattr(settings, "dashboard_password", "test-secret-123")

    with TestClient(app) as client:
        # Health stays open for uptime monitors
        assert client.get("/health").status_code == 200
        # API is locked without the password
        denied = client.get("/media/queue")
        assert denied.status_code == 401
        assert "WWW-Authenticate" in denied.headers
        # Wrong password stays locked
        bad = base64.b64encode(b"admin:wrong").decode()
        assert (
            client.get("/media/queue", headers={"Authorization": f"Basic {bad}"})
            .status_code
            == 401
        )
        # Correct password unlocks
        good = base64.b64encode(b"admin:test-secret-123").decode()
        assert (
            client.get("/media/queue", headers={"Authorization": f"Basic {good}"})
            .status_code
            == 200
        )
