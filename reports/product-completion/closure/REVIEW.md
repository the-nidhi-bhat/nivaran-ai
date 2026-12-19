# NIVARAN AI · Windows candidate review

The [integration follow-up](../../../docs/INTEGRATION_CANDIDATE.md) records 68/69. The counts below describe the earlier checkpoint.

The preserved baseline is `ea7ddb7d27eb545178430fc94cd519c469515c34`. This is an internal synthetic review on Windows. Independent evaluation, production decisions and owner sign-off remain separate. No changes to the backend API, schema or authentication policy.

**67 of 69 requirements verified. All 398 active control groups have individual evidence.** Of the 199 previously unverified groups, 197 passed and two were unreachable. All 28 unmapped groups were retired. The new voice selector passed. G2 remains open for conditional translations and assistive labels. C3 remains open for physical microphone verification and recognition quality. English had 0 word edits over 16 reference words, Hindi 11 over 19 and Marathi 16 over 12 using synthetic audio in Chromium. These samples give no population accuracy estimate.

## Evidence

- [Route and screenshot register](routes.md) · [Formal matrix](../acceptance-matrix.md)
- [Current controls](../sprint/controls.tsv) · [Original controls](baseline.tsv) · [Retired controls](retired.tsv) · [Outstanding checks](remaining.tsv)
- [Spoken input samples](speech.md) · [Execution record](checks.md)
- [Explore Demo](http://127.0.0.1:3320/portals) runs on the Windows host with the explicit local development flag and approved synthetic database. The production probe returned HTTP 404 and the development check returned 204.

## Reconciliation

The earlier ledger had 427 groups. Six obsolete, unimported implementations accounted for all 28 unlinked groups. The live route sweep reached their replacements for staff portals, consent, queue, case details, work orders and human decisions. The production build and workflow regressions exercised the retained implementations after removal. Two more groups, UI-297 and UI-299, could never render. TrustTrail was the sole caller of AuditTimeline and rendered it only after a successful unscoped load. Scope changes and errors already run through the surrounding view. The scoped ledger, authorization errors and functional retry remain available. The new spoken-language selector is UI-428. The result is 398 active groups.

An individual pass records the specific interaction in the ledger. Input retention, selection, navigation and submission are distinct observations. A shared group can have many instances. A successful control exercise does not certify every combination, translation or external service. UI-413 opened nine government resources in separate tabs with no referrer or opener. Seven returned HTTP 200. DARPG and myScheme returned 403 in this Brave run. The external access restrictions are unresolved.

Local browser evidence lives under `reports/acceptance-run/probe27` and `reports/acceptance-run/closure28`. The diagnostic copy added data attributes only in the disposable build. Its early runs stopped on some timeouts and setup failures. Only completed control assertions are credited. Use the ID and line in the ledger for lookup. The stage labels in early logs can retain the previous navigation. No fixture credentials, cookies, private traces or raw browser artifacts are included in Git.

## Visual review

I examined contact sheets of all 21 routes and 39 staff sections plus conditional states, role-specific menus, voice review and the galleries. The landing page and authentication galleries keep the original images and controls. In narrow authentication layouts the photos form a short strip, leaving space for the form. Large-screen staff tables needed a visible header as rows scrolled. The new height limit applies to long tables, with row focus and selected-state highlighting. A second pass found excessive vertical space beneath collapsed regional and auditor navigation. The updated grid keeps that row at its content height. All 117 staff section measurements showed zero horizontal document overflow.

The officer shortcuts now dismiss on outside interaction, restore focus on Escape and avoid overlapping menus. Approval and regional incident links now reopen the selected record after a different manual lookup. The Marathi Easy Mode label matches the public header. The voice panel separates speech language from the display language, marks transcription as editable and keeps an edited transcript after a failed retry. Do not rely on the Hindi or Marathi transcript without reading it.

## Physical microphone check

Use the local Citizen demo in Brave and a quiet room. Open the voice panel on Report a grievance. Record one short, invented sentence each in English, Hindi and Marathi. Select the matching spoken language, play back, transcribe and compare the words. Correct one error and transfer the edit. Cancel a recording, check that the microphone indicator clears and verify typing still works after permission denial. Do not submit. Report the browser permission outcome and any incorrect words without sending private recordings.
