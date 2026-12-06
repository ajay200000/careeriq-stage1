
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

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
    """Create the documents table if it does not exist."""

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

    with get_connection() as connection:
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
