import pytest

from app.retrieval.keyword import build_keyword_query


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        (
            "How is OpenID Connect configured with Keycloak and PKCE?",
            '"openid connect" OR "keycloak" OR "pkce" OR "oidc" OR "client_id" OR "client_secret" OR "server_metadata_url"',
        ),
        (
            "Where are audit events filtered and paginated?",
            '"audit events" OR "filtered" OR "paginated"',
        ),
        (
            "How does JWT access token validation work?",
            '"access token" OR "jwt" OR "validation" OR "work"',
        ),
    ],
)
def test_build_keyword_query_preserves_technical_phrases(
    query,
    expected,
):
    assert build_keyword_query(query) == expected


@pytest.mark.parametrize(
    ("query", "expected_terms"),
    [
        (
            "Where are environment variables and OIDC settings defined?",
            (
                "KEYCLOAK_BASE_URL",
                "KEYCLOAK_INTERNAL_URL",
                "OIDC_CLIENT_ID",
            ),
        ),
        (
            "Where are authentication and authorization failures recorded?",
            (
                "authentication_required",
                "record_audit_event",
                "denied",
            ),
        ),
    ],
)
def test_build_keyword_query_expands_technical_identifiers(
    query,
    expected_terms,
):
    result = build_keyword_query(query)

    for term in expected_terms:
        assert f'"{term}"' in result


def test_build_keyword_query_removes_question_stopwords():
    result = build_keyword_query(
        "Where is the JWT validation implemented?"
    )

    assert "where" not in result
    assert "is" not in result
    assert "the" not in result
    assert '"jwt"' in result
    assert '"validation"' in result


def test_build_keyword_query_handles_identifier_underscores():
    assert build_keyword_query(
        "How is validate_jwt implemented?"
    ) == '"validate_jwt"'


def test_build_keyword_query_rejects_empty_input():
    with pytest.raises(ValueError, match="must not be empty"):
        build_keyword_query("   ")


def test_build_keyword_query_returns_empty_for_stopwords_only():
    assert build_keyword_query("where is the and how") == ""


def test_keyword_search_chunks_retrieves_technical_phrase(tmp_path):
    from app.ingestion.service import ingest_repository
    from app.storage.sqlite import store_repository_ingestion

    from app.retrieval.keyword import keyword_search_chunks

    repository = tmp_path / "keyword-project"
    repository.mkdir()
    (repository / "app.py").write_text(
        'def configure_identity():\n'
        '    """Configure OpenID Connect with Keycloak."""\n'
        '    return True\n',
        encoding="utf-8",
    )

    database = tmp_path / "intelligence.db"
    result = ingest_repository(repository)
    store_repository_ingestion(database, result)

    matches = keyword_search_chunks(
        database,
        "keyword-project",
        "How is OpenID Connect configured?",
    )

    assert matches
    assert any("OpenID Connect" in item["content"] for item in matches)


def test_keyword_search_chunks_returns_empty_for_stopwords(tmp_path):
    from app.retrieval.keyword import keyword_search_chunks

    matches = keyword_search_chunks(
        tmp_path / "missing.db",
        "missing-project",
        "where is the and how",
    )

    assert matches == []

@pytest.mark.parametrize(
    "query",
    [
        "Where is the OIDC authorization callback handled?",
        "Where is the authorization callback implemented?",
    ],
)
def test_build_keyword_query_expands_oidc_callback_identifiers(query):
    result = build_keyword_query(query)

    for term in (
        "auth_callback",
        "authorize_access_token",
        "authorize_redirect",
        "redirect_uri",
        "oauth.keycloak",
    ):
        assert f'"{term}"' in result
