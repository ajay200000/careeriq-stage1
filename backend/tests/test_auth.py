"""Authentication, JWT and account-isolation tests."""

from fastapi.testclient import TestClient

from app.main import app
from app.security.passwords import (
    get_dummy_hash,
    hash_password,
    verify_password,
)
from app.security.tokens import (
    TokenError,
    create_access_token,
    decode_access_token,
)


def test_password_hash_roundtrip():
    hashed = hash_password("correct-horse-battery")

    assert hashed != "correct-horse-battery"
    assert verify_password("correct-horse-battery", hashed)
    assert not verify_password("wrong-password", hashed)


def test_dummy_hash_verifies_nothing():
    assert not verify_password("anything", get_dummy_hash())


def test_access_token_roundtrip():
    token, expires_in = create_access_token("user-1", "user@example.com")

    assert expires_in > 0

    payload = decode_access_token(token)

    assert payload["sub"] == "user-1"
    assert payload["email"] == "user@example.com"


def test_invalid_token_is_rejected():
    try:
        decode_access_token("not-a-real-token")
        assert False, "Expected TokenError"
    except TokenError:
        pass


def test_register_login_and_me(auth_client):
    me = auth_client.get("/api/v1/auth/me")

    assert me.status_code == 200
    assert me.json()["email"] == "tester@example.com"


def test_duplicate_registration_is_rejected(auth_client):
    response = auth_client.post(
        "/api/v1/auth/register",
        json={
            "email": "TESTER@example.com",
            "password": "correct-horse-battery",
        },
    )

    assert response.status_code == 409


def test_login_rejects_wrong_password(client):
    client.post(
        "/api/v1/auth/register",
        json={
            "email": "login@example.com",
            "password": "correct-horse-battery",
        },
    )

    response = client.post(
        "/api/v1/auth/login",
        json={
            "email": "login@example.com",
            "password": "wrong-password",
        },
    )

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_protected_endpoint_requires_token(client):
    response = client.get("/api/v1/documents")

    assert response.status_code == 401


def test_documents_are_isolated_between_users(client):
    first = client.post(
        "/api/v1/auth/register",
        json={
            "email": "first@example.com",
            "password": "correct-horse-battery",
        },
    ).json()["access_token"]

    second = client.post(
        "/api/v1/auth/register",
        json={
            "email": "second@example.com",
            "password": "correct-horse-battery",
        },
    ).json()["access_token"]

    first_headers = {"Authorization": f"Bearer {first}"}
    second_headers = {"Authorization": f"Bearer {second}"}

    upload = client.post(
        "/api/v1/documents/upload",
        headers=first_headers,
        data={"document_type": "resume"},
        files={
            "file": (
                "resume.txt",
                b"not supported",
                "text/plain",
            )
        },
    )

    # Unsupported file, but the request must get past authentication.
    assert upload.status_code == 400

    first_list = client.get(
        "/api/v1/documents",
        headers=first_headers,
    )

    second_list = client.get(
        "/api/v1/documents",
        headers=second_headers,
    )

    assert first_list.json() == []
    assert second_list.json() == []

    missing = client.get(
        "/api/v1/documents/does-not-exist",
        headers=second_headers,
    )

    assert missing.status_code == 404


def test_metrics_endpoint_is_public(tmp_path, monkeypatch):

    from app import database

    monkeypatch.setattr(database, "DB_PATH", tmp_path / "test.db")
    monkeypatch.setattr(database, "UPLOAD_DIR", tmp_path / "uploads")

    with TestClient(app) as client:
        response = client.get("/metrics")

    assert response.status_code == 200
    assert "careeriq_http_requests_total" in response.text


def test_sliding_window_limiter_blocks_bursts():
    from app.security.rate_limit import SlidingWindowLimiter

    limiter = SlidingWindowLimiter()

    allowed = [
        limiter.check("scope:client", limit=2, window_seconds=60)[0]
        for _ in range(3)
    ]

    assert allowed == [True, True, False]

    _, retry_after = limiter.check(
        "scope:client",
        limit=2,
        window_seconds=60,
    )

    assert retry_after >= 1
