"""Semantic retrieval boundary — implemented in milestone M1 (standalone, not wired to routes).

Public surface:
    from app.retrieval import search, available, normalize_text, MODEL_NAME

Importing this package never loads a model, opens a socket or touches the database; those
happen lazily inside `search()` / `load_or_build()`. When the embedding stack is missing the
callers get labelled lexical fallback output, never a "semantic" claim.

Integration into `/api/officer/case-memory/{id}` is intentionally NOT done here — it lands in
a coordinated PR with Samruddhi (owner of backend/app/main.py).
"""
from app.retrieval.embed import MODEL_NAME, available, normalize_text
from app.retrieval.query import DEFAULT_MIN_COSINE, search

__all__ = [
    "MODEL_NAME",
    "DEFAULT_MIN_COSINE",
    "available",
    "normalize_text",
    "search",
]
