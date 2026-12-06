"""FastAPI authentication dependencies."""

from typing import Annotated, Any

from fastapi import Depends, HTTPException, status
from fastapi.security import (
    HTTPAuthorizationCredentials,
    HTTPBearer,
)

from app import database
from app.security.tokens import TokenError, decode_access_token

bearer_scheme = HTTPBearer(auto_error=False)


def _unauthorized(detail: str = "Authentication required.") -> HTTPException:

    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_current_user(
    credentials: Annotated[
        HTTPAuthorizationCredentials | None,
        Depends(bearer_scheme),
    ] = None,
) -> dict[str, Any]:
    """Resolve the authenticated user from a Bearer token."""

    if credentials is None or credentials.scheme.lower() != "bearer":

        raise _unauthorized()

    try:

        payload = decode_access_token(credentials.credentials)

    except TokenError as exc:

        raise _unauthorized(str(exc)) from exc

    user = database.get_user_by_id(payload["sub"])

    if user is None or not bool(user["is_active"]):

        raise _unauthorized("User account is unavailable.")

    return user


CurrentUser = Annotated[dict[str, Any], Depends(get_current_user)]
