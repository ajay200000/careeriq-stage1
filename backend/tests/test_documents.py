
from io import BytesIO

import pymupdf
import pytest
from docx import Document
from fastapi.testclient import TestClient

from app import database
from app.main import app


@pytest.fixture
def client(tmp_path, monkeypatch):

    monkeypatch.setattr(
        database,
        "DB_PATH",
        tmp_path / "test.db"
    )

    monkeypatch.setattr(
        database,
        "UPLOAD_DIR",
        tmp_path / "uploads"
    )

    with TestClient(app) as test_client:
        yield test_client


def create_test_pdf() -> bytes:

    pdf = pymupdf.open()

    page = pdf.new_page()

    page.insert_text(
        (72, 72),
        "Python FastAPI Machine Learning Developer"
    )

    content = pdf.tobytes()

    pdf.close()

    return content


def create_test_docx() -> bytes:

    document = Document()

    document.add_heading(
        "Software Engineer Resume",
        level=1
    )

    document.add_paragraph(
        "Python, FastAPI, Machine Learning"
    )

    stream = BytesIO()

    document.save(stream)

    return stream.getvalue()


def test_pdf_upload(client):

    pdf_content = create_test_pdf()

    response = client.post(
        "/api/v1/documents/upload",
        data={"document_type": "resume"},
        files={
            "file": (
                "resume.pdf",
                pdf_content,
                "application/pdf"
            )
        }
    )

    assert response.status_code == 201

    result = response.json()

    assert result["document_type"] == "resume"
    assert result["page_count"] == 1

    assert "Python" in result["text_preview"]


def test_docx_upload(client):

    docx_content = create_test_docx()

    response = client.post(
        "/api/v1/documents/upload",
        data={"document_type": "job_description"},
        files={
            "file": (
                "job.docx",
                docx_content,
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
            )
        }
    )

    assert response.status_code == 201

    assert (
        response.json()["document_type"]
        == "job_description"
    )


def test_invalid_pdf(client):

    response = client.post(
        "/api/v1/documents/upload",
        data={"document_type": "resume"},
        files={
            "file": (
                "invalid.pdf",
                b"this is not a valid pdf",
                "application/pdf"
            )
        }
    )

    assert response.status_code == 422


def test_unsupported_file(client):

    response = client.post(
        "/api/v1/documents/upload",
        data={"document_type": "resume"},
        files={
            "file": (
                "notes.txt",
                b"Some text",
                "text/plain"
            )
        }
    )

    assert response.status_code == 400
