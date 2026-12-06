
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

    try:
        yield connection
        connection.commit()

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


def initialize_database():
    """Create the database tables if they do not exist."""

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

    with get_connection() as connection:
        # sqlite3.execute() accepts one statement at a time,
        # so each table is created with its own execute() call.
        connection.execute("""
            CREATE TABLE IF NOT EXISTS documents (
                id TEXT PRIMARY KEY,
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
                resume_document_id TEXT NOT NULL,
                job_document_id TEXT NOT NULL,
                result_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY(resume_document_id) REFERENCES documents(id),
                FOREIGN KEY(job_document_id) REFERENCES documents(id)
            )
        """)


def insert_document(document: dict):
    """Save document metadata and extracted content."""

    with get_connection() as connection:
        connection.execute("""
            INSERT INTO documents (
                id,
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
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            document["id"],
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


def list_documents() -> list[dict]:
    """Return document metadata without full extracted text."""

    with get_connection() as connection:
        rows = connection.execute("""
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
            ORDER BY created_at DESC
        """).fetchall()

    return [dict(row) for row in rows]


def get_document(document_id: str) -> dict | None:
    """Retrieve one document, including its extracted text."""

    with get_connection() as connection:
        row = connection.execute("""
            SELECT *
            FROM documents
            WHERE id = ?
        """, (document_id,)).fetchone()

    return dict(row) if row else None


def save_career_extraction(
    document_id: str,
    document_type: str,
    extracted_data: dict,
    model_name: str,
    source_truncated: bool,
):
    """Save or update extracted structured profile."""

    with get_connection() as connection:

        connection.execute("""
            INSERT INTO career_extractions (
                document_id,
                document_type,
                extracted_data,
                model_name,
                source_truncated,
                created_at
            )
            VALUES (?, ?, ?, ?, ?, ?)

            ON CONFLICT(document_id)
            DO UPDATE SET
                document_type = excluded.document_type,
                extracted_data = excluded.extracted_data,
                model_name = excluded.model_name,
                source_truncated = excluded.source_truncated,
                created_at = excluded.created_at
        """, (
            document_id,
            document_type,
            json.dumps(extracted_data),
            model_name,
            int(source_truncated),
            datetime.now(UTC).isoformat(),
        ))


def get_career_extraction(document_id: str) -> dict | None:

    with get_connection() as connection:

        row = connection.execute("""
            SELECT *
            FROM career_extractions
            WHERE document_id = ?
        """, (document_id,)).fetchone()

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
):
    """Persist a resume-to-job analysis."""

    with get_connection() as connection:

        connection.execute("""
            INSERT INTO career_analyses (
                id,
                resume_document_id,
                job_document_id,
                result_json,
                created_at
            )
            VALUES (?, ?, ?, ?, ?)
        """, (
            analysis_id,
            resume_document_id,
            job_document_id,
            json.dumps(result),
            datetime.now(UTC).isoformat(),
        ))


def get_career_analysis(analysis_id: str) -> dict | None:

    with get_connection() as connection:

        row = connection.execute("""
            SELECT *
            FROM career_analyses
            WHERE id = ?
        """, (analysis_id,)).fetchone()

    if row is None:
        return None

    result = dict(row)

    result["result_json"] = json.loads(
        result["result_json"]
    )

    return result
