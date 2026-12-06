"""JWT access-token creation and validation."""

from datetime import UTC, datetime, timedelta
from typing import Any

import jwt

from app.config import settings


class TokenError(Exception):
    """The supplied access token is invalid or expired."""


def create_access_token(
    user_id: str,
    email: str,
) -> tuple[str, int]:
    """Return a signed access token and its lifetime in seconds."""

    now = datetime.now(UTC)

    expires_at = now + timedelta(
        minutes=settings.access_token_expire_minutes,
    )

    payload = {
        "sub": user_id,
        "email": email,
        "iat": now,
        "exp": expires_at,
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
    }

    token = jwt.encode(
        payload,
        settings.secret_key,
        algorithm=settings.jwt_algorithm,
    )

    return token, settings.access_token_expire_minutes * 60


def decode_access_token(token: str) -> dict[str, Any]:
    """Decode and validate a signed access token."""

    try:

        payload = jwt.decode(
            token,
            settings.secret_key,
            algorithms=[settings.jwt_algorithm],
            audience=settings.jwt_audience,
            issuer=settings.jwt_issuer,
        )

    except jwt.InvalidTokenError as exc:

        raise TokenError("Invalid or expired access token.") from exc

    subject = payload.get("sub")

    if not isinstance(subject, str) or not subject:

        raise TokenError("Access token is missing a subject.")

    return payload
