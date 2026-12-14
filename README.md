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

## Planned Architecture

1. **Ingestion:** Repository and document parsing.
2. **Processing:** Code analysis, metadata extraction, and chunking.
3. **Retrieval:** Vector search, BM25, and reranking.
4. **RAG:** Context assembly and evidence-grounded generation.
5. **Security Intelligence:** Security analysis and control mapping.
6. **Evaluation:** Retrieval, answer quality, and security testing.

## Technology Stack

| Component | Technology |
|---|---|
| Backend | Python, FastAPI |
| Configuration | Pydantic Settings |
| RAG orchestration | LangChain or custom pipeline |
| Embeddings | Sentence Transformers |
| Vector database | Qdrant |
| Keyword retrieval | BM25 |
| Reranking | Cross-encoder |
| Code analysis | Python AST, Tree-sitter |
| Testing | Pytest |
| Deployment | Docker |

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

**Current milestone:** Application foundation completed.

Upcoming milestones:

- Repository and document ingestion.
- Code-aware parsing and chunking.
- Hybrid retrieval and reranking.
- Evidence-grounded RAG.
- Engineering and security intelligence.
- Evaluation and deployment.

## License

MIT License. See [LICENSE](LICENSE).
