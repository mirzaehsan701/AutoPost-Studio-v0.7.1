import os
from pathlib import Path


TEST_DB = Path(__file__).parent / "test_autopost.db"
if TEST_DB.exists():
    TEST_DB.unlink()

os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB.as_posix()}"
os.environ["APP_ENCRYPTION_KEY"] = "phase-2-test-encryption-key"
os.environ["META_GRAPH_API_VERSION"] = "v25.0"
os.environ["META_REDIRECT_URI"] = (
    "http://localhost:8000/auth/facebook/callback"
)
os.environ["MEDIA_WATCHDOG_ENABLED"] = "false"
os.environ["ALLOWED_HOSTS"] = "localhost,127.0.0.1,testserver"
