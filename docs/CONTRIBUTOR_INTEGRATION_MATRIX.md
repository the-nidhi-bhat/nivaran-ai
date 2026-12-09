# Contributor integration matrix

This matrix records repository evidence only. It does not infer unavailable
work or attribute unverified implementation to a teammate.

## Owner-approved team responsibilities

| Team member | Assigned responsibilities |
|---|---|
| Nidhi — Team Lead | Backend and AI |
| Arati | Frontend and Documentation |
| Samrudhi | Backend |
| Shreya | Multilingual Support, Accessibility and Documentation |

These are official team assignments, not a claim about individual Git activity.
The source evidence below records preserved branches and commit ancestry
separately. Git author metadata remains unchanged.

> **Historical branch snapshot:** ancestry and integration statements below
> describe the V4 integration branch and source refs, not the current `main`
> release status. PR #7 and the later handover were merged after that snapshot.
> Check the live Git history before treating a branch-status statement as
> current.

| Contributor | Source evidence | Implemented contribution | Integration status | Remaining evidence |
|---|---|---|---|---|
| Nidhi | `feature/ai-orchestration`, `feature/m3-langgraph-orchestration`, `feature/smart-complaint-assistant`, `feature/backend-core` and commits `3284a33`, `a03083b`, `b0111a0`, `cc34327` | Starter backend, retrieval-assisted intake, E5 retrieval, LangGraph/M3 orchestration, hardened auth/database foundations and AI/audit documentation | Integrated; `integration/nivaran-v4-production` contains the source lineages and merge checkpoints | Independent live Qwen/E5, public observability and independent evaluation remain external/release gates |
| Arati | Remote branch `feat/v4-arati-public-citizen` at `a07e68a`, branch ancestry from `a40b9e6` | Shared V4 design system, officer command center, regional governance, authentication/geography UI, auditor UI and citizen tracking/ProofLock/Setu workflows | Integrated; public citizen, admin, auditor and officer commit ancestry is preserved in merge `a70dbd3` | Fresh source remains reviewable on the original remote branch; no unrepresented frontend changes identified |
| Shreya | Remote branch `feat/shreya-v4-public-citizen` at `aacf9ed` | V4 public citizen frontend contribution | Review result: source branch is not an ancestor of the production branch and is separate from Arati's integrated citizen implementation | No additional required functionality was identified beyond the Arati lineage already integrated. Preserve branch for review rather than overwrite it |
| Samrudhi | Remote branch `feature/backend-core` and PR `#6`; checkpoint `8fb254e5eae8b08bad2aeb7b5b4dd8f071004a8d` | Database schema/migration and foreign keys, atomic SQLite transactions, backup/restore, agent APIs, notification/dispute handling, incident-member APIs, security and test/handoff documentation | Integrated; `feature/backend-core` is an ancestor of the production branch and the original commits remain in merged Git history | No unavailable backend contribution identified |

## Integration evidence

- Arati's three V4 branch lineages are merged through `a70dbd3` and remain
  visible in the merge-commit parent history.
- Arati's public citizen branch tip `a07e68a` is an ancestor of the production
  branch.
- Arati's officer branch tip and auditor/admin branch tips are ancestors of
  Arati's merged public-citizen branch ancestry.
- Nidhi's AI/retrieval/orchestration branch work remains in the unified history.
- Shreya's branch has not been blindly merged because the Arati public citizen
  implementation is already present and conflict resolution would otherwise
  risk discarding stronger integrated fixes.
- Shreya's original commit `aacf9edbaa0a899733e590f5f402f0c9ef34aac4`
  is preserved on `origin/feat/shreya-v4-public-citizen` with its original
  Git author metadata. It is not an ancestor of the production branch, but it
  is genuine source history and does not require re-authorship or cherry-picking
  over the newer Arati citizen implementation.
- Samruddhi's PR `#6` is draft/open against `develop`, and
  `feature/backend-core` is an ancestor of `integration/nivaran-v4-production`.
  Checkpoint `8fb254e` is preserved in ancestry.
- No contributor work was fabricated or rewritten.
