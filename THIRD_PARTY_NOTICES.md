# Third-party notices and provenance

This file is a partial register of third-party material identified in the
repository. It is not a license for NIVARAN AI as a whole. The repository has
no root `LICENSE`; no project-wide MIT or other open-source license is
asserted.

| Material | Repository use | Attribution / license evidence |
|---|---|---|
| Inter font | `frontend/public/v4-fonts/inter-latin.woff2` | SIL Open Font License 1.1; accompanying `Inter-OFL.txt` is included. |
| Noto Sans Devanagari font | `frontend/public/v4-fonts/noto-sans-devanagari.woff2` | SIL Open Font License 1.1; accompanying `NotoSansDevanagari-OFL.txt` is included. |
| Vidhana Soudha panoramic photograph | `frontend/public/officer-vidhana-soudha.jpg` | *Vidhana Soudha (Bengaluru) – Panoramic view*, by iMahesh, [Wikimedia Commons source](https://commons.wikimedia.org/wiki/File:Vidhana_Soudha_(Bengaluru)_-_Panoramic_view.jpg), [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Retain attribution and share-alike obligations for adaptations. |
| Frontend runtime dependencies | `frontend/package.json` and `frontend/package-lock.json` | Direct packages checked against the lockfile package metadata: `lucide-react` is ISC; `next`, `react`, and `react-dom` are MIT. Exact resolved versions are recorded in the lockfile. |
| Frontend development and test dependencies | `frontend/package.json` and `frontend/package-lock.json` | Direct packages checked against the lockfile package metadata: `@axe-core/playwright` is MPL-2.0; `@playwright/test` is Apache-2.0; TypeScript is Apache-2.0; the direct `@types/*` packages are MIT. Exact resolved versions are recorded in the lockfile. |
| Qwen, multilingual E5, and Faster-Whisper model weights | Optional local downloads; not bundled | Follow the exact model card, model license, and upstream usage terms for the version actually downloaded. A library license does not replace a model-weight license. |
| Optional FLEURS speech evaluation data | Not bundled; mentioned only as an alternative in the voice protocol | The protocol identifies `google/fleurs` as CC BY 4.0 and requires attribution if used. |
| Synthetic HackFusion CSV pack | `data/*.csv` | The in-repository notes identify these as synthetic organizer-provided demo records, not official records. A separate redistribution license was not established in the repository; do not infer one. |
| Python packages, transitive packages, and other third-party assets | `backend/requirements.txt`, the Windows constraints file, and repository assets | Several installed Python distributions did not expose a license field or license classifier. No license is inferred for those packages. This register is not a complete dependency SBOM; check each exact distribution and asset's upstream notice before redistribution. |

The applicable license for each third-party component remains separate from
the project's unlicensed original code. Preserve upstream notices and confirm
rights-holder/competition authorization before adding a root project license.
