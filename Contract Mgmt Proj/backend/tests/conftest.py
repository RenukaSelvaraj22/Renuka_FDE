"""Tests run against a dedicated `clm_test` database on the same server, re-seeded per session."""
import os
import tempfile

import psycopg

BASE = os.environ.get("TEST_DATABASE_SERVER", "postgresql://clm:clm@db:5432")
os.environ["DATABASE_URL"] = BASE.replace("postgresql://", "postgresql+psycopg://") + "/clm_test"
os.environ["DOCUMENT_STORE_PATH"] = tempfile.mkdtemp(prefix="clm_docs_")

with psycopg.connect(f"{BASE}/clm", autocommit=True) as conn:
    if not conn.execute("SELECT 1 FROM pg_database WHERE datname = 'clm_test'").fetchone():
        conn.execute("CREATE DATABASE clm_test")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.core.database import SessionLocal  # noqa: E402
from app.db.init_db import init_db  # noqa: E402
from app.db.seed import seed  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def seeded_db():
    init_db(reset=True)
    with SessionLocal() as db:
        seed(db)


@pytest.fixture(scope="session")
def client():
    return TestClient(app)


@pytest.fixture(scope="session")
def as_user(client):
    tokens: dict[str, str] = {}

    def _headers(email_prefix: str) -> dict:
        if email_prefix not in tokens:
            email = next(u["email"] for u in client.get("/api/auth/demo-users").json() if u["email"].startswith(email_prefix))
            tokens[email_prefix] = client.post("/api/auth/login", json={"email": email, "password": "demo"}).json()["access_token"]
        return {"Authorization": f"Bearer {tokens[email_prefix]}"}

    return _headers
