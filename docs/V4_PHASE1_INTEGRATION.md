# V4 geography integration for Shreya

The signup form uses a controlled residential selector. The incident form can consume the same component with independent state. Its location must come from the grievance being reported. Keep each selection in its own state, including when restoring drafts.

```tsx
import GeographicSelector from '@/components/geography/GeographicSelector';
import {useAccountCopy} from '@/components/account/copy';
import {incidentFields, locationFields, type GeographicSelection} from '@/lib/geography';
import '@/components/design-system/v4.css';

const {t} = useAccountCopy();
const [residence, setResidence] = useState<GeographicSelection>({});
const [incident, setIncident] = useState<GeographicSelection>({});

<GeographicSelector
  legend={t('Residential location (optional)')}
  value={residence}
  onChange={setResidence}
  showReferences={false}
/>;
<GeographicSelector legend={t('Incident location')} value={incident} onChange={setIncident}/>;

const profileFields = locationFields(residence);
const grievanceFields = incidentFields(incident);
```

Render inside the existing LocaleProvider and a container using the V4 class. Use profile fields with registration or profile updates. Spread grievance fields into the existing grievance create/edit body alongside its other fields. Both current DTOs accept `district_code`, `subdistrict_code` and `locality_code`. The State/UT guides selection and stays in the selector state. A State/UT alone produces no incident fields. Codes remain strings and the selector carries the backend `geo_id` plus verified parent relationships. Changing a parent clears descendants. A district-linked municipality can be selected without choosing a subdistrict. Search resolves each result against its backend hierarchy before enabling selection.

When removing previously saved values via PATCH, send explicit nulls for cleared location fields according to the receiving route's update rules. The helpers omit absent keys by design. Keep `broad_location` as a separate human-readable field. Keep the server draft and citizen confirmation steps separate. When geography is missing or unresolved, the backend retains the case for human review. PIN, ward, panchayat and village mappings are informational.

The selector reads the existing public `/geography/...` endpoints at the configured API base. When `NATIONAL_DB_PATH` is unset, the backend generates a small synthetic Nanded demo snapshot locally; an explicit operator override remains supported. The demo is not official or nationwide coverage. A missing or invalid explicit override yields a retryable 503. Registration can proceed with residence skipped. There is no client geography dataset or operational authorization derived from a displayed name.

## Account dependencies

Login, citizen registration, session listing/revocation, password change, logout and single-use code recovery use `/api/auth/...`. Staff provisioning requires a bootstrapped regional administrator and a validated delegated jurisdiction. Bootstrap remains an operator procedure documented in the API contract. Staff recovery requires a saved code and explicit approval by the provisioning administrator. The current backend provides no email/SMS recovery or session refresh endpoint. The session list supplies timestamps and opaque IDs, with no device names or current-session marker.

The existing officer workspace consumes the same tab-scoped bearer storage. Account security is reachable at `/account/security` and from the sign-in, admin and auditor screens.

## Browser verification

Start the existing synthetic FastAPI fixture using `python frontend/e2e/officer-v4/serve_fixture.py`. Build and serve the frontend at `http://127.0.0.1:3000` with `NEXT_PUBLIC_NIVARAN_API_BASE=http://127.0.0.1:8124`. Set `PHASE1_FIXTURE` to the printed fixture input path and `E2E_BASE_URL` to `http://127.0.0.1:3000`. From `frontend`, run `npx playwright test e2e/phase1-account-geography.spec.ts --project chromium`. The fixture verifies integration with existing backend routes. The approved V2 snapshot is required to verify nationwide data coverage.
