from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import decrypt_secret, encrypt_secret
from app.models.app_setting import AppSetting


META_APP_ID_KEY = "meta_app_id"
META_APP_SECRET_KEY = "meta_app_secret"
META_USER_TOKEN_KEY = "meta_user_access_token"
META_USER_TOKEN_EXPIRY_KEY = "meta_user_token_expiry"
IMAGE_FOLDER_PATH_KEY = "image_folder_path"
VIDEO_FOLDER_PATH_KEY = "video_folder_path"
POSTED_FOLDER_PATH_KEY = "posted_folder_path"
FAILED_FOLDER_PATH_KEY = "failed_folder_path"
GEMINI_API_KEY_KEY = "gemini_api_key"
DEFAULT_CAPTION_LANGUAGE_KEY = "default_caption_language"
DEFAULT_CAPTION_TONE_KEY = "default_caption_tone"
DEFAULT_HASHTAG_COUNT_KEY = "default_hashtag_count"

MEDIA_FOLDER_KEYS = (
    IMAGE_FOLDER_PATH_KEY,
    VIDEO_FOLDER_PATH_KEY,
    POSTED_FOLDER_PATH_KEY,
    FAILED_FOLDER_PATH_KEY,
)


def get_setting(db: Session, key: str) -> AppSetting | None:
    return db.scalar(select(AppSetting).where(AppSetting.key == key))


def set_setting(
    db: Session,
    key: str,
    value: str,
    *,
    encrypted: bool = False,
    description: str | None = None,
) -> AppSetting:
    setting = get_setting(db, key)
    stored_value = encrypt_secret(value) if encrypted else value
    if setting is None:
        setting = AppSetting(
            key=key,
            value=stored_value,
            value_type="encrypted" if encrypted else "string",
            description=description,
        )
        db.add(setting)
    else:
        setting.value = stored_value
        setting.value_type = "encrypted" if encrypted else "string"
        setting.description = description
    return setting


def delete_setting(db: Session, key: str) -> None:
    setting = get_setting(db, key)
    if setting is not None:
        db.delete(setting)


def get_plain_setting(db: Session, key: str) -> str | None:
    setting = get_setting(db, key)
    if setting is None:
        return None
    if setting.value_type == "encrypted":
        return decrypt_secret(setting.value)
    return setting.value


def get_meta_credentials(db: Session) -> tuple[str, str]:
    settings = get_settings()
    app_id = get_plain_setting(db, META_APP_ID_KEY) or settings.meta_app_id
    app_secret = (
        get_plain_setting(db, META_APP_SECRET_KEY) or settings.meta_app_secret
    )
    return app_id.strip(), app_secret.strip()


def get_gemini_api_key(db: Session) -> str:
    settings = get_settings()
    return (
        get_plain_setting(db, GEMINI_API_KEY_KEY) or settings.gemini_api_key
    ).strip()
