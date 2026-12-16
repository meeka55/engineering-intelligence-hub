import numpy as np
import pytest

from app.retrieval.embeddings import (
    EMBEDDING_DIMENSIONS,
    embed_documents,
    embed_query,
    get_embedding_model,
)


def test_embed_documents_returns_correct_dimensions():
    vectors = embed_documents(
        [
            "JWT validation verifies access tokens.",
            "Audit logging records security events.",
        ]
    )

    assert len(vectors) == 2
    assert all(len(vector) == EMBEDDING_DIMENSIONS for vector in vectors)


def test_embed_documents_returns_normalized_vectors():
    vectors = embed_documents(["JWT token validation"])

    norm = np.linalg.norm(vectors[0])

    assert norm == pytest.approx(1.0, abs=0.01)


def test_embed_query_returns_correct_dimensions():
    vector = embed_query("How are access tokens verified?")

    assert len(vector) == EMBEDDING_DIMENSIONS
    assert all(isinstance(value, float) for value in vector)


def test_embed_query_returns_normalized_vector():
    vector = embed_query("Audit event recording")

    assert np.linalg.norm(vector) == pytest.approx(1.0, abs=0.01)


def test_embedding_model_is_cached():
    first = get_embedding_model()
    second = get_embedding_model()

    assert first is second


def test_empty_document_list_returns_empty_results():
    assert embed_documents([]) == []


@pytest.mark.parametrize("text", ["", "   ", None])
def test_embed_query_rejects_invalid_input(text):
    with pytest.raises(ValueError):
        embed_query(text)


@pytest.mark.parametrize("texts", [[""], ["   "], ["valid text", ""]])
def test_embed_documents_rejects_invalid_input(texts):
    with pytest.raises(ValueError):
        embed_documents(texts)
