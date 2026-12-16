METRICS = ("precision_at_k", "recall_at_k", "mrr")


def compare_evaluations(baseline: dict, current: dict) -> dict:
    """Compare retrieval metrics between two compatible evaluations."""

    for field in ("repository", "evaluation_k", "benchmark"):
        if baseline.get(field) != current.get(field):
            raise ValueError(
                f"Cannot compare evaluations with different {field} values."
            )

    baseline_retrievers = baseline.get("retrievers", {})
    current_retrievers = current.get("retrievers", {})

    if set(baseline_retrievers) != set(current_retrievers):
        raise ValueError("Evaluations must contain the same retrievers.")

    comparisons = {}

    for retriever in sorted(baseline_retrievers):
        old_metrics = baseline_retrievers[retriever].get("metrics", {})
        new_metrics = current_retrievers[retriever].get("metrics", {})

        comparisons[retriever] = {}

        for metric in METRICS:
            old_value = old_metrics[metric]
            new_value = new_metrics[metric]
            delta = new_value - old_value

            if delta > 0:
                status = "improved"
            elif delta < 0:
                status = "regressed"
            else:
                status = "unchanged"

            percentage_change = (
                (delta / old_value) * 100
                if old_value != 0
                else None
            )

            comparisons[retriever][metric] = {
                "baseline": old_value,
                "current": new_value,
                "absolute_change": delta,
                "percentage_change": percentage_change,
                "status": status,
            }

    return {
        "repository": current["repository"],
        "baseline_model": baseline.get("model"),
        "current_model": current.get("model"),
        "evaluation_k": current["evaluation_k"],
        "comparisons": comparisons,
    }
