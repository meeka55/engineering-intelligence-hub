BENCHMARK_REPOSITORY = "enterprise-sso-iam-lab"

BENCHMARK_QUERIES = [
    {
        "query": "Where is JWT access token signature and claims validation implemented?",
        "relevant_files": [
            "app/security.py",
            "tests/test_security.py",
        ],
    },
    {
        "query": "How is OpenID Connect configured with Keycloak and PKCE?",
        "relevant_files": [
            "app/oidc.py",
            "app/config.py",
            "app/main.py",
        ],
    },
    {
        "query": "Where is the OIDC authorization callback handled?",
        "relevant_files": [
            "app/main.py",
            "app/oidc.py",
        ],
    },
    {
        "query": "How are user roles enforced on protected endpoints?",
        "relevant_files": [
            "app/main.py",
            "tests/test_app.py",
        ],
    },
    {
        "query": "How are audit events logged and persisted to the database?",
        "relevant_files": [
            "app/audit.py",
            "app/database.py",
            "tests/test_audit.py",
        ],
    },
    {
        "query": "How are audit events filtered, summarized and paginated?",
        "relevant_files": [
            "app/audit_reader.py",
            "app/main.py",
            "tests/test_audit_reader.py",
        ],
    },
    {
        "query": "How does the application validate JWT audience and authorized party claims?",
        "relevant_files": [
            "app/security.py",
            "tests/test_security.py",
        ],
    },
    {
        "query": "Where are authentication and authorization failures recorded?",
        "relevant_files": [
            "app/audit.py",
            "app/main.py",
            "tests/test_audit.py",
        ],
    },
    {
        "query": "Where are environment variables and OIDC settings defined?",
        "relevant_files": [
            "app/config.py",
            ".env.example",
        ],
    },
    {
        "query": "How does the application handle login and logout sessions?",
        "relevant_files": [
            "app/main.py",
            "app/oidc.py",
            "tests/test_app.py",
        ],
    },
]
