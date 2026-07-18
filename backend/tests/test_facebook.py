from urllib.parse import parse_qs, urlparse

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.api.routes import facebook as facebook_routes
from app.core.security import decrypt_secret
from app.db.session import SessionLocal
from app.main import app
from app.models.connected_page import ConnectedPage
from app.services.meta import UserToken


def _configure_meta(client: TestClient) -> None:
    response = client.put(
        "/settings/meta",
        json={"app_id": "123456789", "app_secret": "test-app-secret"},
    )
    assert response.status_code == 200
    assert response.json()["app_secret_configured"] is True
    assert "test-app-secret" not in response.text


def test_login_builds_official_meta_oauth_url() -> None:
    with TestClient(app) as client:
        _configure_meta(client)
        response = client.get("/auth/facebook/login", follow_redirects=False)

    assert response.status_code == 302
    parsed = urlparse(response.headers["location"])
    query = parse_qs(parsed.query)
    assert parsed.netloc == "www.facebook.com"
    assert parsed.path.endswith("/dialog/oauth")
    assert query["client_id"] == ["123456789"]
    assert query["redirect_uri"] == [
        "http://localhost:8000/auth/facebook/callback"
    ]
    scopes = set(query["scope"][0].split(","))
    assert "pages_show_list" in scopes
    assert "pages_manage_posts" in scopes
    assert query["state"][0]


def test_callback_connect_toggle_and_disconnect(monkeypatch) -> None:
    async def fake_exchange_code(self, code: str):
        assert code == "oauth-code"
        return UserToken(access_token="long-lived-user-token", expires_at=None)

    async def fake_managed_pages(db):
        return [
            {
                "id": "page-42",
                "name": "Test Facebook Page",
                "category": "Local business",
                "picture": {"data": {"url": "https://example.com/page.jpg"}},
                "access_token": "page-access-token-secret",
                "tasks": ["CREATE_CONTENT", "MODERATE"],
            }
        ]

    monkeypatch.setattr(
        facebook_routes.MetaClient, "exchange_code", fake_exchange_code
    )
    monkeypatch.setattr(facebook_routes, "_managed_pages", fake_managed_pages)

    with TestClient(app) as client:
        _configure_meta(client)
        login = client.get("/auth/facebook/login", follow_redirects=False)
        state = parse_qs(urlparse(login.headers["location"]).query)["state"][0]
        callback = client.get(
            "/auth/facebook/callback",
            params={"code": "oauth-code", "state": state},
            follow_redirects=False,
        )
        assert callback.status_code == 302
        assert "oauth=success" in callback.headers["location"]

        available = client.get("/facebook/pages")
        assert available.status_code == 200
        assert available.json()["available_pages"][0]["page_id"] == "page-42"
        assert "access_token" not in available.text

        connected = client.post(
            "/facebook/pages/connect", json={"page_id": "page-42"}
        )
        assert connected.status_code == 200
        assert connected.json()["connection_status"] == "active"
        assert connected.json()["posting_enabled"] is False
        assert "page-access-token-secret" not in connected.text

        toggled = client.patch(
            "/facebook/pages/page-42", json={"posting_enabled": True}
        )
        assert toggled.status_code == 200
        assert toggled.json()["posting_enabled"] is True

        disconnected = client.delete("/facebook/pages/page-42")
        assert disconnected.status_code == 204

    with SessionLocal() as db:
        page = db.scalar(
            select(ConnectedPage).where(
                ConnectedPage.meta_page_id == "page-42"
            )
        )
        assert page is not None
        assert page.page_access_token_encrypted is None
        assert page.connection_status == "disconnected"


def test_page_token_is_encrypted_at_rest(monkeypatch) -> None:
    async def fake_managed_pages(db):
        return [
            {
                "id": "page-encrypted",
                "name": "Encrypted Page",
                "access_token": "plain-page-token",
                "tasks": [],
            }
        ]

    monkeypatch.setattr(facebook_routes, "_managed_pages", fake_managed_pages)

    with TestClient(app) as client:
        response = client.post(
            "/facebook/pages/connect", json={"page_id": "page-encrypted"}
        )
        assert response.status_code == 200

    with SessionLocal() as db:
        page = db.scalar(
            select(ConnectedPage).where(
                ConnectedPage.meta_page_id == "page-encrypted"
            )
        )
        assert page is not None
        assert page.page_access_token_encrypted != "plain-page-token"
        assert decrypt_secret(page.page_access_token_encrypted) == "plain-page-token"
