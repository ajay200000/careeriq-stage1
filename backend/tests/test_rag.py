
from app.rag.chunker import chunk_document


class FakeTokenizer:
    """
    Lightweight tokenizer for chunking unit tests.
    Each whitespace-separated word is one fake token.
    """

    def encode(self, text, add_special_tokens=False):
        return text.split()

    def decode(self, token_ids, skip_special_tokens=True):
        return " ".join(token_ids)


def test_chunking_with_overlap_and_pages():

    tokenizer = FakeTokenizer()

    text = """
[PAGE 1]
one two three four five six seven

[PAGE 2]
eight nine ten
"""

    chunks = chunk_document(
        text=text,
        tokenizer=tokenizer,
        chunk_size=5,
        overlap=2,
    )

    assert len(chunks) == 3

    assert chunks[0]["page_number"] == 1
    assert chunks[1]["page_number"] == 1
    assert chunks[2]["page_number"] == 2

    # Verify overlap
    assert chunks[0]["text"].endswith("four five")

    assert chunks[1]["text"].startswith("four five")

    assert chunks[0]["chunk_index"] == 0
    assert chunks[2]["chunk_index"] == 2


def test_docx_without_page_markers():

    tokenizer = FakeTokenizer()

    text = "Python FastAPI Machine Learning"

    chunks = chunk_document(
        text=text,
        tokenizer=tokenizer,
        chunk_size=10,
        overlap=2,
    )

    assert len(chunks) == 1

    assert chunks[0]["page_number"] is None


def test_invalid_overlap():

    tokenizer = FakeTokenizer()

    try:

        chunk_document(
            text="Python developer",
            tokenizer=tokenizer,
            chunk_size=5,
            overlap=5,
        )

        assert False, "Expected ValueError"

    except ValueError:
        assert True
