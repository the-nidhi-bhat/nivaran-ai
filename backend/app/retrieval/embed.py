"""Optional multilingual embedding backend (E5 query/passage conventions).

Design rules for this module:
- Lazy imports: `import app.retrieval` must work in CI where torch/sentence-transformers is absent.
- No network calls happen at import time. The model weights are fetched once by the
  embedding library's own cache on first successful load, and can be pre-seeded offline.
- Text normalization is Unicode NFC and must NOT destroy Devanagari (Marathi/Hindi) text:
  only Cc (control) and Cs (surrogate) characters are replaced; format characters such as
  ZWJ/ZWNJ and all combining marks are preserved.
"""
from __future__ import annotations

import hashlib
import importlib.util
import os
import re
import unicodedata
from functools import lru_cache
from pathlib import Path
from typing import Any

# E5 requires explicit prefixes; sentence-transformers does not add them for us.
MODEL_NAME = os.environ.get("NIVARAN_EMBED_MODEL", "intfloat/multilingual-e5-small")
QUERY_PREFIX = "query: "
PASSAGE_PREFIX = "passage: "

_encoder = None


class ModelUnavailable(RuntimeError):
    """Raised when the embedding model cannot be used; callers fall back to lexical retrieval."""


def enabled() -> bool:
    return os.environ.get("NIVARAN_USE_E5", "1").lower() not in {"0", "false", ""}


def available() -> bool:
    """True when the embedding runtime is installed (does NOT load or download the model)."""
    return importlib.util.find_spec("sentence_transformers") is not None


def normalize_text(text: str) -> str:
    """NFC-normalize, strip control noise, collapse whitespace. Devanagari-safe."""
    if text is None:
        return ""
    text = unicodedata.normalize("NFC", str(text))
    cleaned = []
    for ch in text:
        cat = unicodedata.category(ch)
        if cat == "Cc" and ch not in "\t\n":
            cleaned.append(" ")  # C0 controls -> space, never drop neighbouring marks
        elif cat == "Cs":
            cleaned.append(" ")
        else:
            cleaned.append(ch)  # keeps Mn/Mc combining marks and ZWJ/ZWNJ (Cf)
    text = "".join(cleaned)
    text = re.sub(r"[^\S\n]+", " ", text)  # collapse horizontal whitespace only
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def get_encoder(*, grouping=False):
    """Load (once) and return the sentence-transformers model, or raise ModelUnavailable."""
    global _encoder
    if not enabled() and not (grouping and os.getenv("NIVARAN_GROUPING_E5") == "1"):
        raise ModelUnavailable("E5 disabled by local configuration")
    if _encoder is not None:
        return _encoder
    if not available():
        raise ModelUnavailable("sentence-transformers is not installed")
    try:
        from sentence_transformers import SentenceTransformer

        _encoder = SentenceTransformer(
            MODEL_NAME,
            revision=os.environ.get("NIVARAN_EMBED_MODEL_REVISION", "main"),
            local_files_only=True,
            trust_remote_code=False,
        )
    except Exception as exc:  # offline, corrupt cache, disk error -> honest fallback
        raise ModelUnavailable(f"could not load embedding model {MODEL_NAME!r}: {exc}") from exc
    return _encoder


@lru_cache(maxsize=4)
def _model_cache_fingerprint(model_name: str, revision: str) -> str:
    model_path = Path(model_name)
    if model_path.is_dir():
        snapshot = model_path
        resolved_revision = str(model_path.resolve())
    else:
        try:
            from huggingface_hub import constants

            repository = Path(constants.HF_HUB_CACHE) / f"models--{model_name.replace('/', '--')}"
            reference = repository / "refs" / revision
            resolved_revision = reference.read_text(encoding="utf-8").strip() if reference.is_file() else revision
            snapshot = repository / "snapshots" / resolved_revision
        except Exception:
            return f"{model_name}@{revision}:unresolved"
    if not snapshot.is_dir():
        return f"{model_name}@{revision}:missing"

    digest = hashlib.sha256()
    digest.update(f"{model_name}@{revision}:{resolved_revision}".encode("utf-8"))
    for path in sorted(snapshot.rglob("*")):
        if path.is_file():
            stat = path.stat()
            digest.update(
                f"{path.relative_to(snapshot)}:{stat.st_size}:{stat.st_mtime_ns}".encode("utf-8")
            )
    return digest.hexdigest()


def model_cache_fingerprint() -> str:
    """Fingerprint the selected cached model snapshot without network access."""
    revision = os.environ.get("NIVARAN_EMBED_MODEL_REVISION", "main")
    return _model_cache_fingerprint(MODEL_NAME, revision)


def encode(texts: list[str], kind: str, *, grouping=False) -> Any:
    """Encode texts as normalized float32 vectors. kind is 'query' or 'passage'."""
    if kind not in ("query", "passage"):
        raise ValueError(f"unknown encode kind: {kind!r}")
    if not texts:
        import numpy as np

        return np.zeros((0, 0), dtype="float32")
    prefix = QUERY_PREFIX if kind == "query" else PASSAGE_PREFIX
    prepared = [prefix + normalize_text(t) for t in texts]
    encoder = get_encoder(grouping=True) if grouping else get_encoder()
    try:
        vectors = encoder.encode(
            prepared, normalize_embeddings=True, batch_size=min(64, max(1, int(os.getenv("NIVARAN_E5_BATCH_SIZE", "8")))), show_progress_bar=False
        )
    except Exception as exc:
        raise ModelUnavailable(f"embedding failed: {exc}") from exc
    import numpy as np

    matrix = np.asarray(vectors, dtype="float32")
    # Re-normalize defensively so cosine == dot product for every row.
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    return matrix / np.maximum(norms, 1e-12)


def reset() -> None:
    """Drop the cached model (test support only)."""
    global _encoder
    _encoder = None
