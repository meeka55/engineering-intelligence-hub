from pathlib import Path

from app.evaluation.benchmark import evaluate_retriever
from app.retrieval.embeddings import DEFAULT_MODEL, embed_query
from app.retrieval.hybrid import reciprocal_rank_fusion
from app.retrieval.keyword import keyword_search_chunks
from app.storage.sqlite import semantic_search_chunks


def evaluate_repository_retrieval(
    database_path: str | Path,
    repository_name: str,
    benchmark: list[dict],
    k: int = 5,
    model_name: str = DEFAULT_MODEL,
) -> dict:
    """Compare keyword, semantic and hybrid retrieval on one benchmark."""

    if not 1 <= k <= 100:
        raise ValueError("k must be between 1 and 100.")

    candidate_limit = min(max(k * 5, 20), 100)

    def keyword_retriever(query: str, limit: int) -> list[dict]:
        return keyword_search_chunks(
            database_path,
            repository_name,
            query,
            candidate_limit,
        )

    def semantic_retriever(query: str, limit: int) -> list[dict]:
        query_vector = embed_query(query, model_name)

        return semantic_search_chunks(
            database_path,
            repository_name,
            query_vector,
            model_name,
            candidate_limit,
        )

    def hybrid_retriever(query: str, limit: int) -> list[dict]:
        keyword_results = keyword_retriever(query, candidate_limit)
        semantic_results = semantic_retriever(query, candidate_limit)

        if not semantic_results:
            raise ValueError(
                "Semantic index is unavailable or empty. "
                "Embed the repository before running the benchmark."
            )

        return reciprocal_rank_fusion(
            [keyword_results, semantic_results],
            limit=candidate_limit,
        )

    semantic_results = evaluate_retriever(
        benchmark,
        semantic_retriever,
        k,
    )

    keyword_results = evaluate_retriever(
        benchmark,
        keyword_retriever,
        k,
    )

    hybrid_results = evaluate_retriever(
        benchmark,
        hybrid_retriever,
        k,
    )

    return {
        "repository": repository_name,
        "model": model_name,
        "candidate_limit": candidate_limit,
        "evaluation_k": k,
        "retrievers": {
            "keyword": keyword_results,
            "semantic": semantic_results,
            "hybrid": hybrid_results,
        },
    }
