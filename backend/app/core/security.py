import base64
import hashlib
import re

from cryptography.fernet import Fernet, InvalidToken, MultiFernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from app.core.config import get_settings


# Fixed application-level salt for PBKDF2. The passphrase itself stays secret;
# the salt only prevents precomputed rainbow-table attacks on weak passphrases.
_KDF_SALT = b"autopost-studio.v1.key-derivation"
_KDF_ITERATIONS = 600_000
_derived_cache: dict[str, MultiFernet] = {}


class SecurityConfigurationError(RuntimeError):
    pass


def _secret_material() -> str:
    secret = get_settings().app_encryption_key.strip()
    if not secret:
        raise SecurityConfigurationError(
            "APP_ENCRYPTION_KEY must be configured before storing Meta credentials."
        )
    return secret


def _fernet() -> MultiFernet:
    """Return a MultiFernet that encrypts with a PBKDF2-derived key.

    Decryption also accepts the legacy single-pass SHA-256 derivation so
    secrets stored by older versions keep working. PBKDF2 is expensive by
    design, so the derived keys are cached per passphrase.
    """
    secret = _secret_material()
    cached = _derived_cache.get(secret)
    if cached is not None:
        return cached

    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=_KDF_SALT,
        iterations=_KDF_ITERATIONS,
    )
    strong_key = base64.urlsafe_b64encode(kdf.derive(secret.encode("utf-8")))
    legacy_key = base64.urlsafe_b64encode(
        hashlib.sha256(secret.encode("utf-8")).digest()
    )
    multi = MultiFernet([Fernet(strong_key), Fernet(legacy_key)])
    _derived_cache[secret] = multi
    return multi


def encrypt_secret(value: str) -> str:
    return _fernet().encrypt(value.encode("utf-8")).decode("ascii")


def decrypt_secret(value: str) -> str:
    try:
        return _fernet().decrypt(value.encode("ascii")).decode("utf-8")
    except InvalidToken as exc:
        raise SecurityConfigurationError(
            "Stored secret cannot be decrypted with APP_ENCRYPTION_KEY."
        ) from exc


def create_oauth_state(user_id: int) -> str:
    serializer = URLSafeTimedSerializer(_secret_material(), salt="meta-oauth-state")
    return serializer.dumps({"user_id": user_id})


def read_oauth_state(state: str) -> int:
    settings = get_settings()
    serializer = URLSafeTimedSerializer(_secret_material(), salt="meta-oauth-state")
    try:
        payload = serializer.loads(
            state, max_age=settings.oauth_state_max_age_seconds
        )
    except (BadSignature, SignatureExpired) as exc:
        raise ValueError("OAuth state is invalid or expired.") from exc
    return int(payload["user_id"])


TOKEN_PATTERNS = (
    re.compile(r"(?i)(access_token[\"'=:\s]+)([^&\s\",}]+)"),
    re.compile(r"(?i)(client_secret[\"'=:\s]+)([^&\s\",}]+)"),
    re.compile(r"(?i)(app_secret[\"'=:\s]+)([^&\s\",}]+)"),
    re.compile(r"(?i)(x-goog-api-key[\"'=:\s]+)([^&\s\",}]+)"),
    re.compile(r"(?i)(gemini_api_key[\"'=:\s]+)([^&\s\",}]+)"),
)


def mask_sensitive_text(value: str) -> str:
    masked = value
    for pattern in TOKEN_PATTERNS:
        masked = pattern.sub(r"\1***REDACTED***", masked)
    return masked


def mask_token(value: str | None) -> str | None:
    if not value:
        return None
    if len(value) <= 8:
        return "********"
    return f"{value[:4]}...{value[-4:]}"
