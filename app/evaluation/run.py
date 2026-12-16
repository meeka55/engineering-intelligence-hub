import json

from app.core.config import get_settings
from app.evaluation.artifacts import save_evaluation_artifact
from app.evaluation.dataset import BENCHMARK_QUERIES, BENCHMARK_REPOSITORY
from app.evaluation.service import evaluate_repository_retrieval


def main() -> None:
    settings = get_settings()

    report = evaluate_repository_retrieval(
        database_path=settings.database_path,
        repository_name=BENCHMARK_REPOSITORY,
        benchmark=BENCHMARK_QUERIES,
    )

    artifact_path = save_evaluation_artifact(
        report,
        BENCHMARK_QUERIES,
        "benchmark-results",
    )

    print("Evaluation completed.")
    print(f"Repository: {report['repository']}")
    print(f"Model: {report['model']}")
    print(f"Artifact: {artifact_path}")

    print("\nRetrieval metrics:")
    print(
        json.dumps(
            report["retrievers"],
            indent=2,
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
