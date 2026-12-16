def precision_at_k(
    retrieved: list[str],
    relevant: set[str],
    k: int,
) -> float:
    """Calculate Precision@K using unique retrieved document IDs."""

    _validate_k(k)

    if not retrieved:
        return 0.0

    top_k = retrieved[:k]
    unique_results = set(top_k)

    return len(unique_results.intersection(relevant)) / k


def recall_at_k(
    retrieved: list[str],
    relevant: set[str],
    k: int,
) -> float:
    """Calculate Recall@K using unique retrieved document IDs."""

    _validate_k(k)

    if not relevant:
        return 0.0

    top_k = set(retrieved[:k])

    return len(top_k.intersection(relevant)) / len(relevant)


def mean_reciprocal_rank(
    retrieved: list[str],
    relevant: set[str],
) -> float:
    """Calculate reciprocal rank of the first relevant result."""

    if not relevant:
        return 0.0

    for rank, document_id in enumerate(retrieved, start=1):
        if document_id in relevant:
            return 1.0 / rank

    return 0.0


def _validate_k(k: int) -> None:
    if not isinstance(k, int) or isinstance(k, bool) or k < 1:
        raise ValueError("k must be a positive integer.")
