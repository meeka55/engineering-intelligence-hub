# Retrieval Evaluation Results

This directory stores timestamped JSON artifacts from repository retrieval benchmarks.

## Run the benchmark

From the project root:

```bash
PYTHONPATH=. python -m app.evaluation.run
```

Each execution creates a new JSON artifact. Existing results are preserved.

## Benchmark configuration

- Repository: `enterprise-sso-iam-lab`
- Benchmark queries: 10
- Evaluation cutoff: `k=5`
- Retrievers: Keyword, Semantic, Hybrid (Reciprocal Rank Fusion)
- Embedding model: `BAAI/bge-small-en-v1.5`

## Evaluation metrics

| Metric | Meaning |
|---|---|
| Precision@5 | Fraction of the top 5 retrieved files that are relevant |
| Recall@5 | Fraction of relevant files retrieved in the top 5 |
| MRR | Mean Reciprocal Rank of the first relevant result |

## Initial benchmark baseline

| Metric | Keyword | Semantic | Hybrid |
|---|---:|---:|---:|
| Precision@5 | 0.42 | 0.44 | 0.42 |
| Recall@5 | 0.85 | 0.90 | 0.867 |
| MRR | 0.833 | 0.95 | 0.95 |

These results are the initial baseline, not a guarantee of performance on other repositories or query distributions.

## Artifact format

Each JSON file records:

- Evaluation timestamp (UTC)
- Repository and embedding model
- Evaluation cutoff and candidate limit
- Benchmark queries and expected relevant files
- Aggregate retrieval metrics
- Per-query retrieved files and metrics

Artifact filenames use the format:

`retrieval-evaluation-<UTC timestamp>.json`
