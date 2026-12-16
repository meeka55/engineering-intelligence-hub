import json
from datetime import datetime
from pathlib import Path


def load_evaluation_history(
    artifact_directory: str | Path,
    repository: str | None = None,
    model: str | None = None,
) -> list[dict]:
    """Load and chronologically sort saved retrieval evaluations."""

    artifact_directory = Path(artifact_directory)
    artifacts = []

    for path in artifact_directory.glob("retrieval-evaluation-*.json"):
        try:
            with path.open("r", encoding="utf-8") as file:
                artifact = json.load(file)

            evaluated_at = datetime.fromisoformat(artifact["evaluated_at"])

        except (OSError, json.JSONDecodeError, KeyError, TypeError, ValueError) as exc:
            raise ValueError(
                f"Invalid evaluation artifact: {path}"
            ) from exc

        if repository and artifact.get("repository") != repository:
            continue

        if model and artifact.get("model") != model:
            continue

        artifacts.append((evaluated_at, artifact))

    artifacts.sort(key=lambda item: item[0])

    return [artifact for _, artifact in artifacts]
