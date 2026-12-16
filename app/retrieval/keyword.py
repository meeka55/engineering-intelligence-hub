import re
from pathlib import Path

from app.storage.sqlite import search_chunks_by_match_query


STOPWORDS = {
    "where", "is", "are", "the", "a", "an", "and", "or",
    "how", "does", "do", "to", "of", "in", "on", "with",
    "for", "this", "that", "implemented", "defined", "configured",
}

TECHNICAL_PHRASES = (
    "openid connect",
    "access token",
    "authorized party",
    "audit events",
)

QUERY_EXPANSIONS = {
    "openid connect": (
        "oidc",
        "client_id",
        "client_secret",
        "server_metadata_url",
    ),
    "environment variables": (
        "KEYCLOAK_BASE_URL",
        "KEYCLOAK_INTERNAL_URL",
        "OIDC_CLIENT_ID",
    ),
    "environment settings": (
        "KEYCLOAK_BASE_URL",
        "KEYCLOAK_INTERNAL_URL",
        "OIDC_CLIENT_ID",
    ),
    "authentication failures": (
        "authentication_required",
        "record_audit_event",
        "denied",
    ),
    "authorization failures": (
        "authentication_required",
        "record_audit_event",
        "denied",
    ),
    "failures recorded": (
        "record_audit_event",
        "denied",
    ),
    "authorization callback": (
        "auth_callback",
        "authorize_access_token",
        "authorize_redirect",
        "redirect_uri",
        "oauth.keycloak",
    ),
    "oidc callback": (
        "auth_callback",
        "authorize_access_token",
        "authorize_redirect",
        "redirect_uri",
        "oauth.keycloak",
    ),
}


def build_keyword_query(query: str) -> str:
    """Build a phrase-aware FTS5 query with technical term expansion."""

    if not query or not query.strip():
        raise ValueError("Search query must not be empty.")

    normalized = query.lower()
    terms = re.findall(r"[a-zA-Z0-9_]+", normalized)

    phrases = [
        phrase
        for phrase in TECHNICAL_PHRASES
        if phrase in normalized
    ]

    phrase_terms = {
        term
        for phrase in phrases
        for term in phrase.split()
    }

    remaining_terms = [
        term
        for term in terms
        if term not in STOPWORDS and term not in phrase_terms
    ]

    expanded_terms = [
        term
        for trigger, expansions in QUERY_EXPANSIONS.items()
        if trigger in normalized
        for term in expansions
    ]

    expressions = [
        f'"{phrase}"'
        for phrase in phrases
    ]

    expressions.extend(
        f'"{term}"'
        for term in dict.fromkeys(remaining_terms + expanded_terms)
    )

    return " OR ".join(expressions)


def keyword_search_chunks(
    database_path: str | Path,
    repository_name: str,
    query: str,
    limit: int = 10,
) -> list[dict]:
    """Search repository chunks using expanded phrase-aware BM25 retrieval."""

    match_query = build_keyword_query(query)

    if not match_query:
        return []

    return search_chunks_by_match_query(
        database_path=database_path,
        repository_name=repository_name,
        match_query=match_query,
        limit=limit,
    )
