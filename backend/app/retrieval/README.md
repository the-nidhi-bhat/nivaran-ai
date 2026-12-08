# NIVARAN semantic retrieval (M1) — implemented, standalone

Real multilingual semantic search over the 800 **synthetic** Nanded historical complaints.
This package does **not** touch routes, database writes or `app.policy` — integration into
`/api/officer/case-memory/{id}` happens in a coordinated PR with Samruddhi.

## Modules

| File | Responsibility |
|---|---|
| `embed.py` | Optional embedding backend: `intfloat/multilingual-e5-small`, E5 `query:`/`passage:` prefixes, Devanagari-safe NFC normalization, lazy imports (works where the ML stack is absent) |
| `index.py` | Corpus build from `data/*.csv` via `app.db.read_csv`, Category-Master-driven protection filter, phone/email redaction, exact normalized float32 vectors, on-disk cache **outside the repository** |
| `query.py` | `search()` with honest labelling: `semantic` / `lexical_fallback`, statuses `OK`, `NO_RELEVANT_RESULTS`, `EMPTY_QUERY`, `FALLBACK_LEXICAL` |
| `evaluate.py` | Holdout evaluation: category-hit@5 and MRR vs the lexical baseline, threshold calibration distributions, timings, RSS |

## Safety invariants (tested)

- 127 protected records (sensitive OR identity-hiding per **Category Master**) are excluded from the general index; IDs are never merged or renamed.
- Results expose only `historical_grievance_id`, `category_id`, `broad_location_taluka`, `past_status`, `score`, `basis` — no complaint or resolution text.
- Retrieved history is untrusted evidence: nothing in this package can read or write grievance state or alter `app.policy`.
- Lexical fallback output is always labelled `LEXICAL FALLBACK, NOT semantic RAG`.
- No network/LLM imports beyond the model library itself (AST-tested); no API-route changes.

## Install (optional, reproducible)

```powershell
# CPU-only torch first (avoids multi-GB CUDA wheels)
python -m pip install torch --index-url https://download.pytorch.org/whl/cpu
python -m pip install -r backend/requirements-retrieval.txt
# Model weights (~470 MB) download once from Hugging Face into %USERPROFILE%\.cache\huggingface
```

Without this stack everything still works: `search()` returns labelled lexical fallback.

## Usage

```python
from app.retrieval import search
result = search("The water supply pipe has been leaking for several days", k=5)
# {'mode': 'semantic', 'is_semantic_rag': True, 'retrieval_status': 'OK', 'results': [...]}
```

Cache location: `%TEMP%\nivaran-retrieval-cache` (override with `NIVARAN_RETRIEVAL_CACHE_DIR`).
Vectors are never committed and never published.

## Evaluation (measured, not claimed)

`PYTHONPATH=backend python -m app.retrieval.evaluate --sample 120`

- Corpus 673 eligible / 127 protected excluded; index 384-dim, ~1 MB matrix.
- `DEFAULT_MIN_COSINE = 0.80` derived from measured distributions (unrelated query top-1
  0.773 vs real-query top-1 p05 0.8258 / p50 0.8915, related-best p05 0.8559).
- **Limitations:** `evals/duplicate_gold_template.csv` has 0 labeled pairs, so duplicate
  precision/recall cannot be measured; category agreement is only a weak proxy (semantic and
  lexical scored identically on it). Synthetic data: no real-world performance claims.

## Integration requirements (Samruddhi)

1. Keep `/api/officer/case-memory/{id}` as the public surface; swap its internals to
   `app.retrieval.search()` behind a flag with `mode`/`is_semantic_rag` echoed in the response.
2. `/health` should gain `retrieval_mode: "lexical" | "semantic"` honesty flag.
3. Decision remains server-side: if `mode == 'lexical_fallback'`, the response must say so.
4. No schema change required; no second write path exists in this package.
