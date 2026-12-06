
import re
from io import BytesIO
from zipfile import ZipFile

import pymupdf
from docx import Document


def clean_text(text: str) -> str:
    """Normalize extracted document text."""

    text = text.replace("\x00", "")
    text = text.replace("\r\n", "\n")
    text = text.replace("\r", "\n")

    lines = [line.rstrip() for line in text.splitlines()]
    text = "\n".join(lines)

    text = re.sub(r"\n{3,}", "\n\n", text)

    return text.strip()


def extract_pdf(content: bytes) -> tuple[str, int]:
    """Extract text from each PDF page."""

    try:
        with pymupdf.open(
            stream=content,
            filetype="pdf"
        ) as pdf:

            if pdf.needs_pass:
                raise ValueError(
                    "Password-protected PDFs are not supported."
                )

            page_count = pdf.page_count

            page_texts = [
                page.get_text("text", sort=True)
                for page in pdf
            ]

    except ValueError:
        raise

    except Exception as exc:
        raise ValueError(
            "Unable to read PDF. The file may be corrupted."
        ) from exc

    combined_text = "\n\n".join(
        f"[PAGE {index}]\n{page_text}"
        for index, page_text in enumerate(page_texts, start=1)
    )

    extracted_text = clean_text(combined_text)

    if not extracted_text:
        raise ValueError(
            "No readable text found. "
            "This may be a scanned PDF requiring OCR."
        )

    return extracted_text, page_count


def extract_docx(content: bytes) -> tuple[str, None]:
    """Extract paragraphs and tables from DOCX."""

    try:
        with ZipFile(BytesIO(content)) as archive:
            file_names = set(archive.namelist())

            if (
                "[Content_Types].xml" not in file_names
                or "word/document.xml" not in file_names
            ):
                raise ValueError("Invalid DOCX file.")

        document = Document(BytesIO(content))

    except ValueError:
        raise

    except Exception as exc:
        raise ValueError(
            "Unable to read DOCX. The file may be corrupted."
        ) from exc

    parts = []

    # Extract paragraphs
    for paragraph in document.paragraphs:
        if paragraph.text.strip():
            parts.append(paragraph.text)

    # Extract tables
    for table in document.tables:
        for row in table.rows:
            row_text = " | ".join(
                cell.text.strip()
                for cell in row.cells
                if cell.text.strip()
            )

            if row_text:
                parts.append(row_text)

    extracted_text = clean_text("\n".join(parts))

    if not extracted_text:
        raise ValueError("No readable text found in DOCX.")

    # DOCX does not expose a reliable rendered page count
    return extracted_text, None


def extract_document_text(
    extension: str,
    content: bytes
) -> tuple[str, int | None]:
    """Route the uploaded file to its extractor."""

    if extension == ".pdf":

        if not content.startswith(b"%PDF-"):
            raise ValueError("Invalid PDF file content.")

        return extract_pdf(content)

    elif extension == ".docx":

        return extract_docx(content)

    else:

        raise ValueError(
            "Only PDF and DOCX files are supported."
        )
