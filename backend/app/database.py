"""SQLite persistence for users, documents and career analyses."""

import json
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent

DATA_DIR = BACKEND_DIR / "data"
UPLOAD_DIR = DATA_DIR / "uploads"
DB_PATH = DATA_DIR / "careeriq.db"


@contextmanager
def get_connection() -> Iterator[sqlite3.Connection]:
    """Create and safely manage a SQLite connection."""

    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row

    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA busy_timeout = 5000")
    connection.execute("PRAGMA journal_mode = WAL")

    try:
        yield connection
        connection.commit()

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


def _ensure_column(
    connection: sqlite3.Connection,
    table: str,
    column: str,
    definition: str,
) -> None:
    """Add a column to an existing SQLite table when missing."""

    existing = {
        row["name"]
        for row in connection.execute(
            f"PRAGMA table_info({table})"
        ).fetchall()
    }

    if column not in existing:
        connection.execute(
            f"ALTER TABLE {table} ADD COLUMN {column} {definition}"
        )


def initialize_database():
    """Create tables and apply lightweight in-place migrations."""

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

    with get_connection() as connection:

        connection.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id TEXT PRIMARY KEY,
                email TEXT NOT NULL UNIQUE,
                full_name TEXT NOT NULL DEFAULT '',
                password_hash TEXT NOT NULL,
                is_active INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL,
                last_login_at TEXT
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS documents (
                id TEXT PRIMARY KEY,
                owner_id TEXT NOT NULL DEFAULT 'legacy',
                filename TEXT NOT NULL,
                document_type TEXT NOT NULL,
                file_extension TEXT NOT NULL,
                file_size_bytes INTEGER NOT NULL,
                page_count INTEGER,
                character_count INTEGER NOT NULL,
                storage_name TEXT NOT NULL,
                extracted_text TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS career_extractions (
                document_id TEXT PRIMARY KEY,
                owner_id TEXT NOT NULL DEFAULT 'legacy',
                document_type TEXT NOT NULL,
                extracted_data TEXT NOT NULL,
                model_name TEXT NOT NULL,
                source_truncated INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                FOREIGN KEY(document_id) REFERENCES documents(id)
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS career_analyses (
                id TEXT PRIMARY KEY,
                owner_id TEXT NOT NULL DEFAULT 'legacy',
                resume_document_id TEXT NOT NULL,
                job_document_id TEXT NOT NULL,
                result_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY(resume_document_id) REFERENCES documents(id),
                FOREIGN KEY(job_document_id) REFERENCES documents(id)
            )
        """)

        # Older Stage 1-6 databases predate multi-user ownership.
        _ensure_column(
            connection,
            "documents",
            "owner_id",
            "TEXT NOT NULL DEFAULT 'legacy'",
        )

        _ensure_column(
            connection,
            "career_extractions",
            "owner_id",
            "TEXT NOT NULL DEFAULT 'legacy'",
        )

        _ensure_column(
            connection,
            "career_analyses",
            "owner_id",
            "TEXT NOT NULL DEFAULT 'legacy'",
        )

        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_documents_owner
            ON documents(owner_id)
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_career_analyses_owner
            ON career_analyses(owner_id)
        """)


def ping() -> None:
    """Raise when the database cannot be reached."""

    with get_connection() as connection:
        connection.execute("SELECT 1").fetchone()


# ---------------------------------------------------------------------------
# Users
# ---------------------------------------------------------------------------


def create_user(
    user_id: str,
    email: str,
    full_name: str,
    password_hash: str,
) -> dict:
    """Insert a new user and return the persisted record."""

    with get_connection() as connection:

        try:

            connection.execute("""
                INSERT INTO users (
                    id,
                    email,
                    full_name,
                    password_hash,
                    is_active,
                    created_at
                )
                VALUES (?, ?, ?, ?, 1, ?)
            """, (
                user_id,
                email,
                full_name,
                password_hash,
                datetime.now(UTC).isoformat(),
            ))

        except sqlite3.IntegrityError as exc:

            raise ValueError(
                "An account with this email already exists."
            ) from exc

    user = get_user_by_id(user_id)

    if user is None:
        raise RuntimeError("User was not persisted.")

    return user


def get_user_by_email(email: str) -> dict | None:

    with get_connection() as connection:

        row = connection.execute("""
            SELECT *
            FROM users
            WHERE email = ?
        """, (email,)).fetchone()

    return dict(row) if row else None


def get_user_by_id(user_id: str) -> dict | None:

    with get_connection() as connection:

        row = connection.execute("""
            SELECT *
            FROM users
            WHERE id = ?
        """, (user_id,)).fetchone()

    return dict(row) if row else None


def update_last_login(user_id: str) -> None:

    with get_connection() as connection:

        connection.execute("""
            UPDATE users
            SET last_login_at = ?
            WHERE id = ?
        """, (datetime.now(UTC).isoformat(), user_id))


# ---------------------------------------------------------------------------
# Documents
# ---------------------------------------------------------------------------


def insert_document(document: dict):
    """Save document metadata and extracted content."""

    with get_connection() as connection:
        connection.execute("""
            INSERT INTO documents (
                id,
                owner_id,
                filename,
                document_type,
                file_extension,
                file_size_bytes,
                page_count,
                character_count,
                storage_name,
                extracted_text,
                created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            document["id"],
            document.get("owner_id", "legacy"),
            document["filename"],
            document["document_type"],
            document["file_extension"],
            document["file_size_bytes"],
            document["page_count"],
            document["character_count"],
            document["storage_name"],
            document["extracted_text"],
            document["created_at"],
        ))


def list_documents(owner_id: str | None = None) -> list[dict]:
    """Return document metadata without full extracted text."""

    query = """
        SELECT
            id,
            filename,
            document_type,
            file_extension,
            file_size_bytes,
            page_count,
            character_count,
            created_at
        FROM documents
    """

    parameters: tuple = ()

    if owner_id is not None:
        query += " WHERE owner_id = ?"
        parameters = (owner_id,)

    query += " ORDER BY created_at DESC"

    with get_connection() as connection:
        rows = connection.execute(query, parameters).fetchall()

    return [dict(row) for row in rows]


def get_document(
    document_id: str,
    owner_id: str | None = None,
) -> dict | None:
    """Retrieve one document, including its extracted text."""

    query = "SELECT * FROM documents WHERE id = ?"
    parameters: tuple = (document_id,)

    if owner_id is not None:
        query += " AND owner_id = ?"
        parameters = (document_id, owner_id)

    with get_connection() as connection:
        row = connection.execute(query, parameters).fetchone()

    return dict(row) if row else None


# ---------------------------------------------------------------------------
# Career intelligence
# ---------------------------------------------------------------------------


def save_career_extraction(
    document_id: str,
    document_type: str,
    extracted_data: dict,
    model_name: str,
    source_truncated: bool,
    owner_id: str = "legacy",
):
    """Save or update extracted structured profile."""

    with get_connection() as connection:

        connection.execute("""
            INSERT INTO career_extractions (
                document_id,
                owner_id,
                document_type,
                extracted_data,
                model_name,
                source_truncated,
                created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)

            ON CONFLICT(document_id)
            DO UPDATE SET
                owner_id = excluded.owner_id,
                document_type = excluded.document_type,
                extracted_data = excluded.extracted_data,
                model_name = excluded.model_name,
                source_truncated = excluded.source_truncated,
                created_at = excluded.created_at
        """, (
            document_id,
            owner_id,
            document_type,
            json.dumps(extracted_data),
            model_name,
            int(source_truncated),
            datetime.now(UTC).isoformat(),
        ))


def get_career_extraction(
    document_id: str,
    owner_id: str | None = None,
) -> dict | None:

    query = "SELECT * FROM career_extractions WHERE document_id = ?"
    parameters: tuple = (document_id,)

    if owner_id is not None:
        query += " AND owner_id = ?"
        parameters = (document_id, owner_id)

    with get_connection() as connection:

        row = connection.execute(query, parameters).fetchone()

    if row is None:
        return None

    result = dict(row)

    result["extracted_data"] = json.loads(
        result["extracted_data"]
    )

    result["source_truncated"] = bool(
        result["source_truncated"]
    )

    return result


def save_career_analysis(
    analysis_id: str,
    resume_document_id: str,
    job_document_id: str,
    result: dict,
    owner_id: str = "legacy",
):
    """Persist a resume-to-job analysis."""

    with get_connection() as connection:

        connection.execute("""
            INSERT INTO career_analyses (
                id,
                owner_id,
                resume_document_id,
                job_document_id,
                result_json,
                created_at
            )
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            analysis_id,
            owner_id,
            resume_document_id,
            job_document_id,
            json.dumps(result),
            datetime.now(UTC).isoformat(),
        ))


def get_career_analysis(
    analysis_id: str,
    owner_id: str | None = None,
) -> dict | None:

    query = "SELECT * FROM career_analyses WHERE id = ?"
    parameters: tuple = (analysis_id,)

    if owner_id is not None:
        query += " AND owner_id = ?"
        parameters = (analysis_id, owner_id)

    with get_connection() as connection:

        row = connection.execute(query, parameters).fetchone()

    if row is None:
        return None

    result = dict(row)

    result["result_json"] = json.loads(
        result["result_json"]
    )

    return result
