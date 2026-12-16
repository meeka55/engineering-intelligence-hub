from functools import lru_cache

import numpy as np
from fastembed import TextEmbedding


DEFAULT_MODEL = "BAAI/bge-small-en-v1.5"
EMBEDDING_DIMENSIONS = 384


@lru_cache(maxsize=1)
def get_embedding_model(
    model_name: str = DEFAULT_MODEL,
) -> TextEmbedding:
    """Load and cache the local embedding model."""
    return TextEmbedding(model_name=model_name)


def embed_documents(
    texts: list[str],
    model_name: str = DEFAULT_MODEL,
) -> list[list[float]]:
    """Generate normalized embeddings for source documents."""

    if not texts:
        return []

    if any(not isinstance(text, str) or not text.strip() for text in texts):
        raise ValueError("Document texts must be non-empty strings.")

    model = get_embedding_model(model_name)

    vectors = model.embed(texts)

    return [
        np.asarray(vector, dtype=np.float32).tolist()
        for vector in vectors
    ]


def embed_query(
    query: str,
    model_name: str = DEFAULT_MODEL,
) -> list[float]:
    """Generate a normalized embedding for a search query."""

    if not isinstance(query, str) or not query.strip():
        raise ValueError("Search query must be a non-empty string.")

    model = get_embedding_model(model_name)

    vector = next(model.query_embed(query))

    return np.asarray(vector, dtype=np.float32).tolist()
