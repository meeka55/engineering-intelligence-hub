from collections.abc import Callable

from app.evaluation.metrics import (
    mean_reciprocal_rank,
    precision_at_k,
    recall_at_k,
)


def evaluate_retriever(
    benchmark: list[dict],
    retrieve: Callable[[str, int], list[dict]],
    k: int = 5,
) -> dict:
    """Evaluate a retrieval function against expected relevant file paths."""

    if not isinstance(k, int) or isinstance(k, bool) or k < 1:
        raise ValueError("k must be a positive integer.")

    if not benchmark:
        raise ValueError("Benchmark must contain at least one query.")

    query_results = []

    for index, case in enumerate(benchmark):
        if not isinstance(case, dict):
            raise ValueError(f"Benchmark case {index} must be a dictionary.")

        query = case.get("query")
        relevant_files = case.get("relevant_files")

        if not isinstance(query, str) or not query.strip():
            raise ValueError(
                f"Benchmark case {index} must contain a non-empty query."
            )

        if (
            not isinstance(relevant_files, (list, set, tuple))
            or not relevant_files
            or any(
                not isinstance(path, str) or not path.strip()
                for path in relevant_files
            )
        ):
            raise ValueError(
                f"Benchmark case {index} must contain relevant file paths."
            )

        relevant = set(relevant_files)
        raw_results = retrieve(query, k)

        if not isinstance(raw_results, list):
            raise ValueError("Retriever must return a list of result dictionaries.")

        retrieved_files = []
        seen_files = set()

        for result in raw_results:
            if not isinstance(result, dict):
                raise ValueError("Every retrieval result must be a dictionary.")

            path = result.get("path")

            if not isinstance(path, str) or not path.strip():
                raise ValueError(
                    "Every retrieval result must contain a non-empty path."
                )

            if path not in seen_files:
                seen_files.add(path)
                retrieved_files.append(path)

        retrieved_files = retrieved_files[:k]

        query_results.append(
            {
                "query": query,
                "relevant_files": sorted(relevant),
                "retrieved_files": retrieved_files,
                "precision_at_k": precision_at_k(
                    retrieved_files,
                    relevant,
                    k,
                ),
                "recall_at_k": recall_at_k(
                    retrieved_files,
                    relevant,
                    k,
                ),
                "mrr": mean_reciprocal_rank(
                    retrieved_files,
                    relevant,
                ),
            }
        )

    query_count = len(query_results)

    return {
        "total_queries": query_count,
        "k": k,
        "metrics": {
            "precision_at_k": sum(
                item["precision_at_k"] for item in query_results
            ) / query_count,
            "recall_at_k": sum(
                item["recall_at_k"] for item in query_results
            ) / query_count,
            "mrr": sum(
                item["mrr"] for item in query_results
            ) / query_count,
        },
        "query_results": query_results,
    }
