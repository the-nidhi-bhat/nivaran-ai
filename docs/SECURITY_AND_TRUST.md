# Trust, policy and security boundaries

## Non-negotiable rules from organizer brief

1. Determine `sensitive`, `identity_hiding`, `auto_resolution_allowed`, department and SLA from the supplied **Category Master**; avoid hardcoded protected-category decisions.
2. **Never auto-close sensitive grievances** or identity-protected ones. Low-confidence or unclear cases go to protected human review.
3. Never let an AI summary or retrieved historical case override category policy.
4. Never silently merge two citizen grievances or remove their individual reference numbers, statuses or consent rights.
5. Never auto-reject complaints or determine legal liability.
6. Never present probability, synthetic observations, image similarity or officer assertions as independently proven outcomes.
7. No precise complainant addresses or personal identifiers in public dashboards, demo videos, tracing, analytics or sample prompts.
8. Any model/agent call must have a structured audit: actor, action, time, policy reason, tool outcome and IDs; **not private chain-of-thought**.

## Local-demo security decisions

- SQLite local persistence + randomly generated citizen secret token, stored as SHA-256 hash; do not save the raw token in public code or traces.
- The backend uses bearer sessions and server-enforced role/resource checks; the current frontend login and staff provisioning flow is not yet integrated. This local synthetic-data foundation is not a production identity assurance system.
- `description_private` currently stored unencrypted in SQLite. Only synthetic content is permitted; protected real users must not use this app.
- Local offline drafts stored in IndexedDB are not encrypted. We block sensitive category offline drafts in the UI; production must design encrypted storage, retention, device loss recovery and consent.
- Simple regex redaction only handles some emails and phone numbers. It is not sufficient for public cloud traces, embeddings or live PII.
- Mock email domains (`.invalid`) and webhook IDs from CSV must NEVER be sent to. All routing is local simulation.
- Legacy citizen tracking-token failures are counted persistently per grievance over a one-hour window; the counter is written through the active request connection when verification occurs inside an atomic workflow transaction.

## Account authentication baseline (Task 2B)

- Account passwords use Argon2id; session tokens are high-entropy bearer secrets stored only as SHA-256 digests and expire after seven days. Password changes and account recovery revoke all active sessions; individual sessions can also be listed and revoked.
- Login limits are persisted in SQLite and enforced per normalized account/client-IP pair and per client IP. Proxy forwarding headers are not trusted for rate-limit identity.
- Browser clients send bearer tokens in `Authorization`; the API does not authenticate with cookies, so cookie-based CSRF is not applicable. Do not put bearer or tracking secrets in URLs, logs, or analytics. Any remotely reachable deployment requires TLS.
- Public registration is citizen-only and rejects extra role fields. Staff provisioning requires an authenticated `regional_admin`; the first administrator requires a one-time `NIVARAN_AUTH_BOOTSTRAP_TOKEN` of at least 32 characters, with no default value.
- Profile language is restricted to English, Hindi, or Marathi. Supplied district/subdistrict/locality identifiers are checked against the configured read-only geography source and parent relationships. The shared resolver rejects inactive, mismatched, or quarantined records from both locality mappings and the quarantine registry, including `routing_eligible=0`; it is used for filing, confirmation, work-order creation, staff provisioning, and governance scopes. The default source is a limited synthetic Nanded demo fixture, not official jurisdiction proof.
- Role metadata supports dashboard routing. Operational authorization is enforced server-side for the current protected routes; frontend integration and production identity/security review remain outstanding.
- Authentication schema changes use a separate, repeatable additive migration. Existing grievance rows and legacy high-entropy tracking-token verification are untouched; account passwords and tracking secrets are separate credentials.

### Credential rotation and session revocation

- **Provisioning:** the release-candidate
  `scripts/provision_demo_accounts.py` requires four distinct
  `NIVARAN_DEMO_<ROLE>_PASSWORD` values, restricts the target to a loopback URL,
  and does not print passwords. The predecessor's shared demo credentials must
  not be reused. Rotate credentials and revoke sessions for any accounts
  previously created with that older provisioner before using them.
- **Known current password:** send `POST /api/auth/password` with the current
  bearer token and `{"password":"<current>","new_password":"<new>"}`.
  Passwords must be 12–128 characters. The response is
  `{"login_required":true}`; all of that account's sessions, including the
  presented one, are revoked. Sign in again with the new password.
- **Revoke a single device/session:** authenticate, call
  `GET /api/auth/sessions`, then `DELETE /api/auth/sessions/{sid}` for each
  session to revoke. Session IDs are account-scoped; another account's session
  cannot be revoked.
- **Lost password:** if a recovery code was enrolled, submit it with the new
  password to `POST /api/auth/recover`. Recovery codes are single-use and expire
  after 30 days. Staff recovery also requires explicit approval from an
  authorized regional administrator; that approval expires after 15 minutes.
  Recovery changes the password and revokes all active sessions. An account
  without an enrolled recovery code requires the operator's separately
  controlled recovery process; do not edit password hashes ad hoc.
- **Langfuse project keys:** create a replacement pair in the dedicated
  synthetic project, update the backend process environment out-of-band, restart
  and verify a private synthetic application event in the project UI, then
  revoke the old pair. Never send keys through chat or commit them.
- **Bootstrap token:** it is a one-time initial-admin provisioning secret, not
  an ongoing login credential. Remove it from the process environment after
  successful bootstrap. Do not expose it in logs or source control.

## Centralized operational authorization (Task 2C)

- Protected operational HTTP endpoints and staff agent/business actions reject the legacy `X-Demo-Admin-Key` and require a valid account bearer session. Citizen agent workflows retain the authorized account-session or legacy tracking-token rules.
- Citizens may access account-owned cases only as the owning user. Legacy tracking secrets remain available for unowned legacy cases and do not override an account owner.
- Staff scope comes from explicit assignments validated by the configured read-only geography source. A case must have a resolved incident location in that scope; residence and free-text location labels are never authorization evidence. The default synthetic demo identifiers do not establish real-world jurisdiction.
- Officers additionally require a matching assigned department. Regional administrators are constrained to their explicit jurisdiction and delegated provisioning limits. Auditors are read-only.
- Officers and regional administrators cannot access protected or identity-hiding cases without an active explicit protected-review delegation. Auditors may read their in-scope sanitized form; general case-memory retrieval remains unavailable for protected cases.
- Delegated reviewers can access only sanitized review context and human review, dispute-clearance, and completion-assertion operations within the delegated jurisdiction. Delegation does not enable ordinary case-memory retrieval or automatic closure.
- Lists and agent/business-tool operations apply the same scope and role checks. Mutations also retain deterministic policy, workflow-state and ProofLock safeguards. This implementation does not claim complete nationwide or production-ready cross-jurisdiction authorization.

## Citizen portal and protected review (Task 3A)

- Citizen dashboard/history, grievance details, draft edits, notifications, and evidence metadata are account-owner scoped. Legacy anonymous tracking still requires its high-entropy token; it cannot override an account owner.
- Draft creation remains separate from explicit confirmation. Unknown, mismatched, or unavailable incident geography is never guessed: confirmation leaves the case in `HUMAN_REVIEW` without creating a work order. A confirmed unresolved case may only receive a citizen location update and remains pending explicit staff review.
- Evidence records are bounded metadata (type and caption), not uploaded media or external links. They are readable only by the owning citizen credentials; there is no binary upload or public evidence endpoint.
- An active regional administrator may explicitly grant protected-review access to an eligible officer or regional administrator only within both parties' validated jurisdictions and permitted staff roles. Self-grants, auditor grants, out-of-scope grants, and grants to inactive users are denied; the grantor can revoke the delegation. The decision, dispute-clearance and completion-assertion actions remain human operations.
- Protected-review responses omit account identity. Identity-hiding complaint text is withheld; other protected text uses existing redaction. A delegation never grants ordinary case-memory access or automatic closure.
- Draft creation, edits and confirmation share a server-side protected-disclosure check grounded in Category Master flags. It uses Unicode-preserving normalization and deterministic English, Hindi and Marathi patterns for selected protected families, including partial-signal holds; ambiguous signals are retained for restricted human review rather than guessed into a routine category. It is defense in depth, not universal semantic understanding, and it does not rely on an LLM as policy authority.
- `category_id` remains the citizen's selection, `effective_category_id` records the server's category decision, and `protected_disclosure_review` persists a safety hold separately from either category confidence or `auto_resolution_allowed`. Direct citizen selection has no model-confidence score. Protected or held cases do not receive routine work orders or mock dispatch; the canonical confirmation policy is also used by agent and Setu confirmation paths. Saathi's bounded helper consent does not authorize submitting a detected protected disclosure.
- Schema migration 6→7 adds these fields without rewriting existing grievances. Older incorrectly categorized rows are not retroactively detected by this migration and may remain exposed through legacy operational views. On a restricted local copy, run `py -3.11 scripts\assess_legacy_protected_cases.py "C:\restricted\case-database.sqlite3" > "C:\restricted\candidate-report.json"`. The utility opens SQLite read-only and emits candidate case IDs, reason codes, and existing work-order counts, never complaint text. It can identify known deterministic signals only and is not a complete semantic audit. Restrict access to both the source copy and report; an authorized human must inspect candidates in a privacy-appropriate setting and document the decision. Do not edit rows directly, erase or rewrite work orders, or fabricate audit history. This repository does not yet provide an API for retroactively applying a protected hold to an incorrectly categorized historical case; until an approved audited mechanism exists, the scan is assessment-only, unresolved candidates must not be treated as cleared, and the affected database must not be used for operational disclosure or routing.
- Partial resolution remains an open ProofLock state. It requires a human-approved corrective workflow, a later completion assertion, and explicit citizen confirmation before an eligible routine case can close. Sensitive and identity-protected cases remain non-auto-closeable.

## Officer command center (Task 3B)

- Queue filters and dashboard counts are computed only after the existing case-level role, department, ownership, and jurisdiction checks. Search does not inspect protected complaint text; direct workbench access uses the same case authorization and protected-review delegation checks.
- Workbench classification is a retrieval-backed advisory over redacted text. It cannot change category, policy, workflow state, assignment, or closure. Case Memory uses the shared E5/BM25 hybrid ranker when cached E5 inference is available and an explicitly labeled, thresholded BM25-only fallback otherwise. Its development thresholds are not production-calibrated. Protected history is excluded before indexing; responses contain metadata, scores, and explanations but no historical complaint/resolution text or local cache paths.
- Work-order claims are atomic. Regional administrators may reassign or transfer an open, resolved-jurisdiction case only to an active officer whose department and assigned geography cover that case. The receiving officer becomes the only officer allowed to assert completion for a claimed order.
- Completion evidence is redacted metadata only; no binary files or external URLs are accepted. Corrective actions, assignment changes, incident status, and notification acknowledgements are persisted in local SQLite and added to the Trust Trail. Incident status never changes individual grievance states.
- Completion remains a work assertion, not proof of repair; only the citizen-confirmation and deterministic ProofLock path can close an eligible routine grievance. Auditors remain read-only.

## Regional administration and auditor governance (Task 3C)

- Regional dashboards, grievance oversight, incident groups, SLA alerts, staff lists, and policy overrides are filtered to the administrator's validated jurisdiction. Incident groups are included only when every member case is in scope; protected-member rationale is withheld.
- Department service areas are explicit, validated geographic boundaries. Once a department has service-area configuration, officers can access only cases inside active areas; revoking every area denies access. Officer provisioning and administrator reassignment apply the same check. Geography parent identifiers are returned only when verified from the configured parent relationship.
- Administrators may manage only direct reports and cannot expand their own delegated roles or staff limit. Deactivating a regional administrator cascades deactivation and session revocation to that administrator's provisioned descendants; each account must be explicitly reactivated.
- Category policy overrides are validated, scoped, versioned, and audited. They can change SLA days, default priority, and policy note only; safety flags and responsible department remain sourced from Category Master. Confirmation snapshots the selected policy, and later versions never rewrite historical snapshots or due dates.
- Auditor endpoints are read-only and jurisdiction-filtered. Audit pagination is applied in SQL; protected audit reasons and internal staff identities are redacted. Sanitized health responses omit filesystem paths, credentials, and raw runtime details.
- These governance APIs do not claim complete nationwide authorization across future integrations; every operational access decision continues to require the existing centralized resource checks.

## AI provider boundary (Task 4A)

- Advisory model execution is disabled by default. Local inference requires explicit `NIVARAN_LLM_PROVIDER=local`, loads only cached model files, and does not execute model-provided remote code.
- External OpenAI-compatible inference is blocked for grievance prompts; raw complaint text must not be sent to a cloud provider. No external AI credentials or paid service are required.
- Local inference remains unverified on the current machine: both Python 3.11 environments use CPU-only PyTorch despite an installed RTX 3050. A prior Qwen run recorded substantial latency, weak Hindi/Marathi summaries, and a separate native access violation. Local mode must remain opt-in until a stable runtime is verified.
- The deterministic Category Master and workflow policy remain authoritative. Model-generated categories are allowlisted and policy flags are never accepted from model output.

## Durable agent workflow and confirmation boundary (Task 4C)

- LangGraph checkpoints are stored in the application SQLite database using an additive, repeatable migration. Restored staff threads are bound to their server-derived actor ID; changed complaint text or broad location is rejected.
- Public intake creates only a paused advisory checkpoint. Linking it to a grievance requires the saved thread to be awaiting confirmation and its text/location to match the server draft. The thread ID is correlation metadata, never authorization or consent.
- Only the existing citizen confirm route, after owner-session or high-entropy tracking-token verification, persists deterministic policy/routing and then resumes a linked graph with server-derived confirmation and persisted-operation metadata. Agent HTTP payloads cannot forge that operation.
- The resumable intake graph action node only reports an already-persisted result; it cannot create grievances, work orders, routing, or closure. No operational mutation is performed by intake or an unconfirmed graph run. Sensitive cases and unresolved jurisdiction remain in human review; no automatic closure is introduced.
- Confirmation responses expose only continuation status, error class, opaque IDs, and sanitized audit-node names. The grievance database remains authoritative if advisory continuation is unavailable.

## RootCause Radar candidate safeguards (Task 4D)

- Incident analysis receives only cases visible under centralized authorization and excludes sensitive/identity-hidden cases before semantic encoding. It uses redacted complaint text locally and requires matching Category Master category, validated same-district locality/subdistrict, temporal proximity, and an E5 similarity threshold.
- Unresolved geography, missing timestamps/descriptions, or unavailable E5 inference produce no candidate groups; there is no category-only or free-text-locality fallback. Inputs are capped and truncation is surfaced.
- Candidate scores are uncalibrated ranking aids, not probabilities or evidence of causation. Groups retain every grievance ID and require human review; merge/split and status operations remain separately authorized and never mutate member grievance states or close cases.
- Synthetic positive/negative controls showed weak Hindi/Marathi separation for semantically related but distinct same-category complaints. The feature remains candidate triage only; duplicate precision/recall is not validated.

## SLA Rescue operational safeguards (Task 4E)

- SLA risk is a transparent deterministic heuristic, not trained ML or a calibrated probability. It compares current `due_at` with the historical category median and uses explicit state, scoped open-department workload, 90-day same-category/geography recurrence, and persisted transfer-loop counts. Responses expose reason codes and low-data/uncalibrated uncertainty.
- `GET /api/officer/insights` is read-only. Alert persistence occurs only through the authorized regional-admin scan or the local scheduled scanner, and repeats are idempotent by case/severity/deadline. Protected cases are excluded before aggregation and notification creation.
- Operational aggregates are computed over the caller-visible case set; no cross-jurisdiction counts are returned. The scheduled scan is local-only and logs failure class without complaint text, credentials, or raw exception payloads. Mock notifications are never sent externally.

## Voice and observability safeguards (Task 4F)

- `/api/voice/transcribe` requires explicit consent, enforces upload size/duration limits, writes audio only to a temporary file, and attempts cleanup on every exit. The local `faster-whisper` loader resolves cached snapshots only (`local_files_only=true`) and passes a resolved local path to inference; absent or incomplete model files produce a manual-entry fallback, never an invented transcript.
- ASR output is returned only as editable text requiring citizen review. It does not create, confirm, categorize-authoritatively, or route a grievance. No external speech provider is configured. No genuine labeled English/Hindi/Marathi recordings are present, so WER/CER and language-specific accuracy remain unmeasured.
- Optional `NIVARAN_TRACE_DIR` writes local allowlisted metadata only. Optional Langfuse export is implemented but requires dedicated project keys configured by an operator; it is not configured in the default environment. Instrumented events include retrieval/model/workflow/policy/auth/tool/incident/SLA/voice outcomes and safe timing/status fields. Raw complaint text, ASR transcripts/audio, account or tracking credentials, protected identities, and private chain-of-thought are not trace fields. Automatic public sharing is disabled. Only the owner can approve and share the isolated synthetic projection. End-to-end multi-request correlation and signed-out public trace verification remain incomplete; no public trace URL is claimed.

## ProofLock evidence model

- Work order *created* ≠ work completed.
- Officer clicking *completed* is an **assertion**; verify through authorized, independently sourced evidence as integrations evolve.
- For eligible routine cases, the starter requires completion assertion plus citizen `fixed=true`. Missing work, sensitive classification, and open dispute block closure.
- The citizen portal distinguishes `PARTIALLY_RESOLVED` from `CLOSED`; partial reports remain open until corrective review and later citizen confirmation.
- Silence is **not** consent. No automatic closure for non-response.
- Community incident group confirmation must never close another citizen's ticket.

## Future deployment prerequisites

Threat modeling, formal identity/role management, safe consent and guardian/proxy flows, encryption at rest, audit access controls, security tests, field validation with elders/low-literacy users, registered grievance authority partnership, retention/deletion requests, disaster/recovery and verified jurisdiction data.

## Group 4 P0 release security status

- Real Qwen inference was verified only in a separate GPU worker process on cached weights. The worker receives bounded text, uses offline-only model loading, has no shell or remote-tool access, and has a hard subprocess timeout. Model output can be advisory and hallucinated; deterministic Category Master policy and authorization remain authoritative.
- The observed 0.5B model output is not release-certified for Hindi/Marathi extraction. No inference quality claim may rely on provider=none or a successful JSON parse alone.
- Private evidence supports bounded WAV, PNG, JPEG and PDF validation. Files are content-signature checked, filename constrained, quota bounded, versioned, hashed and stored outside public directories. Metadata-only evidence remains separate from binary private storage.
- Langfuse account authorization and export are optional and require operator-managed project keys. Local traces are allowlisted and synthetic-only sharing is mandatory. No public URL is fabricated.
- No genuine human voice recordings or independent holdout authorization were available. WER/CER and final sealed-benchmark scoring remain explicitly not_run/blocked.

### Transaction-bound routine action

The intake checkpoint cannot authorize writes. After citizen authorization and
the Policy Gate, confirmation invokes a separate synchronous dispatch graph in
the same SQLite transaction. Only two booleans enter graph state. The connection,
case ID and scope stay in local closures. A second Category Master and scope
check precedes each write. A unique initial-route key and readback protect
against duplicate and mismatched work orders. SQLite busy or locked conditions
retry at most twice inside savepoints. Failed verification aborts confirmation.

The local fallback runs the same functions without LangGraph if the package is
absent. The AI_SYSTEM certificate identifies automated dispatch. It supplies
no physical evidence or officer assertion. Protected cases do not enter this
tool. Local trace metadata distinguishes the dispatch engine and records no
complaint text. The standard resumable graph remains advisory.

## Disclosure holds

Delegation authorizes a review decision. Protected location masking still applies. The Setu local draft filter checks for recognizable private text before writing to IndexedDB. It can miss private details and can reject harmless text. Local drafts are unencrypted. Use synthetic demonstration data only.

## Synthetic routing evidence

The [confirmation contract](API_CONTRACT.md#optional-synthetic-routing-correction)
allows an explicit local simulation only for misrouted complaints. A citizen
cannot supply a queue, service receipt, completion state or evidence flag.
The simulated assertion is attributed to AI_SYSTEM and remains subject to the
citizen verdict and dispute rules. The model interface accepts advisory output
only. External inference on grievance data remains blocked. See the
[private trace procedure](../backend/app/observability/README.md).

## Hosted trial isolation

There is no HTTP route for the hosted adapters. They accept only a bounded
integer index into the hash-checked, reviewed routine section of validation v1.
The bundled Category Master hash and both protection flags must also match.
Keys are process-only. The ordinary adapter blocks external grievance inference.
No hosted output can supply authorization or trigger a tool. Remote traces
retain a closed vocabulary of codes, boolean results and bounded counters.
Use the [operator instructions](../FINAL_OWNER_CHECKLIST.md) for private checks.
