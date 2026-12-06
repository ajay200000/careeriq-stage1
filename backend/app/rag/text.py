"""Shared text normalisation helpers for retrieval and evaluation."""

import re

# Keep technology names such as c++, c#, node.js and scikit-learn intact.
TOKEN_PATTERN = re.compile(
    r"[a-z0-9](?:[a-z0-9+#._-]*[a-z0-9+#])?"
)


STOPWORDS = frozenset(
    {
        "a",
        "about",
        "after",
        "all",
        "also",
        "an",
        "and",
        "any",
        "are",
        "as",
        "at",
        "be",
        "been",
        "before",
        "being",
        "between",
        "both",
        "but",
        "by",
        "can",
        "could",
        "did",
        "do",
        "does",
        "doing",
        "during",
        "each",
        "few",
        "for",
        "from",
        "further",
        "had",
        "has",
        "have",
        "having",
        "he",
        "her",
        "here",
        "hers",
        "him",
        "his",
        "how",
        "i",
        "if",
        "in",
        "into",
        "is",
        "it",
        "its",
        "just",
        "me",
        "more",
        "most",
        "my",
        "no",
        "nor",
        "not",
        "now",
        "of",
        "off",
        "on",
        "once",
        "only",
        "or",
        "other",
        "our",
        "out",
        "over",
        "own",
        "same",
        "she",
        "should",
        "so",
        "some",
        "such",
        "than",
        "that",
        "the",
        "their",
        "them",
        "then",
        "there",
        "these",
        "they",
        "this",
        "those",
        "through",
        "to",
        "too",
        "under",
        "until",
        "up",
        "very",
        "was",
        "we",
        "were",
        "what",
        "when",
        "where",
        "which",
        "while",
        "who",
        "whom",
        "why",
        "will",
        "with",
        "would",
        "you",
        "your",
        "yours",
    }
)


def tokenize(
    text: str,
    remove_stopwords: bool = True,
) -> list[str]:
    """Convert text into lowercase lexical tokens.

    The tokenizer intentionally keeps technology punctuation so that
    ``c++``, ``c#``, ``node.js`` and ``scikit-learn`` remain searchable.
    """

    if not text:
        return []

    tokens: list[str] = []

    for match in TOKEN_PATTERN.finditer(text.lower()):

        token = match.group(0).strip("._-")

        if not token:
            continue

        if remove_stopwords and token in STOPWORDS:
            continue

        tokens.append(token)

    return tokens


def token_set(text: str) -> set[str]:
    """Return the unique lexical tokens in a piece of text."""

    return set(tokenize(text))


def term_coverage(
    query_terms: list[str],
    text: str,
) -> float:
    """Return the fraction of query tokens present in ``text``."""

    query_tokens = {
        token
        for term in query_terms
        for token in tokenize(term)
    }

    if not query_tokens:
        return 0.0

    text_tokens = token_set(text)

    return len(query_tokens & text_tokens) / len(query_tokens)
