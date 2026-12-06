
from datetime import UTC, datetime
from enum import Enum
from pathlib import Path
from typing import Annotated
from uuid import uuid4

from fastapi import (
    APIRouter,
    File,
    Form,
    HTTPException,
    UploadFile,
)
from pydantic import BaseModel

from app import database
from app.config import settings
from app.security.dependencies import CurrentUser
from app.services.document_extractor import extract_document_text

router = APIRouter(
    prefix="/documents",
    tags=["Documents"]
)

MAX_UPLOAD_SIZE = settings.max_upload_bytes


class DocumentType(str, Enum):
    RESUME = "resume"
    JOB_DESCRIPTION = "job_description"


class DocumentSummary(BaseModel):
    id: str
    filename: str
    document_type: DocumentType
    file_extension: str
    file_size_bytes: int
    page_count: int | None
    character_count: int
    created_at: str


class DocumentUploadResponse(DocumentSummary):
    text_preview: str


@router.post(
    "/upload",
    response_model=DocumentUploadResponse,
    status_code=201
)
async def upload_document(
    file: Annotated[UploadFile, File()],
    document_type: Annotated[DocumentType, Form()],
    current_user: CurrentUser,
):
    """Upload, validate, extract and store a document."""

    # Sanitize filename for display and extension checking.
    filename = (
        (file.filename or "uploaded-document")
        .replace("\\", "/")
        .split("/")[-1]
    )

    extension = Path(filename).suffix.lower()

    if extension not in [".pdf", ".docx"]:
        await file.close()
        raise HTTPException(
            status_code=400,
            detail="Only PDF and DOCX files are supported."
        )

    try:
        content = await file.read(MAX_UPLOAD_SIZE + 1)
    finally:
        await file.close()

    if not content:
        raise HTTPException(
            status_code=400,
            detail="Uploaded file is empty."
        )

    if len(content) > MAX_UPLOAD_SIZE:
        raise HTTPException(
            status_code=413,
            detail=(
                "Maximum upload size is "
                f"{MAX_UPLOAD_SIZE // (1024 * 1024)} MB."
            )
        )

    # Extract document text.
    try:
        extracted_text, page_count = extract_document_text(
            extension,
            content
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc)
        ) from exc

    document_id = str(uuid4())

    # Never use the uploaded filename as the storage path.
    storage_name = f"{document_id}{extension}"
    storage_path = database.UPLOAD_DIR / storage_name

    database.UPLOAD_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    document = {
        "id": document_id,
        "owner_id": current_user["id"],
        "filename": filename,
        "document_type": document_type.value,
        "file_extension": extension,
        "file_size_bytes": len(content),
        "page_count": page_count,
        "character_count": len(extracted_text),
        "storage_name": storage_name,
        "extracted_text": extracted_text,
        "created_at": datetime.now(UTC).isoformat(),
    }

    # Save original document and database record.
    try:
        storage_path.write_bytes(content)
        database.insert_document(document)

    except Exception as exc:
        storage_path.unlink(missing_ok=True)

        raise HTTPException(
            status_code=500,
            detail="Unable to save uploaded document."
        ) from exc

    return DocumentUploadResponse(
        id=document_id,
        filename=filename,
        document_type=document_type,
        file_extension=extension,
        file_size_bytes=len(content),
        page_count=page_count,
        character_count=len(extracted_text),
        created_at=document["created_at"],
        text_preview=extracted_text[:800],
    )


@router.get(
    "",
    response_model=list[DocumentSummary]
)
def get_documents(current_user: CurrentUser):
    """List the authenticated user's uploaded documents."""

    return database.list_documents(owner_id=current_user["id"])


@router.get(
    "/{document_id}",
    response_model=DocumentUploadResponse
)
def get_document_by_id(
    document_id: str,
    current_user: CurrentUser,
):
    """Get document metadata and an extracted text preview."""

    document = database.get_document(
        document_id,
        owner_id=current_user["id"],
    )

    if not document:
        raise HTTPException(
            status_code=404,
            detail="Document not found."
        )

    return DocumentUploadResponse(
        id=document["id"],
        filename=document["filename"],
        document_type=document["document_type"],
        file_extension=document["file_extension"],
        file_size_bytes=document["file_size_bytes"],
        page_count=document["page_count"],
        character_count=document["character_count"],
        created_at=document["created_at"],
        text_preview=document["extracted_text"][:800],
    )
