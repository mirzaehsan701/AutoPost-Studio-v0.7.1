import asyncio
import hashlib
import json

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.api.routes import captions as caption_routes
from app.core.security import decrypt_secret
from app.db.session import SessionLocal
from app.main import app
from app.models.app_setting import AppSetting
from app.models.media_file import MediaFile
from app.schemas.caption import CaptionGenerateRequest
from app.services.app_settings import GEMINI_API_KEY_KEY
from app.services import gemini
from app.services.gemini import estimate_cost, generate_caption


def _create_media(filename: str, file_hash: str) -> int:
    normalized_hash = hashlib.sha256(file_hash.encode("utf-8")).hexdigest()
    with SessionLocal() as db:
        item = MediaFile(
            user_id=1,
            filename=filename,
            storage_path=f"C:/test-media/{filename}",
            original_path=f"C:/test-media/{filename}",
            media_type="image",
            mime_type="image/jpeg",
            size_bytes=128,
            folder_name="test-media",
            file_hash=normalized_hash,
            status="queued",
        )
        db.add(item)
        db.commit()
        db.refresh(item)
        return item.id


def test_mock_caption_generate_get_edit_and_regenerate(monkeypatch) -> None:
    monkeypatch.setattr(caption_routes, "get_gemini_api_key", lambda db: "")

    with TestClient(app) as client:
        media_id = _create_media(
            "summer-product-launch.jpg",
            "caption-test-hash-000000000000000000000000000000000000000000000",
        )
        payload = {
            "language": "Roman Urdu",
            "tone": "Product promotion",
            "hashtag_count": 6,
            "user_topic": "Summer collection launch",
            "brand_tone": "Friendly and confident",
            "user_notes": "Invite customers to explore the new collection.",
        }
        generated = client.post(
            f"/captions/generate/{media_id}", json=payload
        )
        assert generated.status_code == 200
        body = generated.json()
        assert body["provider"] == "mock"
        assert body["language"] == "Roman Urdu"
        assert len(body["variations"]) == 5
        assert len(body["hashtags"]) == 6
        assert body["detected_category"] == "Product"
        assert body["estimated_cost_usd"] == 0
        assert body["total_tokens"] > 0
        assert body["cta"] in body["selected_caption"]

        duplicate_generate = client.post(
            f"/captions/generate/{media_id}", json=payload
        )
        assert duplicate_generate.status_code == 409

        fetched = client.get(f"/captions/{media_id}")
        assert fetched.status_code == 200
        assert fetched.json()["id"] == body["id"]

        edited = client.patch(
            f"/captions/{body['id']}",
            json={"selected_caption": "Final edited Facebook Page caption."},
        )
        assert edited.status_code == 200
        assert edited.json()["selected_caption"] == (
            "Final edited Facebook Page caption."
        )

        regenerated = client.post(
            f"/captions/regenerate/{media_id}",
            json={**payload, "language": "Norwegian", "hashtag_count": 3},
        )
        assert regenerated.status_code == 200
        assert regenerated.json()["id"] == body["id"]
        assert regenerated.json()["language"] == "Norwegian"
        assert len(regenerated.json()["hashtags"]) == 3

        queue_item = next(
            item
            for item in client.get("/media/queue").json()
            if item["id"] == media_id
        )
        assert queue_item["caption_status"] == "saved"
        assert queue_item["status"] == "ready"


def test_caption_settings_encrypt_key_and_save_defaults() -> None:
    with TestClient(app) as client:
        response = client.put(
            "/settings/captions",
            json={
                "gemini_api_key": "gemini-secret-test-key",
                "default_language": "Urdu",
                "default_tone": "Emotional",
                "default_hashtag_count": 7,
            },
        )
        assert response.status_code == 200
        body = response.json()
        assert body["api_key_configured"] is True
        assert "gemini-secret-test-key" not in response.text
        assert body["default_language"] == "Urdu"
        assert body["default_tone"] == "Emotional"
        assert body["default_hashtag_count"] == 7

    with SessionLocal() as db:
        setting = db.scalar(
            select(AppSetting).where(AppSetting.key == GEMINI_API_KEY_KEY)
        )
        assert setting is not None
        assert setting.value != "gemini-secret-test-key"
        assert decrypt_secret(setting.value) == "gemini-secret-test-key"
        db.delete(setting)
        db.commit()


def test_gemini_cost_estimate() -> None:
    assert estimate_cost(1_000_000, 1_000_000) == 0.5
    assert estimate_cost(1000, 500) == 0.0003


def test_gemini_structured_api_response(monkeypatch) -> None:
    captured = {}
    generated_payload = {
        "short_caption": "Short caption",
        "medium_caption": "Medium caption",
        "long_caption": "Long caption",
        "variations": [f"Variation {index}" for index in range(1, 6)],
        "hashtags": ["#One", "#Two", "#Three"],
        "cta": "Join the conversation.",
        "detected_category": "General",
    }

    class FakeResponse:
        is_error = False

        @staticmethod
        def json():
            return {
                "candidates": [
                    {
                        "content": {
                            "parts": [{"text": json.dumps(generated_payload)}]
                        }
                    }
                ],
                "usageMetadata": {
                    "promptTokenCount": 1000,
                    "candidatesTokenCount": 500,
                    "totalTokenCount": 1500,
                },
            }

    class FakeClient:
        def __init__(self, timeout):
            captured["timeout"] = timeout

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, traceback):
            return False

        async def post(self, endpoint, headers, json):
            captured["endpoint"] = endpoint
            captured["headers"] = headers
            captured["body"] = json
            return FakeResponse()

    monkeypatch.setattr(gemini.httpx, "AsyncClient", FakeClient)
    media = MediaFile(
        id=999,
        user_id=1,
        filename="general-update.jpg",
        storage_path="C:/general-update.jpg",
        original_path="C:/general-update.jpg",
        media_type="image",
        mime_type="image/jpeg",
        size_bytes=10,
        folder_name="test",
        file_hash="f" * 64,
        status="queued",
    )
    request = CaptionGenerateRequest(hashtag_count=3)
    result = asyncio.run(generate_caption(media, request, "secret-api-key"))

    assert result.provider == "gemini"
    assert result.model_name == "gemini-2.5-flash-lite"
    assert result.total_tokens == 1500
    assert result.estimated_cost_usd == 0.0003
    assert captured["headers"]["x-goog-api-key"] == "secret-api-key"
    assert "secret-api-key" not in json.dumps(captured["body"])
    assert captured["body"]["generationConfig"]["responseMimeType"] == (
        "application/json"
    )
