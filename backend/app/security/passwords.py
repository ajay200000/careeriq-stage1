"""Password hashing helpers backed by Argon2id."""

from functools import lru_cache

from argon2 import PasswordHasher
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)

_hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,
    parallelism=2,
)


def hash_password(password: str) -> str:
    """Hash a plaintext password with Argon2id."""

    return _hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    """Verify a password without leaking which component failed."""

    try:

        return _hasher.verify(password_hash, password)

    except (
        InvalidHashError,
        VerificationError,
        VerifyMismatchError,
    ):

        return False


@lru_cache(maxsize=1)
def get_dummy_hash() -> str:
    """A real hash used to equalise timing for unknown accounts."""

    return hash_password("careeriq-dummy-password")
