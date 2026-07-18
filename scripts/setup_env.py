"""Create backend/.env from the example with a secure random encryption key.

Safe to run repeatedly: it never overwrites an existing backend/.env,
because the encryption key must stay the same once secrets are stored.
"""

import secrets
from pathlib import Path


def main() -> None:
    root = Path(__file__).resolve().parent.parent
    env_path = root / "backend" / ".env"
    example_path = root / "backend" / ".env.example"

    if env_path.exists():
        print(f"OK: {env_path} already exists (keeping your encryption key).")
        return

    content = example_path.read_text(encoding="utf-8")
    key = secrets.token_urlsafe(48)
    content = content.replace(
        "APP_ENCRYPTION_KEY=replace-with-a-long-random-secret",
        f"APP_ENCRYPTION_KEY={key}",
    )
    env_path.write_text(content, encoding="utf-8")
    print(f"Created {env_path} with a fresh encryption key.")
    print("IMPORTANT: back this file up. If you lose the key, saved tokens")
    print("cannot be decrypted and you must reconnect Facebook.")


if __name__ == "__main__":
    main()
