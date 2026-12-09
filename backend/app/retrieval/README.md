# Case Memory retrieval

Case Memory is integrated into the FastAPI route
`GET /api/officer/case-memory/{gid}`. The route requires case access, rejects
protected cases from general retrieval, excludes sensitive or identity-hiding
historical records, and returns supporting metadata without raw complaint
text.

## Retrieval modes

- **BM25:** deterministic lexical baseline and safe fallback.
- **Multilingual E5:** optional local embedding retrieval when the model is
  available and enabled.
- **Hybrid:** combines the available ranking paths. The response exposes the
  retrieval mode and whether semantic RAG actually ran.

Retrieved cases are evidence for an authorized human, not policy or routing
decisions. They cannot change Category Master flags, merge grievance
identities, or mutate workflow state. The API has defensive filtering in
addition to the retrieval index's Category-Master-driven protected-record
exclusion.

## Measured controls and limits

The public synthetic controls reported BM25 Recall@1 0.917, Recall@3/5 1.000,
MRR@5 1.000; dense E5 Recall@1/3/5 0.833 and MRR@5 0.833; hybrid Recall@1
0.917, Recall@3/5 1.000, MRR@5 1.000. These results are small public controls,
not independent incident-similarity evaluation or real-world performance.

See the archived [gate verification report](../../../reports/gate_verification_2026-12-08.json),
the [AI authority boundaries](../../../docs/AI_ARCHITECTURE.md), and the
retrieval route in [`backend/app/main.py`](../main.py).
