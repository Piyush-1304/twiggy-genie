import os
import sys
import tempfile
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

# Configure an isolated temporary SQLite database BEFORE importing app modules
_TMP_DIR = tempfile.mkdtemp(prefix="twiggy_test_")
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_TMP_DIR) / 'test_twiggy.db'}"
os.environ["JWT_SECRET_KEY"] = "test-secret-key-for-pytest-only-1234567890"
os.environ["GEMINI_API_KEY"] = ""
os.environ["ENFORCE_OPEN_HOURS"] = "false"
os.environ["ORDER_AUTO_ADVANCE_SECONDS"] = "0"

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings

get_settings.cache_clear()

from app.database.seed import seed_database
from app.database.session import Base, SessionLocal, engine
from app.main import app


@pytest.fixture(scope="session")
def client():
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        seed_database(db)
    with TestClient(app) as tc:
        yield tc


@pytest.fixture
def make_eval_user(client: TestClient):
    def _create(
        *,
        diet: str = "veg",
        allergens: list[str] | None = None,
        city: str = "Bengaluru",
        budget: float | None = 500,
        address_lat: float | None = None,
        address_lng: float | None = None,
    ) -> dict:
        payload: dict = {
            "diet": diet,
            "allergens": allergens or [],
            "city": city,
        }
        if budget is not None:
            payload["budget"] = budget
        if address_lat is not None:
            payload["address_lat"] = address_lat
        if address_lng is not None:
            payload["address_lng"] = address_lng
        resp = client.post("/api/eval/token", json=payload)
        assert resp.status_code == 201, resp.text
        data = resp.json()
        return {
            **data,
            "headers": {"Authorization": f"Bearer {data['token']}"},
        }

    return _create
