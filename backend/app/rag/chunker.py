
import re
from typing import Any


PAGE_MARKER = re.compile(
    r"(?m)^\[PAGE\s+(\d+)\]\s*$"
)


def split_document_pages(
    text: str,
) -> list[tuple[int | None, str]]:
    """
    Split extracted PDF text using page markers.

    DOCX documents without page markers are
    treated as one continuous section.
    """

    matches = list(PAGE_MARKER.finditer(text))

    if not matches:
        cleaned = text.strip()
        return [(None, cleaned)] if cleaned else []

    pages = []

    for index, match in enumerate(matches):

        start = match.end()

        end = (
            matches[index + 1].start()
            if index + 1 < len(matches)
            else len(text)
        )

        page_text = text[start:end].strip()

        if page_text:
            page_number = int(match.group(1))
            pages.append((page_number, page_text))

    return pages


def chunk_document(
    text: str,
    tokenizer: Any,
    chunk_size: int = 180,
    overlap: int = 30,
) -> list[dict]:
    """
    Split a document into token-based chunks.

    Each chunk maintains its page number
    and sequential chunk index.
    """

    if chunk_size <= 0:
        raise ValueError("Chunk size must be positive.")

    if overlap < 0 or overlap >= chunk_size:
        raise ValueError(
            "Overlap must be smaller than chunk size."
        )

    pages = split_document_pages(text)

    chunks = []

    for page_number, page_text in pages:

        token_ids = tokenizer.encode(
            page_text,
            add_special_tokens=False
        )

        start = 0

        while start < len(token_ids):

            end = min(start + chunk_size, len(token_ids))

            current_tokens = token_ids[start:end]

            chunk_text = tokenizer.decode(
                current_tokens,
                skip_special_tokens=True
            ).strip()

            if chunk_text:

                chunks.append({
                    "chunk_index": len(chunks),
                    "page_number": page_number,
                    "text": chunk_text,
                    "token_count": len(current_tokens),
                })

            if end == len(token_ids):
                break

            start = end - overlap

    return chunks
