from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from pydantic import BaseModel, Field


BACKEND_DIR = Path(__file__).resolve().parents[2]
load_dotenv(BACKEND_DIR / ".env")


class Settings(BaseModel):
    app_name: str = Field(default="AutoPost Studio API")
    app_env: str = Field(default="development")
    app_version: str = Field(default="0.7.0")
    debug: bool = Field(default=False)
    database_url: str = Field(
        default=f"sqlite:///{(BACKEND_DIR / 'data' / 'autopost.db').as_posix()}"
    )
    frontend_url: str = Field(default="http://localhost:5173")
    allowed_hosts: str = Field(default="localhost,127.0.0.1")
    # When set, the whole app (dashboard + API) requires this password
    # via HTTP Basic auth. Leave empty for local desktop use.
    dashboard_password: str = Field(default="")
    log_level: str = Field(default="INFO")
    meta_graph_api_version: str = Field(default="v25.0")
    meta_app_id: str = Field(default="")
    meta_app_secret: str = Field(default="")
    meta_redirect_uri: str = Field(
        default="http://localhost:8000/auth/facebook/callback"
    )
    app_encryption_key: str = Field(default="")
    oauth_state_max_age_seconds: int = Field(default=600)
    media_watchdog_enabled: bool = Field(default=True)
    media_watchdog_debounce_seconds: float = Field(default=1.0)
    gemini_api_key: str = Field(default="")
    gemini_model: str = Field(default="gemini-2.5-flash-lite")

    @classmethod
    def from_environment(cls) -> "Settings":
        import os

        values = {}
        for field_name in cls.model_fields:
            env_name = field_name.upper()
            if env_name in os.environ:
                values[field_name] = os.environ[env_name]
        return cls.model_validate(values)

    @property
    def allowed_host_names(self) -> list[str]:
        return [host.strip().lower() for host in self.allowed_hosts.split(",") if host.strip()]

    @property
    def cors_origins(self) -> list[str]:
        return [origin.strip() for origin in self.frontend_url.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings.from_environment()
