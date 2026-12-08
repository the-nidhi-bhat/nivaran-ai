# NIVARAN V4 design system

Import `frontend/components/design-system/v4.css` from the consuming route or layout and put the `v4` class on the page container. This scopes the tokens and keeps the feature opt-in. Set the container’s `lang` from the shared locale provider. The primitives live in `frontend/components/design-system/Primitives.tsx`.

| Purpose | Token | Value |
| --- | --- | --- |
| Primary navy | `--v4-navy` | `#082B4C` |
| Institutional blue | `--v4-blue` | `#123D65` |
| Primary actions and selected navigation | `--v4-amber` | `#FFB000` |
| Cards | `--v4-white` | `#FFFFFF` |
| Page and quiet surfaces | `--v4-surface` | `#F5F6F8` |
| Borders | `--v4-border` | `#D1D7DF` |
| Default radius | `--v4-radius` | 6 px |
| Body and headings | `--v4-body`, `--v4-heading` | Inter / Noto Sans and Georgia / Noto Serif. Hindi and Marathi prefer Noto Sans Devanagari. |

- Use `Button variant="primary"` for the primary action. Give icon-only buttons an accessible name and mark decorative Lucide icons `aria-hidden`. Apply `v4-button v4-button--primary` to a link that needs the same appearance.
- Wrap native inputs, textareas, and selects in `Field` with a visible label. Use `Card` with a unique heading ID.
- Use `Table` with a short accessible name and explicit column headers. Its focusable scroll region keeps wide tables reachable on small screens.
- Use `Badge` to display text status alongside color. Pair `Alert error` with a recovery action when retry is available. Use `Skeleton` during loading and `EmptyState` after a successful response with no records.
- Use `Dialog` with a unique title ID, dismissal action and explicit confirmation. The native dialog provides keyboard focus containment and Escape dismissal.
- Use `ResponsiveNav` with a controlled expanded state, a unique container ID, and `aria-current` on the active destination. Keep controls and content in the same keyboard order as their visual order.

Inter Latin and Noto Sans Devanagari are served from `frontend/public/v4-fonts/` under the included SIL Open Font Licenses.
