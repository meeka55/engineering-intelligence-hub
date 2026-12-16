# Engineering Intelligence Hub

**AI-powered Engineering & Security Repository Intelligence Platform**

Engineering Intelligence Hub is a source-grounded repository intelligence platform that ingests software repositories, indexes source code and documentation, and retrieves relevant engineering information through keyword, semantic, and hybrid search.

It includes a retrieval evaluation framework that compares search quality using Precision@K, Recall@K, and Mean Reciprocal Rank (MRR).

## Table of Contents

- [Overview](#overview)
- [Key Features](#key-features)
- [System Architecture](#system-architecture)
- [Retrieval Pipeline](#retrieval-pipeline)
- [Technology Stack](#technology-stack)
- [Project Structure](#project-structure)
- [Installation](#installation)
- [API Reference](#api-reference)
- [Evaluation Results](#evaluation-results)
- [Testing](#testing)
- [Security Considerations](#security-considerations)
- [Limitations and Future Work](#limitations-and-future-work)
- [License](#license)

## Overview

The platform helps engineering and security teams search repository content and retrieve relevant implementation evidence.

Its current scope includes:

- Repository ingestion and source-code chunking.
- Persistent storage and full-text indexing.
- Semantic embeddings and vector similarity retrieval.
- Hybrid retrieval using Reciprocal Rank Fusion.
- Reproducible retrieval benchmarks and evaluation history.
- FastAPI endpoints for ingestion, search, and evaluation.

## Key Features

- **Repository ingestion:** Safely scans supported source-code and documentation files.
- **Contextual chunking:** Supports AST-aware Python chunking and line-based chunking.
- **Keyword search:** SQLite FTS5 full-text search with BM25 ranking.
- **Semantic search:** Local embeddings using FastEmbed.
- **Hybrid search:** Combines keyword and semantic rankings using Reciprocal Rank Fusion.
- **Evaluation:** Measures Precision@K, Recall@K, and MRR.
- **Evaluation artifacts:** Saves timestamped JSON benchmark reports.
- **Evaluation comparison:** Exposes evaluation history and comparison APIs.

## System Architecture

```mermaid
flowchart TD
    A[Software Repository] --> B[Repository Ingestion]
    B --> C[File Validation and Filtering]
    C --> D[Source Code Chunking]
    D --> E[SQLite Storage]
    E --> F[FTS5 Keyword Index]
    E --> G[FastEmbed Embeddings]
    F --> H[Keyword Retrieval]
    G --> I[Semantic Retrieval]
    H --> J[Hybrid Retrieval - RRF]
    I --> J
    J --> K[Search API Results]
    J --> L[Retrieval Evaluation]
    L --> M[Evaluation Artifacts]
    M --> N[Evaluation History and Comparison API]
```

### Architecture Components

| Component | Responsibility |
|---|---|
| FastAPI | Ingestion, search, and evaluation APIs |
| Ingestion | Repository validation, scanning, and chunking |
| SQLite | Persistent storage for chunks and metadata |
| FTS5 | Full-text keyword retrieval |
| FastEmbed | Local semantic embeddings |
| Hybrid retrieval | Combines keyword and semantic rankings |
| Evaluation | Measures retrieval quality and stores reports |

## Retrieval Pipeline

1. **Ingest:** Scan a repository and identify supported files.
2. **Chunk:** Split source code and documentation into manageable sections.
3. **Store:** Persist chunks and metadata in SQLite.
4. **Index:** Build keyword indexes and generate semantic embeddings.
5. **Retrieve:** Execute keyword, semantic, or hybrid search.
6. **Evaluate:** Compare retrieval strategies against labelled benchmark queries.

### Reciprocal Rank Fusion

Hybrid retrieval uses Reciprocal Rank Fusion (RRF):

`score(d) = sum(1 / (k + rank(d)))`

The default RRF constant is `k = 60`.

## Technology Stack

| Layer | Technology |
|---|---|
| Language | Python |
| API framework | FastAPI |
| Configuration | Pydantic Settings |
| Database | SQLite |
| Full-text search | SQLite FTS5 |
| Embedding engine | FastEmbed |
| Embedding model | BAAI/bge-small-en-v1.5 |
| Embedding dimensions | 384 |
| Hybrid ranking | Reciprocal Rank Fusion |
| Evaluation | Precision@K, Recall@K, MRR |
| Testing | Pytest |


## Project Structure

```text
app/
├── api/
├── core/
├── evaluation/
├── ingestion/
├── retrieval/
├── storage/
└── main.py

benchmark-results/
tests/
requirements.txt
pyproject.toml
README.md
```

## Installation

### Prerequisites

- Python 3.11 or later
- Git

### Setup

```bash
git clone https://github.com/meeka55/engineering-intelligence-hub.git
cd engineering-intelligence-hub
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python -m uvicorn app.main:app --reload
```

API documentation: `http://127.0.0.1:8000/docs`

## API Reference

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/` | Application information |
| GET | `/health` | Health check |
| POST | `/repositories/{repository_name}/ingest` | Ingest repository files |
| GET | `/repositories/{repository_name}/search` | Keyword search |
| POST | `/repositories/{repository_name}/embed` | Generate semantic embeddings |
| GET | `/repositories/{repository_name}/semantic-search` | Semantic search |
| GET | `/repositories/{repository_name}/hybrid-search` | Hybrid RRF search |
| GET | `/evaluation/history` | Retrieve evaluation history |
| GET | `/evaluation/compare` | Compare evaluation results |

Interactive API documentation is available at `/docs` when the application is running.

## Evaluation Results

The retrieval evaluation uses a labelled benchmark dataset containing 10 engineering and security queries against the `enterprise-sso-iam-lab` repository.

### Benchmark Configuration

- Embedding model: `BAAI/bge-small-en-v1.5`
- Embedding dimensions: 384
- Evaluation queries: 10
- Evaluation cutoff: K = 5
- Candidate retrieval limit: 25
- RRF constant: 60

### Recorded Results

| Strategy | Precision@5 | Recall@5 | MRR |
|---|---:|---:|---:|
| Keyword | 0.42 | 0.85 | 0.8333 |
| Semantic | 0.44 | 0.90 | 0.95 |
| Hybrid RRF | 0.42 | 0.8667 | 0.95 |

Semantic retrieval achieved the highest recorded Precision@5 and Recall@5. Semantic and hybrid retrieval achieved the same MRR in this benchmark.

![Retrieval strategy benchmark comparison](benchmark-results/retrieval-comparison.svg)

### Run Evaluation

```bash
PYTHONPATH=. python -m app.evaluation.run
```

Ensure the benchmark repository is available, ingested, and embedded before running evaluation. Timestamped JSON reports are stored in `benchmark-results/`.

## Testing

The project includes automated tests covering ingestion, chunking, storage, keyword retrieval, embeddings, hybrid retrieval, evaluation, and API behaviour.

Run the complete test suite:

```bash
PYTHONPATH=. pytest -q
```

Latest recorded full-suite result: **175 tests passed**.

## Security Considerations

- Repository ingestion is restricted to the configured workspace.
- Symlinks and files outside the allowed repository boundary are rejected.
- Generated and dependency directories are excluded from ingestion.
- File size limits and supported file types reduce ingestion risk.
- Repository content must be treated as untrusted input.
- Never commit credentials, API keys, or local environment files.
- Retrieved code and documentation should be reviewed before making security decisions.

## Limitations and Future Work

The current implementation focuses on repository ingestion, retrieval, and evaluation. It does not yet generate LLM-based answers or perform autonomous vulnerability analysis.

Potential extensions include:

- Retrieval-Augmented Generation (RAG) with source-grounded answers.
- Cross-encoder reranking.
- Code dependency and architecture analysis.
- Security analysis workflows with human approval.
- Retrieval observability and expanded benchmark datasets.

## License

This project is distributed under the MIT License. See [LICENSE](LICENSE).
