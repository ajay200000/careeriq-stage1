
import os
from functools import lru_cache

from sentence_transformers import SentenceTransformer


MODEL_NAME = os.getenv(
    "CAREERIQ_EMBEDDING_MODEL",
    "sentence-transformers/all-MiniLM-L6-v2"
)


@lru_cache(maxsize=1)
def get_embedding_model() -> SentenceTransformer:
    """
    Load the embedding model only once.

    CPU is used initially for predictable local execution.
    """

    return SentenceTransformer(
        MODEL_NAME,
        device="cpu"
    )


def embed_texts(texts: list[str]) -> list[list[float]]:
    """
    Convert text into normalized embedding vectors.
    """

    if not texts:
        return []

    model = get_embedding_model()

    embeddings = model.encode(
        texts,
        batch_size=32,
        show_progress_bar=False,
        normalize_embeddings=True,
        convert_to_numpy=True,
    )

    return embeddings.tolist()


def get_embedding_dimension() -> int:

    model = get_embedding_model()

    return model.get_sentence_embedding_dimension()
