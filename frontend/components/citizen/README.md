# Citizen accessibility components

- `EasyModeHome.tsx` — large-button report/track/help entry.
- `LanguageSwitcher.tsx` — three-language selector; exact copy dictionaries in `frontend/messages/` need review by fluent speakers.
- `OfflineNotice.tsx` — browser network indicator; not proof that server is reachable or that upload succeeded.
- `VoiceRecorder.tsx` — **ephemeral browser-local preview**, not transcription or offline upload.
- `SaathiConsent.tsx` — assistance mode informational consent UI. Real helper identity is not implemented.

Preserve simple props. Every component should remain independently testable and accessible.
