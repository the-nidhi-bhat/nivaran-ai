# Product scope — what NIVARAN is and where it operates

**Product statement:** From complaint intake to a citizen-verifiable outcome. Citizen sees a low-literacy-friendly multilingual experience; a policy-safe workflow writes real actions to a **mock** backend; officers and citizens can audit the lifecycle.

## Geographic decision

**Demonstration geography: synthetic Nanded district, Maharashtra, India.** Organizer-supplied 800 historical grievance examples have broad taluka/locality fields covering 16 example talukas. The category dataset is not a nationwide law/policy registry. Department Directory entries, contacts and SLA numbers are synthetic illustrative samples. We MUST NOT claim coverage of all India's incidents, jurisdictions or live departments.

**Product design target: configurable district-first platform** with explicit region adapters and data imports; longer-term multi-district and India-wide integration is an aspiration subject to official validated mappings, approvals, local language policy, privacy and security readiness. Never extrapolate the synthetic Nanded training labels to India. `broad_location` is a user-supplied label in this starter, not a geocoded official jurisdiction proof.

## Core citizen journey

1. **Setu:** Simple home, large buttons, Marathi/Hindi/English strings, optional offline text draft. Offline local draft is **not submitted**; protected-category offline storage is disabled in the unencrypted demo.
2. **Saathi:** A citizen can grant a time-limited, revocable helper permission for one routine draft; the backend records the grant/actions, and only the citizen can submit. Production use would still require an approved helper identity model and broader safety/accessibility review.
3. **Intake:** Online text and consented local voice transcription are implemented. Faster-Whisper output is editable and requires citizen review. The optional local LLM is advisory only; deterministic classification, Category Master policy, and citizen confirmation remain authoritative.
4. **Citizen confirmation:** A server draft is created, then confirmed. Only then does the mock backend issue authorized routing and work-order records.
5. **Policy:** Source-of-truth flags route sensitive/uncertain cases to human review and block illegal auto-actions.
6. **Memory/Radar:** Case Memory combines BM25 with optional cached multilingual E5 and an explicit BM25 fallback. Protected history is excluded; retrieval remains supporting evidence. RootCause Radar proposes human-reviewed incident candidates without losing ticket identities; similarity quality is not independently validated.
7. **Rescue:** Deterministic, explainable, jurisdiction-scoped SLA risk heuristic and alert flow; it is not trained or calibrated.
8. **Action:** Update mock database, work order and audit. No actual government contacts.
9. **ProofLock:** Officer completion assertion + current policy/evidence checks + citizen confirmation for eligible cases; disputes reopen under the same grievance ID. A photo or asserted completion alone cannot objectively prove repair.

## Differentiation and demo story

An older citizen faces a water shortage, speaks or types in Marathi, saves draft if offline, confirms when online; officers recognize similar reports, check time-to-deadline, record a mock repair work order and request verification. Citizen can say "not fixed". Explain that this story is illustrative: measured impact and actual rural trials must be gathered later.

## Official requirements vs our extensions

Official: multilingual text/voice, structured confirm, category policy, vector RAG, duplicate similarity+location+time, predictive SLA alerts, backend tools, human oversight, and observability.

NIVARAN extensions: Setu (offline-first capture), Saathi (assisted consent), RootCause Radar (root incident presentation), SLA Rescue (explainable escalation), ProofLock (outcome integrity), spoken status, and optional image review/GIS.

## Feature status language

- **Working** = code tested against persisted mock backend.
- **Baseline** = real deterministic implementation with a documented limitation.
- **UI only** = navigable affordance with missing backend/auth/voice wiring.
- **Not connected** = roadmap architecture; never claim it works in the demonstration.

Last updated: 9 Dec 2026. Reconcile new organizer PDFs here before implementation if they differ from this scope.
