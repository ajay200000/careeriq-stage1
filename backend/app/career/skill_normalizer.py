
import re
import unicodedata


ALIASES = {
    "lang chain": "langchain",
    "lang graph": "langgraph",

    "fast api": "fastapi",

    "react js": "react",
    "react.js": "react",

    "next js": "nextjs",
    "next.js": "nextjs",

    "node js": "nodejs",
    "node.js": "nodejs",

    "google cloud platform": "gcp",
    "google cloud": "gcp",

    "amazon web services": "aws",

    "postgre sql": "postgresql",
    "postgres": "postgresql",

    "scikit learn": "scikit-learn",
    "sklearn": "scikit-learn",

    "retrieval augmented generation": "rag",
    "retrieval-augmented generation": "rag",

    "genai": "generative ai",
    "gen ai": "generative ai",

    "large language models": "llm",
    "large language model": "llm",

    "pytorch": "pytorch",
    "py torch": "pytorch",
}


def normalize_key(value: str) -> str:
    """Normalize punctuation and whitespace."""

    value = unicodedata.normalize(
        "NFKC",
        value
    )

    value = value.casefold().strip()

    value = re.sub(
        r"[^a-z0-9+#.]+",
        " ",
        value
    )

    return " ".join(value.split())


_NORMALIZED_ALIASES = {
    normalize_key(alias): canonical
    for alias, canonical in ALIASES.items()
}


def normalize_skill(skill: str) -> str:
    """
    Map known skill aliases to canonical names.

    Unknown skills remain normalized text.
    """

    normalized = normalize_key(skill)

    return _NORMALIZED_ALIASES.get(
        normalized,
        normalized
    )
