from pathlib import Path

from fastapi import APIRouter, HTTPException, Query

from app.evaluation.comparison import compare_evaluations
from app.evaluation.history import load_evaluation_history

router = APIRouter(prefix="/evaluation", tags=["Evaluation"])

ARTIFACT_DIRECTORY = Path("benchmark-results")


@router.get("/history")
def get_evaluation_history(
    repository: str | None = Query(default=None, min_length=1),
    model: str | None = Query(default=None, min_length=1),
) -> dict:
    try:
        history = load_evaluation_history(
            ARTIFACT_DIRECTORY,
            repository=repository,
            model=model,
        )
    except ValueError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    return {
        "total_runs": len(history),
        "evaluations": history,
    }


@router.get("/compare")
def compare_latest_evaluations(
    repository: str = Query(min_length=1),
    model: str | None = Query(default=None, min_length=1),
) -> dict:
    try:
        history = load_evaluation_history(
            ARTIFACT_DIRECTORY,
            repository=repository,
            model=model,
        )
    except ValueError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    if len(history) < 2:
        raise HTTPException(
            status_code=404,
            detail="At least two evaluation runs are required for comparison.",
        )

    baseline, current = history[-2:]

    try:
        return compare_evaluations(baseline, current)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
