"""Central runtime configuration for CareerIQ.

Configuration is environment driven so the same image can run locally, in
Docker Compose and on a cloud platform without code changes.
"""

import logging
import os
from functools import lru_cache

logger = logging.getLogger(__name__)

DEV_SECRET = "dev-only-insecure-secret-change-me-0123456789"


def _env_bool(name: str, default: bool) -> bool:
    value = os.getenv(name)

    if value is None:
        return default

    return value.strip().lower() in {"1", "true", "yes", "on"}


def _env_int(name: str, default: int) -> int:
    value = os.getenv(name)

    if value is None or not value.strip():
        return default

    try:
        return int(value)

    except ValueError as exc:
        raise RuntimeError(f"{name} must be an integer.") from exc


def _env_list(name: str) -> tuple[str, ...]:
    value = os.getenv(name, "")

    return tuple(
        item.strip()
        for item in value.split(",")
        if item.strip()
    )


class Settings:
    """Validated application settings."""

    def __init__(self):

        self.app_name = "CareerIQ API"
        self.version = "0.4.0"
        self.environment = os.getenv(
            "CAREERIQ_ENV",
            "development",
        ).strip().lower()

        self.is_production = self.environment == "production"

        self.secret_key = os.getenv(
            "CAREERIQ_SECRET_KEY",
            "",
        ).strip()

        if not self.secret_key:

            if self.is_production:
                raise RuntimeError(
                    "CAREERIQ_SECRET_KEY must be set in production."
                )

            self.secret_key = DEV_SECRET

            logger.warning(
                "Using the insecure development secret. "
                "Set CAREERIQ_SECRET_KEY before deploying."
            )

        elif self.is_production and len(self.secret_key) < 32:
            raise RuntimeError(
                "CAREERIQ_SECRET_KEY must be at least 32 characters "
                "in production."
            )

        self.jwt_algorithm = "HS256"
        self.jwt_issuer = "careeriq"
        self.jwt_audience = "careeriq-api"

        self.access_token_expire_minutes = _env_int(
            "CAREERIQ_ACCESS_TOKEN_EXPIRE_MINUTES",
            60,
        )

        self.allow_registration = _env_bool(
            "CAREERIQ_ALLOW_REGISTRATION",
            True,
        )

        configured_origins = _env_list("CAREERIQ_ALLOWED_ORIGINS")

        if configured_origins:
            self.allowed_origins = configured_origins
        elif self.is_production:
            self.allowed_origins = ()
        else:
            self.allowed_origins = (
                "http://localhost:5173",
                "http://127.0.0.1:5173",
            )

        self.allowed_hosts = _env_list("CAREERIQ_ALLOWED_HOSTS")

        self.enforce_https = _env_bool(
            "CAREERIQ_ENFORCE_HTTPS",
            self.is_production,
        )

        self.docs_enabled = _env_bool(
            "CAREERIQ_DOCS_ENABLED",
            not self.is_production,
        )

        self.metrics_token = os.getenv(
            "CAREERIQ_METRICS_TOKEN",
            "",
        ).strip()

        self.rate_limit_enabled = _env_bool(
            "CAREERIQ_RATE_LIMIT_ENABLED",
            True,
        )

        self.login_rate_limit = _env_int(
            "CAREERIQ_LOGIN_RATE_LIMIT",
            10,
        )

        self.register_rate_limit = _env_int(
            "CAREERIQ_REGISTER_RATE_LIMIT",
            5,
        )

        self.rate_limit_window_seconds = _env_int(
            "CAREERIQ_RATE_LIMIT_WINDOW_SECONDS",
            60,
        )

        self.max_upload_bytes = _env_int(
            "CAREERIQ_MAX_UPLOAD_BYTES",
            10 * 1024 * 1024,
        )

        self.log_level = os.getenv(
            "CAREERIQ_LOG_LEVEL",
            "INFO",
        ).upper()

        self.log_json = _env_bool(
            "CAREERIQ_LOG_JSON",
            self.is_production,
        )

        self.web_concurrency = _env_int(
            "WEB_CONCURRENCY",
            1,
        )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
