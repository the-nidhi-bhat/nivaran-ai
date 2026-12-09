# Accessibility and localization status

## Implemented surfaces

- Citizen and staff interfaces provide English, Hindi, and Marathi copy in
  selected user-facing flows.
- Inter Latin and Noto Sans Devanagari font files are included with their
  SIL Open Font License texts under `frontend/public/v4-fonts/`.
- The shared V4 design system documents visible labels, accessible names for
  icon-only controls, status text in addition to color, keyboard-oriented
  navigation, dialogs, tables, loading states, and responsive layouts.
- Voice transcription is consent-gated, editable, and requires review before
  intake. Manual text remains available.
- The isolated browser acceptance runner includes an axe scan of the citizen,
  officer, regional administrator, and auditor portals. It fails on critical
  or serious WCAG A/AA violations. The 9 December 2026 rerun passed with no
  such findings; this automated scan is not certification.
- Setu supports eligible local offline text drafts; these are not submissions,
  are not encrypted in this prototype, and protected-case offline drafts are
  disabled.

## Not yet verified

No independent WCAG conformance audit, human keyboard/zoom/screen-reader
acceptance audit, complete native-speaker translation review, or multilingual
human voice WER/CER evaluation is claimed. Matching locale keys and automated
axe checks do not prove that translations are complete or accessible. The
application is a hackathon prototype, not an accessibility-certified public
service.

See [V4 design-system guidance](V4_DESIGN_SYSTEM.md),
[voice evaluation protocol](HUMAN_VOICE_PROTOCOL.md), and
[acceptance evidence](TEST_REPORT.md).
