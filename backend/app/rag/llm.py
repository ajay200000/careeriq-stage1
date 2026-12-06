
import os

import httpx


OLLAMA_BASE_URL = os.getenv(
    "OLLAMA_BASE_URL",
    "http://127.0.0.1:11434"
).rstrip("/")

OLLAMA_MODEL = os.getenv(
    "OLLAMA_MODEL",
    "qwen3:4b"
)

OLLAMA_TIMEOUT_SECONDS = float(
    os.getenv("OLLAMA_TIMEOUT_SECONDS", "180")
)


class LLMUnavailableError(Exception):
    """Ollama service cannot be reached."""


class LLMGenerationError(Exception):
    """LLM returned an invalid response."""


ANSWER_SCHEMA = {
    "type": "object",
    "properties": {
        "answer": {
            "type": "string"
        },
        "insufficient_evidence": {
            "type": "boolean"
        },
        "citation_ids": {
            "type": "array",
            "items": {
                "type": "string"
            }
        }
    },
    "required": [
        "answer",
        "insufficient_evidence",
        "citation_ids"
    ],
    "additionalProperties": False
}


def generate_structured_response(
    system_prompt: str,
    user_prompt: str,
    response_schema: dict | None = None
) -> str:
    """
    Generate a structured response through Ollama.
    """

    payload = {
        "model": OLLAMA_MODEL,

        "messages": [
            {
                "role": "system",
                "content": system_prompt
            },
            {
                "role": "user",
                "content": user_prompt
            }
        ],

        "stream": False,

        "think": False,

        "format": response_schema or ANSWER_SCHEMA,

        "options": {
            "temperature": 0.1
        },

        "keep_alive": "10m"
    }

    try:

        response = httpx.post(
            f"{OLLAMA_BASE_URL}/api/chat",
            json=payload,
            timeout=httpx.Timeout(
                OLLAMA_TIMEOUT_SECONDS,
                connect=10
            )
        )

        if response.status_code == 404:

            raise LLMUnavailableError(
                f"Model {OLLAMA_MODEL} not found. "
                f"Run: ollama pull {OLLAMA_MODEL}"
            )

        response.raise_for_status()

        data = response.json()

        content = data.get(
            "message", {}
        ).get("content")

        if not isinstance(content, str) or not content.strip():

            raise LLMGenerationError(
                "Ollama returned an empty response."
            )

        return content

    except LLMUnavailableError:
        raise

    except httpx.ConnectError as exc:

        raise LLMUnavailableError(
            "Cannot connect to Ollama. "
            "Check whether the Ollama service is running."
        ) from exc

    except httpx.TimeoutException as exc:

        raise LLMUnavailableError(
            "LLM request timed out."
        ) from exc

    except httpx.HTTPError as exc:

        raise LLMGenerationError(
            "Ollama API request failed."
        ) from exc
