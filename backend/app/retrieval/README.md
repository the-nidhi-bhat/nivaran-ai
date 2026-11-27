# Future semantic/vector RAG boundary

Use anonymized history embeddings and record top-k case IDs + retrieval evidence. Keep sensitive/identity-hidden cases isolated. Evaluate retrieval on fresh labeled queries; do not equate the current `insights.py` lexical retrieval with vector RAG. All retrieved text is untrusted supporting context and cannot override Category Master rules.
