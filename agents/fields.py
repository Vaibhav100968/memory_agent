"""The five technology decisions the team must keep consistent, and the words that identify each value."""
import re

FIELDS = {
    "database": ["postgres", "sqlite", "mongodb", "mysql"],
    "api_style": ["rest", "graphql", "grpc"],
    "auth": ["jwt", "session_cookies", "oauth", "api_key"],
    "web_framework": ["fastapi", "flask", "django"],
    "test_framework": ["pytest", "unittest", "behave"],
}

DISPLAY = {
    "postgres": "PostgreSQL", "sqlite": "SQLite", "mongodb": "MongoDB", "mysql": "MySQL",
    "rest": "REST", "graphql": "GraphQL", "grpc": "gRPC",
    "jwt": "JWT tokens", "session_cookies": "session cookies", "oauth": "OAuth 2.0", "api_key": "API keys",
    "fastapi": "FastAPI", "flask": "Flask", "django": "Django",
    "pytest": "pytest", "unittest": "unittest", "behave": "behave",
}

# regexes used ONLY by the scorer to label which technology a stored fact talks about
PATTERNS = {
    "postgres": r"postgres", "sqlite": r"sqlite", "mongodb": r"mongo", "mysql": r"mysql",
    "rest": r"\brest(ful)?\b", "graphql": r"graphql", "grpc": r"grpc",
    "jwt": r"\bjwt\b|json web token", "session_cookies": r"session[- ]?(based|cookie)|cookie[- ]based",
    "oauth": r"oauth", "api_key": r"api[- ]?key",
    "fastapi": r"fastapi", "flask": r"flask", "django": r"django",
    "pytest": r"pytest", "unittest": r"unittest", "behave": r"behave",
}


def mentioned_values(text: str) -> dict[str, set]:
    """{field: {values mentioned}} found in a piece of text."""
    out = {}
    t = text.lower()
    for field, values in FIELDS.items():
        hit = {v for v in values if re.search(PATTERNS[v], t)}
        if hit:
            out[field] = hit
    return out
