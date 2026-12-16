import ast
from pathlib import PurePosixPath


def _call_names(node: ast.AST) -> set[str]:
    """Extract direct function and method names called inside an AST node."""

    names = set()

    for child in ast.walk(node):
        if not isinstance(child, ast.Call):
            continue

        function = child.func

        if isinstance(function, ast.Name):
            names.add(function.id)
        elif isinstance(function, ast.Attribute):
            names.add(function.attr)

    return names


def _parse_module(source: str) -> ast.Module | None:
    try:
        return ast.parse(source)
    except SyntaxError:
        return None


def _module_context(source: str) -> dict:
    """Extract deterministic imports, definitions, and local callers."""

    tree = _parse_module(source)

    if tree is None:
        return {"imports": [], "callers": {}, "definitions": []}

    imports = set()
    callers = {}
    definitions = []

    for node in tree.body:
        if isinstance(node, ast.Import):
            imports.update(alias.name for alias in node.names)

        elif isinstance(node, ast.ImportFrom):
            if node.module:
                imports.add(node.module)

        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            definitions.append(node.name)

            for name in _call_names(node):
                callers.setdefault(name, set()).add(node.name)

        elif isinstance(node, ast.ClassDef):
            definitions.append(node.name)

            for child in node.body:
                if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    definitions.append(child.name)

                    for name in _call_names(child):
                        callers.setdefault(name, set()).add(child.name)

    return {
        "imports": sorted(imports),
        "callers": {
            name: sorted(values)
            for name, values in sorted(callers.items())
        },
        "definitions": sorted(set(definitions)),
    }


def _module_name(path: str) -> str:
    """Convert a Python repository path into an import-style module name."""

    parts = list(PurePosixPath(path).with_suffix("").parts)

    if parts and parts[-1] == "__init__":
        parts.pop()

    return ".".join(parts)


def build_repository_context(
    source_files: dict[str, str],
) -> dict[str, dict]:
    """Build best-effort static caller relationships across Python files."""

    modules = {}
    module_paths = {}

    for path, source in sorted(source_files.items()):
        if not path.endswith(".py"):
            continue

        tree = _parse_module(source)

        if tree is None:
            continue

        module = _module_name(path)

        modules[path] = {
            "tree": tree,
            "module": module,
            "imports": set(),
            "aliases": {},
            "definitions": set(),
            "callers": {},
        }
        module_paths[module] = path

    for path, info in modules.items():
        tree = info["tree"]

        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                info["definitions"].add(node.name)

            elif isinstance(node, ast.ClassDef):
                info["definitions"].add(node.name)
                info["definitions"].update(
                    child.name
                    for child in node.body
                    if isinstance(
                        child,
                        (ast.FunctionDef, ast.AsyncFunctionDef),
                    )
                )

    definitions = {}

    for path, info in modules.items():
        for name in info["definitions"]:
            definitions.setdefault(name, set()).add(path)

    for path, info in modules.items():
        for node in info["tree"].body:
            if isinstance(node, ast.Import):
                for alias in node.names:
                    local_name = alias.asname or alias.name.split(".")[0]
                    info["aliases"][local_name] = alias.name
                    info["imports"].add(alias.name)

            elif isinstance(node, ast.ImportFrom) and node.module:
                info["imports"].add(node.module)
                target_path = module_paths.get(node.module)

                for alias in node.names:
                    if alias.name == "*":
                        continue

                    local_name = alias.asname or alias.name

                    if target_path:
                        info["aliases"][local_name] = (
                            target_path,
                            alias.name,
                        )

    for path, info in modules.items():
        for node in info["tree"].body:
            if not isinstance(
                node,
                (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef),
            ):
                continue

            if isinstance(node, ast.ClassDef):
                functions = [
                    child
                    for child in node.body
                    if isinstance(
                        child,
                        (ast.FunctionDef, ast.AsyncFunctionDef),
                    )
                ]
            else:
                functions = [node]

            for function in functions:
                for child in ast.walk(function):
                    if not isinstance(child, ast.Call):
                        continue

                    call = child.func
                    target_name = None
                    target_path = None

                    if isinstance(call, ast.Name):
                        target_name = call.id
                        imported = info["aliases"].get(target_name)

                        if isinstance(imported, tuple):
                            target_path, target_name = imported

                        elif isinstance(imported, str):
                            target_path = module_paths.get(imported)

                        elif target_name in info["definitions"]:
                            target_path = path

                        else:
                            candidates = definitions.get(target_name, set())

                            if len(candidates) == 1:
                                target_path = next(iter(candidates))

                    elif isinstance(call, ast.Attribute):
                        target_name = call.attr
                        components = []
                        current = call.value

                        while isinstance(current, ast.Attribute):
                            components.append(current.attr)
                            current = current.value

                        if isinstance(current, ast.Name):
                            components.append(current.id)
                            components.reverse()
                            imported_name = info["aliases"].get(
                                components[0]
                            )

                            if isinstance(imported_name, str):
                                target_path = module_paths.get(imported_name)

                                if target_path is None:
                                    full_module = ".".join(
                                        [imported_name] + components[1:]
                                    )
                                    target_path = module_paths.get(full_module)

                    if target_path and target_name:
                        target_info = modules.get(target_path)

                        if (
                            target_info
                            and target_name in target_info["definitions"]
                        ):
                            target_info["callers"].setdefault(
                                target_name, set()
                            ).add(f"{path}:{function.name}")

    return {
        path: {
            "imports": sorted(info["imports"]),
            "callers": {
                name: sorted(values)
                for name, values in sorted(info["callers"].items())
            },
            "definitions": sorted(info["definitions"]),
        }
        for path, info in sorted(modules.items())
    }


def build_chunk_context(
    chunk: dict,
    source_context: dict | None = None,
) -> str:
    """Build deterministic retrieval context without changing source code."""

    path = PurePosixPath(chunk["path"])
    language = chunk.get("language", "unknown")
    symbol_name = chunk.get("symbol_name")
    symbol_type = chunk.get("symbol_type")

    parts = [
        f"Repository file: {path.as_posix()}",
        f"Programming language: {language}",
    ]

    if symbol_name:
        parts.append(
            f"Code symbol: {symbol_type or 'symbol'} {symbol_name}"
        )

    if path.parts[:-1]:
        parts.append("File location: " + " / ".join(path.parts[:-1]))

    if source_context:
        imports = source_context.get("imports", [])

        if imports:
            parts.append("Module dependencies: " + ", ".join(imports))

        callers = source_context.get("callers", {})

        if symbol_name and symbol_name in callers:
            parts.append("Called by: " + ", ".join(callers[symbol_name]))

        definitions = source_context.get("definitions", [])

        if symbol_name and symbol_name in definitions:
            parts.append(f"Defined in source module: {symbol_name}")

    return ". ".join(parts) + "."
