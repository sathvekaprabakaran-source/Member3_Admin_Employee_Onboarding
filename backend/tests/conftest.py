import os
import sys
from pathlib import Path

# Add backend/ to sys.path
BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

# Use isolated test SQLite database & temp storage before importing app
TEST_DB = BACKEND_DIR / "tests" / "test_member3.db"
TEST_STORAGE = BACKEND_DIR / "tests" / "test_storage"
if TEST_DB.exists():
    TEST_DB.unlink()

os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB.as_posix()}"
os.environ["STORAGE_DIR"] = str(TEST_STORAGE)
os.environ["SEED_SAMPLE_DATA"] = "true"
os.environ["USE_MOCK_INTEGRATIONS"] = "true"
os.environ["JWT_SECRET_KEY"] = "test-secret-key-for-pytest-only-do-not-use-in-prod-123456"

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture(scope="session")
def client():
    TEST_STORAGE.mkdir(parents=True, exist_ok=True)
    with TestClient(app) as c:
        yield c
    # Cleanup test artifacts after session
    if TEST_DB.exists():
        try:
            TEST_DB.unlink()
        except OSError:
            pass


def get_auth_headers(client: TestClient, email: str, password: str):
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, f"Login failed for {email}: {resp.text}"
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
