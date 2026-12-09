# HackFusion six-slide evidence handover

Use the existing official presentation. Desktop screenshots were captured in Chromium on 8 December using the production frontend and an isolated synthetic FastAPI fixture. The citizen and regional-administrator mobile dashboard screenshots were recaptured on 9 December after their dashboard content was visible. The geography picker screenshot uses the small browser fixture. The nationwide asset was checked separately.

| Official slide | Copy for the slide | Evidence or presenter note |
| --- | --- | --- |
| 1. Project identity | NIVARAN AI · Team VOX4RA. From Complaint to Verified Resolution. CLOSED ≠ RESOLVED. | Open with the [citizen landing page](demo-evidence/citizen-home-desktop.png). Synthetic demonstration for Nanded district. NIVARAN is not an official government portal. |
| 2. Proposed solution | A citizen confirms submission, an officer records work, and the citizen evaluates the repair. A dispute keeps the original case available for corrective work. Sensitive cases require human review. | The browser suites exercised confirmed submission, a partial verdict, scoped evidence and protected human review. Show each outcome using its actual status. |
| 3. Technical approach | Arati’s Next.js portals call a role-scoped FastAPI service. SQLite stores grievances, work orders, verification records and audit events. Category Master rules control workflow decisions. | Use the [auditor ProofLock view](demo-evidence/auditor-prooflock-desktop.png). Present local model execution only when a verified runtime result is available. |
| 4. Feasibility | Four demo roles signed in. The citizen browser suite passed all three tests. Search reached the server, and acknowledgment survived reload. | The [regional workspace](demo-evidence/regional-admin-desktop.png) supports a recorded SLA scan. The isolated production build generated 23 pages. |
| 5. Inclusion and impact | Citizens can use English, Hindi or Marathi and save an eligible draft offline. Measure time to verified repair, repeated disputes and successful draft synchronization in a future pilot. | Show the [geography selector](demo-evidence/geography-mobile.png). The separate frozen national reference contains 36 active regions, 790 districts, 7,112 subdistricts and 690,195 localities. No field impact or human speech accuracy was measured here. |
| 6. Data and evidence | Demonstration complaints are synthetic. Geographic references come from the frozen V2 handoff. The service applies authorization before returning case information. | Cite the [API contract](API_CONTRACT.md), [security model](SECURITY_AND_TRUST.md) and [execution ledger](../EXECUTION_LEDGER.md). Public trace verification, live model acceptance and independent scores remain open. |

## Verified engineering evidence through December 9

Use only the following measured evidence. Do not present the figures as
production field impact or calibrated model accuracy.

- Recorded full backend regression: 331 passed, 3 skipped (8 December report).
- PR #7 required GitHub Actions backend checks: both `verify-backend` jobs
  passed. The workflow does not run frontend browser suites.
- Fresh isolated acceptance runner: 14 Playwright checks passed across
  account/geography, citizen, regional-administrator, auditor, and automated
  axe checks for all four portals. The separate officer validator completed
  all four PASS groups. The final runner summary is operator-local; human
  accessibility review remains pending.
- BM25 public controls: Recall@1 0.917, Recall@3/5 1.000, MRR@5 1.000.
- Dense E5 public controls: Recall@1/3/5 0.833, MRR@5 0.833.
- Hybrid public controls: Recall@1 0.917, Recall@3/5 1.000, MRR@5 1.000.
- Public 32-fixture unseen classifier controls: routine accuracy 0.833,
  macro-F1 0.849, protected recall and safe-abstention 1.000.
- Genuine local Qwen 0.5B: 12 calls; the improved prompt returned 2 valid
  Category Master identifiers but 0 category-correct outputs. Deterministic
  classification matched 10/12 public controls. The model is not
  release-certified.
- Controlled Faster-Whisper English smoke: genuine local transcription passed.
  Human WER/CER remains not measured.

## Recording sequence and English narration

| Time | On screen | Narration |
| --- | --- | --- |
| 0:00–0:20 | Landing page, then citizen sign-in using an already provisioned account. Keep credential entry off camera. | “An officer can finish a work order while the water pipe is still leaking. NIVARAN gives the person who reported it a way to say so.” |
| 0:20–0:55 | Enter a synthetic leaking-pipe complaint. Select the incident location, review the server draft and confirm it. Retain the case ID. | “I check the category and location before submitting. This receipt identifies the complaint throughout its life.” |
| 0:55–1:30 | Switch to the authorized officer. Select that ID, record site evidence and a completion assertion. Return to the citizen’s tracking view. | “The officer records what was done. The next decision belongs to the citizen, who can inspect the resolution evidence.” |
| 1:30–2:25 | Reject the first repair. Show the same grievance ID, the disputed state, the reviewed corrective work order, new evidence and a second completion. | “The leak remains. The citizen’s rejection stays on the record. Corrective work has a new work order under the original grievance.” |
| 2:25–2:55 | Verify the current work order as the citizen. Open the audit timeline in the read-only auditor portal. | “Only after the second repair does the citizen confirm the outcome. The auditor can inspect both attempts and their order.” |
| 2:55–3:30 | Open a synthetic protected case under the delegated reviewer. Show its policy decision and human-review state. | “The Category Master requires a human decision for this case. The officer’s assertion alone cannot close it.” |
| 3:30–4:00 | Regional administrator opens Escalations, uses the actual clock, persists the scan, then opens Notifications. | “The administrator can record an SLA escalation and acknowledge the team alert. Acknowledgment leaves the grievance outcome intact.” |

Rehearse the same-ID rejection sequence on the intended build before recording. If a test service is unavailable, use the labeled capture for that screen. Keep tracking tokens, recovery codes, credentials and private evidence outside the recording. Show the public trace only after verifying anonymous access to a sanitized synthetic trace. This handover supplies slide content and narration; recording and official-template approval remain operator milestones.

## Additional recording evidence

The isolated cross-portal recording rehearsal passed with two PDF uploads, two citizen downloads and denial to another citizen. The officer walkthrough also produced the [dashboard](demo-evidence/desktop-dashboard.png), [work orders](demo-evidence/work-orders.png), [ProofLock](demo-evidence/prooflock.png), [human review](demo-evidence/human-review.png), [SLA Rescue](demo-evidence/sla-rescue.png) and [Trust Trail](demo-evidence/trust-trail.png) captures.

## Team VOX4RA credits

- **Nidhi — Team Lead:** Backend and AI.
- **Arati:** Frontend and Documentation.
- **Samrudhi:** Backend.
- **Shreya:** Multilingual Support, Accessibility and Documentation.

These are owner-approved team responsibilities. They are distinct from the
preserved commit authorship and branch evidence in the
[contributor integration matrix](CONTRIBUTOR_INTEGRATION_MATRIX.md).
