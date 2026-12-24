# Known limitations to preserve trust

[Candidate limitations and demonstration boundaries](INTEGRATION_CANDIDATE.md) include the Hindi and Marathi speech errors. Always compare the edited description with the recording before filing.

The Windows review uses an opt-in local demo bridge. The national reference snapshot supports selection only. Staff remain scoped to synthetic records. Speech recognition requires the optional faster-whisper dependency and cached model. The spoken-language selector is independent of the interface language. The [synthetic speech review](../reports/product-completion/closure/speech.md) records a verbatim English result for one sample. Generated Hindi and Marathi samples had substantial word errors. Verify every transcript before proceeding. Physical capture and accuracy with real speakers remain unverified.

- The supplied 30/800/20 records are synthetic, not India-wide or official grievances.
- No real government department integration or contact is performed.
- Demo officer key is NOT production authentication, RBAC, or secure staff identity.
- Raw descriptions in SQLite are not encrypted; only synthetic text is allowed.
- Offline IndexedDB text drafts are not encrypted. Protected cases are disabled for local save in the UI. Audio preview is temporary. Transcription requires consent and an available transcription service. Typing remains available. Setu requires manual synchronization and explicit confirmation. Offline audio persistence and automatic background sync are unsupported.
- One can record a completion assertion, but that cannot independently prove physical repair.
- Case Memory supports BM25, with optional cached multilingual E5 and hybrid
  retrieval paths. Public synthetic controls exist, but relevance is not
  independently validated; retrieval remains advisory and protected records
  are filtered.
- Incident suggestions use deterministic category/locality signals with
  optional time/E5 evidence. Human authorization is required, individual
  grievance IDs remain distinct, and independent incident-similarity quality
  is unmeasured.
- Current SLA rescue uses due-date rules; no predictive ML metrics can be claimed.
- LangGraph workflows have implementation and regression evidence; a genuine
  public Langfuse trace is still unverified.
- English, Hindi, and Marathi UI strings exist and locale-key parity can be
  checked mechanically. Native-speaker completeness, meaning, and accessibility
  review remain pending.
- Human multilingual voice WER/CER, independent sealed model-quality scoring,
  and independent incident-similarity scoring remain pending.
- The Next.js UI requires frontend dependency installation; the isolated
  acceptance runner covers synthetic browser flows but is not a full
  accessibility or production acceptance audit. Consult `TEST_REPORT.md`.
- Existing in-repo legacy HTML fallback is a different, simpler UI on FastAPI `/` and should not be represented as Next.js.
