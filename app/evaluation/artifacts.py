import json
from datetime import datetime, timezone
from pathlib import Path


def save_evaluation_artifact(
    report: dict,
    benchmark: list[dict],
    output_directory: str | Path,
) -> Path:
    """Save a reproducible retrieval evaluation as a timestamped JSON file."""

    output_directory = Path(output_directory)
    output_directory.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now(timezone.utc)
    timestamp_text = timestamp.strftime("%Y%m%dT%H%M%S%fZ")

    artifact = {
        "schema_version": 1,
        "evaluated_at": timestamp.isoformat(),
        "repository": report["repository"],
        "model": report["model"],
        "evaluation_k": report["evaluation_k"],
        "candidate_limit": report["candidate_limit"],
        "benchmark": benchmark,
        "retrievers": report["retrievers"],
    }

    output_path = output_directory / (
        f"retrieval-evaluation-{timestamp_text}.json"
    )

    with output_path.open("x", encoding="utf-8") as file:
        json.dump(
            artifact,
            file,
            indent=2,
            ensure_ascii=False,
        )
        file.write("\n")

    return output_path
