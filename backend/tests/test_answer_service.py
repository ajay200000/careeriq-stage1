
import json

from app.rag import answer_service


SAMPLE_CHUNK = {
    "document_id": "resume-123",
    "filename": "resume.pdf",
    "document_type": "resume",
    "chunk_index": 0,
    "page_number": 1,
    "text": "The candidate has experience in Python and FastAPI."
}


def test_answer_with_valid_citation(monkeypatch):

    monkeypatch.setattr(
        answer_service,
        "search_documents",
        lambda **kwargs: [SAMPLE_CHUNK]
    )

    def mock_llm(system_prompt, user_prompt):

        return json.dumps({
            "answer": "The candidate knows Python and FastAPI [S1].",
            "insufficient_evidence": False,
            "citation_ids": ["S1"]
        })

    monkeypatch.setattr(
        answer_service,
        "generate_structured_response",
        mock_llm
    )

    result = answer_service.answer_question(
        query="Which programming languages are mentioned?"
    )

    assert result["insufficient_evidence"] is False

    assert len(result["citations"]) == 1

    assert result["citations"][0]["source_id"] == "S1"


def test_invalid_citation_fails_closed(monkeypatch):

    monkeypatch.setattr(
        answer_service,
        "search_documents",
        lambda **kwargs: [SAMPLE_CHUNK]
    )

    def mock_llm(system_prompt, user_prompt):

        return json.dumps({
            "answer": "The candidate knows Python [S99].",
            "insufficient_evidence": False,
            "citation_ids": ["S99"]
        })

    monkeypatch.setattr(
        answer_service,
        "generate_structured_response",
        mock_llm
    )

    result = answer_service.answer_question(
        query="Which programming languages are mentioned?"
    )

    assert result["insufficient_evidence"] is True

    assert result["citations"] == []


def test_insufficient_evidence(monkeypatch):

    monkeypatch.setattr(
        answer_service,
        "search_documents",
        lambda **kwargs: [SAMPLE_CHUNK]
    )

    def mock_llm(system_prompt, user_prompt):

        return json.dumps({
            "answer": "No relevant information found.",
            "insufficient_evidence": True,
            "citation_ids": []
        })

    monkeypatch.setattr(
        answer_service,
        "generate_structured_response",
        mock_llm
    )

    result = answer_service.answer_question(
        query="What is the candidate's salary?"
    )

    assert result["insufficient_evidence"] is True
    assert len(result["citations"]) == 0
