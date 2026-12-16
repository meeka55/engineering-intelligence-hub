# Engineering Intelligence Hub

**AI-powered Engineering & Security Intelligence Platform**

Engineering Intelligence Hub is a source-grounded knowledge platform designed to help
engineering and security teams understand software repositories, technical
documentation, system architecture, and security controls.

The platform will use Retrieval-Augmented Generation (RAG), hybrid search,
reranking, and code intelligence to deliver evidence-backed answers with source
references.

## Project Goals

- Index source code and technical documentation.
- Answer engineering questions using retrieved project evidence.
- Explain application architecture and code dependencies.
- Identify potential security weaknesses for human review.
- Provide traceable answers with file and line references.
- Evaluate retrieval quality and reduce unsupported answers.

## Implemented Architecture

1. Repository ingestion and text chunking.
2. SQLite storage with FTS5 full-text indexing.
3. Keyword and semantic retrieval.
4. Hybrid retrieval using Reciprocal Rank Fusion (RRF).
5. Evaluation using Precision@K, Recall@K, and MRR.
6. FastAPI endpoints for ingestion, search, and evaluation history/comparison.

## Technology Stack

| Component | Technology |
|---|---|
| Backend API | Python, FastAPI |
| Configuration | Pydantic Settings |
| Storage | SQLite, FTS5 |
| Embeddings | Sentence Transformers, PyTorch |
| Keyword retrieval | SQLite FTS5 |
| Semantic retrieval | Sentence Transformers |
| Hybrid retrieval | Reciprocal Rank Fusion |
| Evaluation | Precision@K, Recall@K, MRR |
| Testing | Pytest |

## Current Features

- FastAPI application foundation.
- Environment-based application configuration.
- Structured application logging.
- Root and health-check endpoints.
- Interactive OpenAPI documentation.
- Automated API tests.

## Project Structure

```text
engineering-intelligence-hub/
├── app/
│   ├── api/
│   ├── core/
│   ├── evaluation/
│   ├── ingestion/
│   ├── rag/
│   ├── retrieval/
│   ├── security/
│   └── main.py
├── docs/
├── tests/
├── .env.example
├── .gitignore
├── pyproject.toml
├── requirements.txt
└── README.md
```

## Local Development

### 1. Clone the repository

```bash
git clone https://github.com/meeka55/engineering-intelligence-hub.git
cd engineering-intelligence-hub
```

### 2. Create a virtual environment

```bash
python -m venv .venv
source .venv/bin/activate
```

### 3. Install dependencies

```bash
python -m pip install -r requirements.txt
```

### 4. Configure environment variables

```bash
cp .env.example .env
```

### 5. Start the application

```bash
python -m uvicorn app.main:app --reload
```

## API Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/` | Application information |
| GET | `/health` | Health check |
| GET | `/docs` | Interactive API documentation |

## Run Tests

```bash
python -m pytest -q
```

## Security Principles

- Never commit credentials, API keys, or local environment files.
- Treat ingested repository content as untrusted input.
- Keep source references attached to generated answers.
- Do not present unverified security observations as confirmed vulnerabilities.
- Require human review before acting on security findings.

## Development Status

**Implemented:** Repository ingestion, chunking, SQLite FTS5 keyword search, semantic retrieval, hybrid retrieval, benchmark evaluation, evaluation artifacts, and evaluation history/comparison APIs.

**Current scope:** Retrieval and evaluation. LLM-generated answers, cross-encoder reranking, and production-grade automated security analysis are future extensions.

**Test status:** 175 automated tests passed in the latest full-suite run.

## License

MIT License. See [LICENSE](LICENSE).
