import hashlib

import pytest

from app.ingestion.repository import scan_repository


def test_scans_supported_files_and_extracts_metadata(tmp_path):
    source = tmp_path / "example.py"
    content = "def hello():\n    return 'world'\n"
    source.write_text(content, encoding="utf-8")

    files = scan_repository(tmp_path)

    assert len(files) == 1
    assert files[0].path == "example.py"
    assert files[0].extension == ".py"
    assert files[0].size_bytes == len(content.encode("utf-8"))
    assert files[0].line_count == 2
    assert files[0].sha256 == hashlib.sha256(
        content.encode("utf-8")
    ).hexdigest()


def test_scans_nested_directories(tmp_path):
    nested = tmp_path / "src" / "services"
    nested.mkdir(parents=True)
    (nested / "service.py").write_text(
        "class Service:\n    pass\n",
        encoding="utf-8",
    )

    files = scan_repository(tmp_path)

    assert len(files) == 1
    assert files[0].path == "src/services/service.py"


def test_ignores_excluded_directories(tmp_path):
    (tmp_path / ".git").mkdir()
    (tmp_path / ".git" / "config.py").write_text("secret = True")

    (tmp_path / "node_modules").mkdir()
    (tmp_path / "node_modules" / "package.py").write_text("ignored = True")

    (tmp_path / "app.py").write_text("active = True")

    files = scan_repository(tmp_path)

    assert [item.path for item in files] == ["app.py"]


def test_ignores_unsupported_and_oversized_files(tmp_path):
    (tmp_path / "image.png").write_bytes(b"image")
    (tmp_path / "large.py").write_text("x" * 100, encoding="utf-8")
    (tmp_path / "small.py").write_text("pass", encoding="utf-8")

    files = scan_repository(tmp_path, max_file_size_bytes=10)

    assert [item.path for item in files] == ["small.py"]


def test_skips_files_with_invalid_utf8(tmp_path):
    (tmp_path / "invalid.py").write_bytes(b"\xff\xfe")
    (tmp_path / "valid.py").write_text("pass", encoding="utf-8")

    files = scan_repository(tmp_path)

    assert [item.path for item in files] == ["valid.py"]


def test_rejects_invalid_repository_paths(tmp_path):
    missing = tmp_path / "missing"
    regular_file = tmp_path / "file.py"
    regular_file.write_text("pass", encoding="utf-8")

    with pytest.raises(FileNotFoundError):
        scan_repository(missing)

    with pytest.raises(NotADirectoryError):
        scan_repository(regular_file)


def test_rejects_non_positive_file_size_limit(tmp_path):
    with pytest.raises(ValueError):
        scan_repository(tmp_path, max_file_size_bytes=0)


def test_scans_environment_templates_but_not_real_env_files(tmp_path):
    (tmp_path / ".env.example").write_text(
        "KEYCLOAK_URL=http://localhost:8080\n",
        encoding="utf-8",
    )
    (tmp_path / ".env.production.example").write_text(
        "APP_ENV=production\n",
        encoding="utf-8",
    )
    (tmp_path / ".env").write_text(
        "SECRET_KEY=actual-secret\n",
        encoding="utf-8",
    )

    files = scan_repository(tmp_path)

    assert [item.path for item in files] == [
        ".env.example",
        ".env.production.example",
    ]
    assert all(item.extension == ".example" for item in files)
