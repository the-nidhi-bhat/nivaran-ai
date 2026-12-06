# Citizen accessibility components

- `EasyModeHome.tsx` — large-button report/track/help entry.
- `LanguageSwitcher.tsx` — three-language selector; exact copy dictionaries in `frontend/messages/` need review by fluent speakers.
- `OfflineNotice.tsx` — browser network indicator; not proof that server is reachable or that upload succeeded.
- `VoiceRecorder.tsx` — ephemeral browser recording; transcription upload requires explicit consent, and returned text remains editable before use. Audio is not stored for offline submission.
- `SaathiConsent.tsx` — assistance mode informational consent UI. Real helper identity is not implemented.

Preserve simple props. Every component should remain independently testable and accessible.
