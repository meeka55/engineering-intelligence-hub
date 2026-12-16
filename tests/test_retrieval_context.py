from app.retrieval.context import (
    _module_context,
    build_chunk_context,
    build_repository_context,
)


def test_module_context_extracts_imports_and_function_callers():
    source = """
import json
from pathlib import Path

def persist_event():
    json.dumps({})

def record_event():
    persist_event()
"""

    context = _module_context(source)

    assert context["imports"] == ["json", "pathlib"]
    assert context["callers"]["persist_event"] == ["record_event"]
    assert "record_event" in context["definitions"]


def test_module_context_extracts_class_method_relationships():
    source = """
class AuditService:
    def record(self):
        self.persist()

    def persist(self):
        pass
"""

    context = _module_context(source)

    assert "AuditService" in context["definitions"]
    assert "record" in context["definitions"]
    assert context["callers"]["persist"] == ["record"]


def test_module_context_handles_invalid_python():
    context = _module_context("def broken(:\n    pass")

    assert context == {
        "imports": [],
        "callers": {},
        "definitions": [],
    }


def test_build_chunk_context_includes_file_and_symbol_metadata():
    chunk = {
        "path": "app/audit.py",
        "language": "python",
        "symbol_name": "record_audit_event",
        "symbol_type": "function",
    }

    context = build_chunk_context(chunk)

    assert "app/audit.py" in context
    assert "python" in context
    assert "function record_audit_event" in context
    assert "app" in context


def test_build_chunk_context_includes_module_relationships():
    chunk = {
        "path": "app/audit.py",
        "language": "python",
        "symbol_name": "record_audit_event",
        "symbol_type": "function",
    }
    source_context = {
        "imports": ["json", "logging"],
        "callers": {
            "record_audit_event": ["auth_callback", "current_user"]
        },
        "definitions": ["record_audit_event"],
    }

    context = build_chunk_context(chunk, source_context)

    assert "json, logging" in context
    assert "auth_callback, current_user" in context
    assert "Defined in source module" in context


def test_build_chunk_context_is_deterministic():
    chunk = {
        "path": "app/security.py",
        "language": "python",
        "symbol_name": "validate_token",
        "symbol_type": "function",
    }

    assert build_chunk_context(chunk) == build_chunk_context(chunk)


def test_repository_context_resolves_imported_function_callers():
    source_files = {
        "app/audit.py": """
def record_audit_event(event, outcome):
    persist(event, outcome)

def persist(event, outcome):
    pass
""",
        "app/main.py": """
from app.audit import record_audit_event

def auth_callback():
    record_audit_event("authentication", "success")
""",
    }

    context = build_repository_context(source_files)

    assert context["app/audit.py"]["callers"]["record_audit_event"] == [
        "app/main.py:auth_callback"
    ]


def test_repository_context_resolves_aliased_imports():
    source_files = {
        "app/audit.py": """
def record_audit_event():
    pass
""",
        "app/main.py": """
from app.audit import record_audit_event as audit

def current_user():
    audit()
""",
    }

    context = build_repository_context(source_files)

    assert context["app/audit.py"]["callers"]["record_audit_event"] == [
        "app/main.py:current_user"
    ]


def test_repository_context_resolves_module_attribute_calls():
    source_files = {
        "app/audit.py": """
def record_audit_event():
    pass
""",
        "app/main.py": """
import app.audit

def logout():
    app.audit.record_audit_event()
""",
    }

    context = build_repository_context(source_files)

    assert context["app/audit.py"]["callers"]["record_audit_event"] == [
        "app/main.py:logout"
    ]


def test_repository_context_ignores_invalid_python():
    source_files = {
        "app/audit.py": "def broken(:\n    pass",
    }

    assert build_repository_context(source_files) == {}


def test_repository_context_is_deterministic():
    source_files = {
        "app/audit.py": "def record():\n    pass\n",
        "app/main.py": (
            "from app.audit import record\n"
            "def callback():\n"
            "    record()\n"
        ),
    }

    assert build_repository_context(source_files) == build_repository_context(
        source_files
    )
