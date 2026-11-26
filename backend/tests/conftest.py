"""
Test setup: every test run uses a fresh temporary database and the offline "hash" embeddings,
so tests are fast and need no internet. Set TEST_DATABASE_URL to run against PostgreSQL.
"""
import os
import tempfile

_tmp = tempfile.mkdtemp()
os.environ["DATABASE_URL"] = os.environ.get("TEST_DATABASE_URL") or f"sqlite:///{_tmp}/test.db"
os.environ["EMBEDDING_BACKEND"] = "hash"
os.environ["AUTO_SEED"] = "true"
os.environ["GROQ_API_KEY"] = ""

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.database import Base, engine  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(scope="session")
def client():
    Base.metadata.drop_all(bind=engine)  # clean slate (matters for a shared Postgres)
    with TestClient(app) as c:  # "with" runs startup: creates tables + seeds sample jobs
        yield c
    Base.metadata.drop_all(bind=engine)


def register(client, email, role="candidate", name="Test User"):
    r = client.post("/auth/register", json={"email": email, "password": "secret123", "full_name": name, "role": role})
    assert r.status_code == 201, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


SAMPLE_RESUME = b"""Priya Verma
Backend Developer
Bengaluru | priya@example.com
B.Tech in Computer Science, 2025
Skills: Python, FastAPI, PostgreSQL, Docker, REST APIs, Git, SQL, Redis
Projects: Built REST APIs with FastAPI and PostgreSQL, deployed with Docker on AWS.
1 year of experience as a backend intern.
"""
