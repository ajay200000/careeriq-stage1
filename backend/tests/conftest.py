"""Shared pytest fixtures for CareerIQ backend tests."""

import pytest
from fastapi.testclient import TestClient

from app import database
from app.config import settings
from app.main import app

TEST_EMAIL = "tester@example.com"
TEST_PASSWORD = "correct-horse-battery"


@pytest.fixture(autouse=True)
def disable_rate_limits(monkeypatch):
    """Rate limiting is exercised explicitly; keep other tests deterministic."""

    monkeypatch.setattr(settings, "rate_limit_enabled", False)


@pytest.fixture
def client(tmp_path, monkeypatch):
    """Test client backed by an isolated SQLite database and upload folder."""

    monkeypatch.setattr(database, "DB_PATH", tmp_path / "test.db")
    monkeypatch.setattr(database, "UPLOAD_DIR", tmp_path / "uploads")

    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def auth_client(client):
    """Test client carrying a valid Bearer token for a fresh account."""

    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": TEST_EMAIL,
            "password": TEST_PASSWORD,
            "full_name": "Test User",
        },
    )

    assert response.status_code == 201, response.text

    token = response.json()["access_token"]

    client.headers.update(
        {"Authorization": f"Bearer {token}"}
    )

    return client
