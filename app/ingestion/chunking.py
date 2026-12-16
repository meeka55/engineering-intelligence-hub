import ast
import hashlib
from dataclasses import dataclass
from pathlib import Path, PurePosixPath


LANGUAGE_BY_EXTENSION = {
    ".py": "python",
    ".js": "javascript",
    ".jsx": "javascript",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".java": "java",
    ".go": "go",
    ".rs": "rust",
    ".c": "c",
    ".cpp": "cpp",
    ".h": "c",
    ".hpp": "cpp",
    ".cs": "csharp",
    ".php": "php",
    ".rb": "ruby",
    ".swift": "swift",
    ".kt": "kotlin",
    ".sql": "sql",
    ".sh": "shell",
    ".bash": "shell",
    ".md": "markdown",
    ".mdx": "markdown",
    ".rst": "restructuredtext",
    ".txt": "text",
    ".example": "text",
    ".json": "json",
    ".yaml": "yaml",
    ".yml": "yaml",
    ".toml": "toml",
    ".xml": "xml",
    ".html": "html",
    ".css": "css",
    ".scss": "css",
}


@dataclass(frozen=True)
class SourceChunk:
    chunk_id: str
    path: str
    language: str
    start_line: int
    end_line: int
    content: str
    sha256: str
    symbol_name: str | None = None
    symbol_type: str | None = None


def _build_chunk(
    path: str,
    language: str,
    start_line: int,
    end_line: int,
    content: str,
    symbol_name: str | None = None,
    symbol_type: str | None = None,
) -> SourceChunk:
    content_hash = hashlib.sha256(content.encode("utf-8")).hexdigest()

    identity = (
        f"{path}:{start_line}:{end_line}:{content_hash}:"
        f"{symbol_type}:{symbol_name}"
    )

    chunk_id = hashlib.sha256(identity.encode("utf-8")).hexdigest()

    return SourceChunk(
        chunk_id=chunk_id,
        path=path,
        language=language,
        start_line=start_line,
        end_line=end_line,
        content=content,
        sha256=content_hash,
        symbol_name=symbol_name,
        symbol_type=symbol_type,
    )


def _line_chunks(
    lines: list[str],
    path: str,
    language: str,
    chunk_size_lines: int,
    overlap_lines: int,
    start_line: int = 1,
) -> list[SourceChunk]:
    chunks = []
    step = chunk_size_lines - overlap_lines

    for offset in range(0, len(lines), step):
        end_offset = min(offset + chunk_size_lines, len(lines))
        content = "\n".join(lines[offset:end_offset])

        if content.strip():
            chunks.append(
                _build_chunk(
                    path=path,
                    language=language,
                    start_line=start_line + offset,
                    end_line=start_line + end_offset - 1,
                    content=content,
                )
            )

        if end_offset == len(lines):
            break

    return chunks


def _ast_chunks(
    source: str,
    lines: list[str],
    path: str,
    chunk_size_lines: int,
    overlap_lines: int,
) -> list[SourceChunk]:
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return _line_chunks(
            lines,
            path,
            "python",
            chunk_size_lines,
            overlap_lines,
        )

    symbols = []

    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            symbol_type = "function"
        elif isinstance(node, ast.ClassDef):
            symbol_type = "class"
        else:
            continue

        start = min(
            [node.lineno]
            + [decorator.lineno for decorator in node.decorator_list]
        )

        symbols.append((start, node.end_lineno, node.name, symbol_type))

    symbols.sort(key=lambda item: item[0])

    chunks = []
    cursor = 1

    for start, end, name, symbol_type in symbols:
        if cursor < start:
            module_lines = lines[cursor - 1:start - 1]

            chunks.extend(
                _line_chunks(
                    module_lines,
                    path,
                    "python",
                    chunk_size_lines,
                    overlap_lines,
                    start_line=cursor,
                )
            )

        symbol_content = "\n".join(lines[start - 1:end])

        if symbol_content.strip():
            chunks.append(
                _build_chunk(
                    path=path,
                    language="python",
                    start_line=start,
                    end_line=end,
                    content=symbol_content,
                    symbol_name=name,
                    symbol_type=symbol_type,
                )
            )

        cursor = end + 1

    if cursor <= len(lines):
        chunks.extend(
            _line_chunks(
                lines[cursor - 1:],
                path,
                "python",
                chunk_size_lines,
                overlap_lines,
                start_line=cursor,
            )
        )

    if not chunks and lines:
        chunks.extend(
            _line_chunks(
                lines,
                path,
                "python",
                chunk_size_lines,
                overlap_lines,
            )
        )

    return chunks


def chunk_source_file(
    repository_path: str | Path,
    relative_path: str,
    chunk_size_lines: int = 80,
    overlap_lines: int = 10,
    strategy: str = "line",
) -> list[SourceChunk]:
    """Split a supported repository file into traceable source chunks."""

    if chunk_size_lines <= 0:
        raise ValueError("Chunk size must be greater than zero.")

    if overlap_lines < 0 or overlap_lines >= chunk_size_lines:
        raise ValueError(
            "Overlap must be non-negative and smaller than chunk size."
        )

    if strategy not in {"line", "ast"}:
        raise ValueError("Strategy must be 'line' or 'ast'.")

    root = Path(repository_path).expanduser().resolve()

    if not root.is_dir():
        raise NotADirectoryError(
            f"Repository path is not a directory: {root}"
        )

    relative = PurePosixPath(relative_path)

    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError("File path must remain inside the repository.")

    if not relative.parts:
        raise ValueError("A repository-relative file path is required.")

    file_path = root.joinpath(*relative.parts)

    if file_path.is_symlink():
        raise ValueError("Symbolic links are not supported.")

    resolved_path = file_path.resolve()

    if not resolved_path.is_relative_to(root):
        raise ValueError("File path must remain inside the repository.")

    if not resolved_path.is_file():
        raise FileNotFoundError(
            f"Source file does not exist: {relative_path}"
        )

    language = LANGUAGE_BY_EXTENSION.get(resolved_path.suffix.lower())

    if language is None:
        raise ValueError("Unsupported source file extension.")

    if resolved_path.stat().st_size > 1_000_000:
        raise ValueError("Source file exceeds the maximum supported size.")

    try:
        source = resolved_path.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        raise ValueError(
            "Source file must contain valid UTF-8 text."
        ) from exc

    lines = source.splitlines()

    if not lines:
        return []

    if strategy == "ast" and language == "python":
        return _ast_chunks(
            source,
            lines,
            relative.as_posix(),
            chunk_size_lines,
            overlap_lines,
        )

    return _line_chunks(
        lines,
        relative.as_posix(),
        language,
        chunk_size_lines,
        overlap_lines,
    )
