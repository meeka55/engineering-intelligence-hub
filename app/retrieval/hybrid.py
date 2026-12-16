from collections import defaultdict


DEFAULT_RRF_K = 60


def reciprocal_rank_fusion(
    ranked_lists: list[list[dict]],
    limit: int = 10,
    k: int = DEFAULT_RRF_K,
) -> list[dict]:
    """Combine ranked retrieval results using Reciprocal Rank Fusion."""

    if not 1 <= limit <= 100:
        raise ValueError("Result limit must be between 1 and 100.")

    if k < 1:
        raise ValueError("RRF constant must be at least 1.")

    scores = defaultdict(float)
    documents = {}
    ranks = defaultdict(dict)

    for source_index, results in enumerate(ranked_lists):
        source_name = f"source_{source_index + 1}"

        for rank, document in enumerate(results, start=1):
            chunk_id = document.get("chunk_id")

            if not isinstance(chunk_id, str) or not chunk_id:
                raise ValueError(
                    "Every retrieval result must contain a chunk_id."
                )

            scores[chunk_id] += 1.0 / (k + rank)
            ranks[chunk_id][source_name] = rank

            if chunk_id not in documents:
                documents[chunk_id] = dict(document)

    fused_results = []

    for chunk_id, score in scores.items():
        result = documents[chunk_id]
        result["rrf_score"] = score
        result["retrieval_ranks"] = ranks[chunk_id]
        fused_results.append(result)

    fused_results.sort(
        key=lambda item: (
            -item["rrf_score"],
            item["path"],
            item["start_line"],
            item["chunk_id"],
        )
    )

    return fused_results[:limit]
