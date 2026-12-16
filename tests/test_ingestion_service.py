import pytest

from app.ingestion.service import ingest_repository


def test_ingests_repository_and_returns_summary(tmp_path):
    (tmp_path / "app.py").write_text(
        "def hello():\n    return 'world'\n",
        encoding="utf-8",
    )
    (tmp_path / "README.md").write_text(
        "# Project\n\nEngineering intelligence platform.\n",
        encoding="utf-8",
    )

    result = ingest_repository(tmp_path)

    assert result.repository_name == tmp_path.name
    assert result.total_files == 2
    assert result.total_chunks == 2
    assert result.language_counts == {
        "markdown": 1,
        "python": 1,
    }


def test_ingestion_preserves_source_locations(tmp_path):
    (tmp_path / "app.py").write_text(
        "\n".join(f"line_{i}" for i in range(1, 11)),
        encoding="utf-8",
    )

    result = ingest_repository(
        tmp_path,
        chunk_size_lines=4,
        overlap_lines=2,
    )

    assert result.total_chunks == 4
    assert result.chunks[0].start_line == 1
    assert result.chunks[-1].end_line == 10
    assert all(chunk.path == "app.py" for chunk in result.chunks)


def test_ingestion_ignores_unsupported_files(tmp_path):
    (tmp_path / "app.py").write_text("pass", encoding="utf-8")
    (tmp_path / "image.png").write_bytes(b"image")

    result = ingest_repository(tmp_path)

    assert result.total_files == 1
    assert result.total_chunks == 1


def test_ingestion_returns_empty_result_for_empty_repository(tmp_path):
    result = ingest_repository(tmp_path)

    assert result.total_files == 0
    assert result.total_chunks == 0
    assert result.language_counts == {}


def test_ingestion_rejects_invalid_chunk_configuration(tmp_path):
    (tmp_path / "app.py").write_text("pass", encoding="utf-8")

    with pytest.raises(ValueError):
        ingest_repository(tmp_path, chunk_size_lines=0)


def test_ingestion_adds_cross_file_context_without_changing_source(tmp_path):
    app_dir = tmp_path / "app"
    app_dir.mkdir()

    audit_source = (
        "def record_audit_event(event, outcome):\n"
        "    persist(event, outcome)\n"
        "\n"
        "def persist(event, outcome):\n"
        "    pass\n"
    )
    main_source = (
        "from app.audit import record_audit_event\n"
        "\n"
        "def auth_callback():\n"
        "    record_audit_event('authentication', 'success')\n"
    )

    (app_dir / "audit.py").write_text(audit_source, encoding="utf-8")
    (app_dir / "main.py").write_text(main_source, encoding="utf-8")

    result = ingest_repository(tmp_path)

    audit_chunk = next(
        chunk
        for chunk in result.chunks
        if chunk.path == "app/audit.py"
        and chunk.symbol_name == "record_audit_event"
    )

    context = result.retrieval_context[audit_chunk.chunk_id]

    assert audit_chunk.content in audit_source
    assert "app/main.py:auth_callback" in context
    assert "Called by" in context
    assert audit_chunk.sha256
