import hashlib
from dataclasses import dataclass
from pathlib import Path

SUPPORTED_EXTENSIONS = {
    ".py", ".js", ".jsx", ".ts", ".tsx", ".java", ".go", ".rs",
    ".c", ".cpp", ".h", ".hpp", ".cs", ".php", ".rb", ".swift",
    ".kt", ".sql", ".sh", ".bash", ".md", ".mdx", ".rst", ".txt",
    ".json", ".yaml", ".yml", ".toml", ".xml", ".html", ".css", ".scss",
}
SUPPORTED_SPECIAL_FILENAMES = {
    ".env.example", ".env.sample", ".env.template",
    ".env.production.example",
}
IGNORED_DIRECTORIES = {
    ".git", ".venv", "venv", "env", "ENV", "__pycache__",
    ".pytest_cache", ".mypy_cache", ".ruff_cache", "node_modules",
    "dist", "build", ".next", ".tox", ".idea", ".vscode",
}
MAX_FILE_SIZE_BYTES = 1_000_000


@dataclass(frozen=True)
class SourceFile:
    path: str
    extension: str
    size_bytes: int
    line_count: int
    sha256: str


def scan_repository(
    repository_path: str | Path,
    max_file_size_bytes: int = MAX_FILE_SIZE_BYTES,
) -> list[SourceFile]:
    """Discover supported source, documentation, and safe template files."""

    root = Path(repository_path).expanduser().resolve()

    if not root.exists():
        raise FileNotFoundError(f"Repository path does not exist: {root}")

    if not root.is_dir():
        raise NotADirectoryError(f"Repository path is not a directory: {root}")

    if max_file_size_bytes <= 0:
        raise ValueError("Maximum file size must be greater than zero.")

    discovered_files: list[SourceFile] = []

    for file_path in sorted(root.rglob("*")):
        if file_path.is_symlink() or not file_path.is_file():
            continue

        relative_path = file_path.relative_to(root)

        if any(part in IGNORED_DIRECTORIES for part in relative_path.parts):
            continue

        if (
            file_path.name.lower() not in SUPPORTED_SPECIAL_FILENAMES
            and file_path.suffix.lower() not in SUPPORTED_EXTENSIONS
        ):
            continue

        try:
            size_bytes = file_path.stat().st_size
            if size_bytes > max_file_size_bytes:
                continue

            content = file_path.read_bytes()
            text_content = content.decode("utf-8")
        except (OSError, UnicodeDecodeError):
            continue

        discovered_files.append(
            SourceFile(
                path=relative_path.as_posix(),
                extension=file_path.suffix.lower(),
                size_bytes=size_bytes,
                line_count=len(text_content.splitlines()),
                sha256=hashlib.sha256(content).hexdigest(),
            )
        )

    return discovered_files
