# Citizen accessibility components

- `EasyModeHome.tsx` — large-button report/track/help entry.
- `LanguageSwitcher.tsx` — three-language selector; exact copy dictionaries in `frontend/messages/` need review by fluent speakers.
- `OfflineNotice.tsx` — browser network indicator; not proof that server is reachable or that upload succeeded.
- `VoiceRecorder.tsx` provides temporary audio preview, explicit consent, local transcription and editable review. No audio is persisted in local drafts.
- `SaathiPanel.tsx` supports scoped helper consent and assisted drafts. The citizen retains confirmation authority.
