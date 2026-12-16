import pytest

from app.ingestion.chunking import chunk_source_file


def test_chunks_source_file_with_correct_metadata(tmp_path):
    source = tmp_path / "example.py"
    source.write_text(
        "def hello():\n    return 'world'\n",
        encoding="utf-8",
    )

    chunks = chunk_source_file(tmp_path, "example.py")

    assert len(chunks) == 1
    assert chunks[0].path == "example.py"
    assert chunks[0].language == "python"
    assert chunks[0].start_line == 1
    assert chunks[0].end_line == 2
    assert chunks[0].content == (
        "def hello():\n    return 'world'"
    )
    assert len(chunks[0].sha256) == 64
    assert len(chunks[0].chunk_id) == 64


def test_creates_overlapping_chunks(tmp_path):
    source = tmp_path / "large.py"
    source.write_text(
        "\n".join(f"line_{i}" for i in range(1, 11)),
        encoding="utf-8",
    )

    chunks = chunk_source_file(
        tmp_path,
        "large.py",
        chunk_size_lines=4,
        overlap_lines=2,
    )

    assert len(chunks) == 4
    assert chunks[0].start_line == 1
    assert chunks[0].end_line == 4
    assert chunks[1].start_line == 3
    assert chunks[1].end_line == 6
    assert chunks[2].start_line == 5
    assert chunks[2].end_line == 8
    assert chunks[3].start_line == 7
    assert chunks[3].end_line == 10


def test_chunk_ids_are_deterministic(tmp_path):
    (tmp_path / "example.py").write_text(
        "print('hello')",
        encoding="utf-8",
    )

    first = chunk_source_file(tmp_path, "example.py")
    second = chunk_source_file(tmp_path, "example.py")

    assert first[0].chunk_id == second[0].chunk_id


def test_empty_file_returns_no_chunks(tmp_path):
    (tmp_path / "empty.py").write_text("", encoding="utf-8")

    assert chunk_source_file(tmp_path, "empty.py") == []


def test_identifies_different_languages(tmp_path):
    (tmp_path / "app.ts").write_text(
        "const value = 10;",
        encoding="utf-8",
    )

    chunks = chunk_source_file(tmp_path, "app.ts")

    assert chunks[0].language == "typescript"


def test_rejects_invalid_chunk_configuration(tmp_path):
    (tmp_path / "app.py").write_text("pass", encoding="utf-8")

    with pytest.raises(ValueError):
        chunk_source_file(tmp_path, "app.py", chunk_size_lines=0)

    with pytest.raises(ValueError):
        chunk_source_file(
            tmp_path,
            "app.py",
            chunk_size_lines=10,
            overlap_lines=10,
        )


def test_rejects_path_traversal(tmp_path):
    with pytest.raises(ValueError):
        chunk_source_file(tmp_path, "../outside.py")


def test_rejects_unsupported_file_type(tmp_path):
    (tmp_path / "image.png").write_bytes(b"image")

    with pytest.raises(ValueError):
        chunk_source_file(tmp_path, "image.png")


def test_rejects_missing_file(tmp_path):
    with pytest.raises(FileNotFoundError):
        chunk_source_file(tmp_path, "missing.py")


def test_ast_strategy_creates_function_chunks_with_symbol_metadata(tmp_path):
    source = tmp_path / "functions.py"
    source.write_text(
        "import os\n\n"
        "def first():\n"
        "    return 1\n\n"
        "def second():\n"
        "    return 2\n",
        encoding="utf-8",
    )

    chunks = chunk_source_file(
        tmp_path,
        "functions.py",
        strategy="ast",
    )

    function_chunks = [
        chunk for chunk in chunks
        if chunk.symbol_type == "function"
    ]

    assert [chunk.symbol_name for chunk in function_chunks] == [
        "first",
        "second",
    ]
    assert function_chunks[0].start_line == 3
    assert function_chunks[0].end_line == 4
    assert "def first():" in function_chunks[0].content
    assert "def second():" in function_chunks[1].content


def test_ast_strategy_keeps_class_methods_inside_class_chunk(tmp_path):
    source = tmp_path / "models.py"
    source.write_text(
        "class User:\n"
        "    def __init__(self, name):\n"
        "        self.name = name\n\n"
        "    def greet(self):\n"
        "        return self.name\n",
        encoding="utf-8",
    )

    chunks = chunk_source_file(
        tmp_path,
        "models.py",
        strategy="ast",
    )

    assert len(chunks) == 1
    assert chunks[0].symbol_name == "User"
    assert chunks[0].symbol_type == "class"
    assert "def __init__" in chunks[0].content
    assert "def greet" in chunks[0].content


def test_ast_strategy_preserves_decorator_line_numbers(tmp_path):
    source = tmp_path / "decorated.py"
    source.write_text(
        "def decorator(function):\n"
        "    return function\n\n"
        "@decorator\n"
        "def protected():\n"
        "    return True\n",
        encoding="utf-8",
    )

    chunks = chunk_source_file(
        tmp_path,
        "decorated.py",
        strategy="ast",
    )

    protected = next(
        chunk for chunk in chunks
        if chunk.symbol_name == "protected"
    )

    assert protected.start_line == 4
    assert protected.end_line == 6
    assert "@decorator" in protected.content


def test_ast_strategy_preserves_module_level_source_locations(tmp_path):
    source = tmp_path / "module.py"
    source.write_text(
        "import os\n"
        "\n"
        "VALUE = 3\n"
        "\n"
        "def first():\n"
        "    return VALUE\n"
        "\n"
        "ANSWER = 42\n"
        "\n"
        "def second():\n"
        "    return ANSWER\n",
        encoding="utf-8",
    )

    chunks = chunk_source_file(
        tmp_path,
        "module.py",
        chunk_size_lines=3,
        overlap_lines=0,
        strategy="ast",
    )

    module_chunks = [
        chunk for chunk in chunks
        if chunk.symbol_name is None
    ]

    assert any(
        chunk.start_line == 1 and "import os" in chunk.content
        for chunk in module_chunks
    )
    assert any(
        chunk.start_line == 7 and "ANSWER = 42" in chunk.content
        for chunk in module_chunks
    )

    for chunk in chunks:
        assert chunk.start_line >= 1
        assert chunk.end_line >= chunk.start_line


def test_ast_strategy_falls_back_for_invalid_python(tmp_path):
    source = tmp_path / "invalid.py"
    source.write_text(
        "def broken(\n"
        "    return True\n"
        "print('fallback')\n",
        encoding="utf-8",
    )

    chunks = chunk_source_file(
        tmp_path,
        "invalid.py",
        chunk_size_lines=2,
        overlap_lines=0,
        strategy="ast",
    )

    assert chunks
    assert all(chunk.symbol_name is None for chunk in chunks)
    assert all(chunk.symbol_type is None for chunk in chunks)
    assert "print('fallback')" in "\n".join(
        chunk.content for chunk in chunks
    )


def test_ast_strategy_supports_async_functions(tmp_path):
    source = tmp_path / "async_app.py"
    source.write_text(
        "async def fetch_data():\n"
        "    return {'status': 'ok'}\n",
        encoding="utf-8",
    )

    chunks = chunk_source_file(
        tmp_path,
        "async_app.py",
        strategy="ast",
    )

    assert len(chunks) == 1
    assert chunks[0].symbol_name == "fetch_data"
    assert chunks[0].symbol_type == "function"


def test_chunking_rejects_unknown_strategy(tmp_path):
    source = tmp_path / "example.py"
    source.write_text("pass\n", encoding="utf-8")

    with pytest.raises(ValueError):
        chunk_source_file(
            tmp_path,
            "example.py",
            strategy="unknown",
        )


def test_ast_strategy_skips_whitespace_only_chunks(tmp_path):
    source = tmp_path / "whitespace.py"
    source.write_text(
        "def first():\n"
        "    return 1\n"
        "\n"
        "\n"
        "\n"
        "def second():\n"
        "    return 2\n",
        encoding="utf-8",
    )

    chunks = chunk_source_file(
        tmp_path,
        "whitespace.py",
        strategy="ast",
    )

    assert chunks
    assert all(chunk.content.strip() for chunk in chunks)
    assert [chunk.symbol_name for chunk in chunks] == [
        "first",
        "second",
    ]


def test_line_strategy_skips_whitespace_only_chunks(tmp_path):
    source = tmp_path / "whitespace.py"
    source.write_text("   \n\n\t\n", encoding="utf-8")

    chunks = chunk_source_file(tmp_path, "whitespace.py")

    assert chunks == []
