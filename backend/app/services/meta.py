from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import urlencode

import httpx

from app.core.config import get_settings


META_PERMISSIONS = [
    "pages_show_list",
    "pages_read_engagement",
    "pages_manage_posts",
    "pages_manage_metadata",
    "read_insights",
]


class MetaApiError(RuntimeError):
    pass


@dataclass
class UserToken:
    access_token: str
    expires_at: datetime | None


class MetaClient:
    def __init__(self, app_id: str, app_secret: str):
        settings = get_settings()
        self.app_id = app_id
        self.app_secret = app_secret
        self.version = settings.meta_graph_api_version
        self.redirect_uri = settings.meta_redirect_uri
        self.graph_base = f"https://graph.facebook.com/{self.version}"

    def authorization_url(self, state: str) -> str:
        query = urlencode(
            {
                "client_id": self.app_id,
                "redirect_uri": self.redirect_uri,
                "state": state,
                "scope": ",".join(META_PERMISSIONS),
                "response_type": "code",
            }
        )
        return f"https://www.facebook.com/{self.version}/dialog/oauth?{query}"

    async def exchange_code(self, code: str) -> UserToken:
        short_lived = await self._get(
            "/oauth/access_token",
            params={
                "client_id": self.app_id,
                "client_secret": self.app_secret,
                "redirect_uri": self.redirect_uri,
                "code": code,
            },
        )
        short_token = short_lived.get("access_token")
        if not short_token:
            raise MetaApiError("Meta did not return a user access token.")

        long_lived = await self._get(
            "/oauth/access_token",
            params={
                "grant_type": "fb_exchange_token",
                "client_id": self.app_id,
                "client_secret": self.app_secret,
                "fb_exchange_token": short_token,
            },
        )
        access_token = long_lived.get("access_token", short_token)
        expires_in = long_lived.get("expires_in") or short_lived.get("expires_in")
        expires_at = (
            datetime.now(UTC) + timedelta(seconds=int(expires_in))
            if expires_in
            else None
        )
        return UserToken(access_token=access_token, expires_at=expires_at)

    async def fetch_page_overview(
        self, page_id: str, page_access_token: str
    ) -> dict[str, Any]:
        """Follower count plus 28-day impressions/engagement when available.

        Insights metrics vary by Page type and can be denied for small
        Pages; failures there degrade gracefully to follower data only.
        """
        overview: dict[str, Any] = {}
        base = await self._get(
            f"/{page_id}",
            params={
                "access_token": page_access_token,
                "fields": "name,followers_count,fan_count",
            },
        )
        overview["followers"] = int(
            base.get("followers_count") or base.get("fan_count") or 0
        )
        try:
            insights = await self._get(
                f"/{page_id}/insights",
                params={
                    "access_token": page_access_token,
                    "metric": "page_impressions_unique,page_post_engagements,page_video_views",
                    "period": "days_28",
                },
            )
            for row in insights.get("data", []):
                values = row.get("values") or []
                latest = values[-1].get("value", 0) if values else 0
                overview[row.get("name", "")] = int(latest or 0)
        except MetaApiError:
            pass
        return overview

    async def fetch_pages(self, user_access_token: str) -> list[dict[str, Any]]:
        result = await self._get(
            "/me/accounts",
            params={
                "access_token": user_access_token,
                "fields": "id,name,category,picture{url},access_token,tasks",
                "limit": 100,
            },
        )
        return list(result.get("data", []))

    async def _get(self, path: str, params: dict[str, Any]) -> dict[str, Any]:
        try:
            async with httpx.AsyncClient(timeout=20.0) as client:
                response = await client.get(f"{self.graph_base}{path}", params=params)
            data = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise MetaApiError("Unable to communicate with Meta Graph API.") from exc

        if response.is_error or "error" in data:
            error = data.get("error", {})
            message = error.get("message", "Meta Graph API request failed.")
            code = error.get("code")
            raise MetaApiError(f"{message} (code: {code})")
        return data

    async def create_scheduled_photo_post(
        self,
        page_id: str,
        page_access_token: str,
        file_path: str,
        caption: str,
        scheduled_publish_time: int | None = None,
    ) -> dict[str, Any]:
        """Upload a photo to a Page.

        When scheduled_publish_time is given the post is created unpublished
        and Facebook's own servers publish it at that time - the local
        machine can be offline.
        """
        data: dict[str, Any] = {
            "access_token": page_access_token,
            "caption": caption,
        }
        if scheduled_publish_time is not None:
            data["published"] = "false"
            data["scheduled_publish_time"] = str(scheduled_publish_time)
        return await self._post_file(
            f"{self.graph_base}/{page_id}/photos",
            data=data,
            file_field="source",
            file_path=file_path,
        )

    async def create_scheduled_video_post(
        self,
        page_id: str,
        page_access_token: str,
        file_path: str,
        caption: str,
        scheduled_publish_time: int | None = None,
    ) -> dict[str, Any]:
        """Upload a video to a Page, optionally scheduled server-side."""
        data: dict[str, Any] = {
            "access_token": page_access_token,
            "description": caption,
        }
        if scheduled_publish_time is not None:
            data["published"] = "false"
            data["scheduled_publish_time"] = str(scheduled_publish_time)
        video_base = f"https://graph-video.facebook.com/{self.version}"
        return await self._post_file(
            f"{video_base}/{page_id}/videos",
            data=data,
            file_field="source",
            file_path=file_path,
        )

    async def _post_file(
        self,
        url: str,
        data: dict[str, Any],
        file_field: str,
        file_path: str,
    ) -> dict[str, Any]:
        from pathlib import Path as _Path

        source = _Path(file_path)
        if not source.is_file():
            raise MetaApiError(f"Media file is missing on disk: {source.name}")
        try:
            with source.open("rb") as handle:
                files = {file_field: (source.name, handle)}
                async with httpx.AsyncClient(timeout=300.0) as client:
                    response = await client.post(url, data=data, files=files)
            payload = response.json()
        except (httpx.HTTPError, ValueError, OSError) as exc:
            raise MetaApiError("Unable to upload media to Meta Graph API.") from exc

        if response.is_error or "error" in payload:
            error = payload.get("error", {})
            message = error.get("message", "Meta Graph API upload failed.")
            code = error.get("code")
            raise MetaApiError(f"{message} (code: {code})")
        return payload
