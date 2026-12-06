"""Registration, login and current-user endpoints."""

import logging
import re
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel, Field

from app import database
from app.config import settings
from app.security.dependencies import CurrentUser
from app.security.passwords import (
    get_dummy_hash,
    hash_password,
    verify_password,
)
from app.security.rate_limit import (
    LoginRateLimit,
    RegisterRateLimit,
)
from app.security.tokens import create_access_token

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/auth",
    tags=["Authentication"],
)

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

MIN_PASSWORD_LENGTH = 10
MAX_PASSWORD_LENGTH = 128


class RegisterRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)

    password: str = Field(
        min_length=MIN_PASSWORD_LENGTH,
        max_length=MAX_PASSWORD_LENGTH,
    )

    full_name: str = Field(default="", max_length=120)


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)

    password: str = Field(
        min_length=1,
        max_length=MAX_PASSWORD_LENGTH,
    )


class UserResponse(BaseModel):
    id: str
    email: str
    full_name: str
    is_active: bool
    created_at: str
    last_login_at: str | None = None


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserResponse


def _normalise_email(email: str) -> str:

    normalized = email.strip().lower()

    if not EMAIL_PATTERN.match(normalized):

        raise HTTPException(
            status_code=422,
            detail="Enter a valid email address.",
        )

    return normalized


def _validate_password(password: str) -> None:

    if not password.strip():

        raise HTTPException(
            status_code=422,
            detail="Password cannot be blank.",
        )

    if password.isdigit():

        raise HTTPException(
            status_code=422,
            detail="Password must contain more than digits.",
        )


def _serialize_user(user: dict) -> UserResponse:

    return UserResponse(
        id=user["id"],
        email=user["email"],
        full_name=user["full_name"],
        is_active=bool(user["is_active"]),
        created_at=user["created_at"],
        last_login_at=user["last_login_at"],
    )


def _auth_response(user: dict) -> AuthResponse:

    token, expires_in = create_access_token(
        user_id=user["id"],
        email=user["email"],
    )

    return AuthResponse(
        access_token=token,
        expires_in=expires_in,
        user=_serialize_user(user),
    )


def _authenticate(email: str, password: str) -> dict:

    user = database.get_user_by_email(email)

    if user is None:

        # Equalise timing so account existence is not revealed.
        verify_password(password, get_dummy_hash())

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not verify_password(password, user["password_hash"]):

        logger.warning("Failed login attempt for %s", user["id"])

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not bool(user["is_active"]):

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account is disabled.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    database.update_last_login(user["id"])

    updated = database.get_user_by_id(user["id"])

    return updated or user


@router.post(
    "/register",
    response_model=AuthResponse,
    status_code=201,
    dependencies=[RegisterRateLimit],
)
def register(payload: RegisterRequest):
    """Create an account and return an access token."""

    if not settings.allow_registration:

        raise HTTPException(
            status_code=403,
            detail="Registration is disabled. Contact the administrator.",
        )

    email = _normalise_email(payload.email)

    _validate_password(payload.password)

    if database.get_user_by_email(email) is not None:

        raise HTTPException(
            status_code=409,
            detail="An account with this email already exists.",
        )

    try:

        user = database.create_user(
            user_id=str(uuid4()),
            email=email,
            full_name=payload.full_name.strip(),
            password_hash=hash_password(payload.password),
        )

    except ValueError as exc:

        raise HTTPException(
            status_code=409,
            detail=str(exc),
        ) from exc

    logger.info("Registered user %s", user["id"])

    return _auth_response(user)


@router.post(
    "/login",
    response_model=AuthResponse,
    dependencies=[LoginRateLimit],
)
def login(payload: LoginRequest):
    """Authenticate with email and password."""

    user = _authenticate(
        _normalise_email(payload.email),
        payload.password,
    )

    return _auth_response(user)


@router.post(
    "/token",
    response_model=AuthResponse,
    dependencies=[LoginRateLimit],
    include_in_schema=False,
)
def login_for_swagger(
    form: Annotated[OAuth2PasswordRequestForm, Depends()],
):
    """OAuth2 password-flow endpoint used by the Swagger UI."""

    user = _authenticate(
        _normalise_email(form.username),
        form.password,
    )

    return _auth_response(user)


@router.get("/me", response_model=UserResponse)
def get_me(current_user: CurrentUser):
    """Return the authenticated account."""

    return _serialize_user(current_user)
