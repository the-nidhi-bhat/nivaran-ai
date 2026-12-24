import {randomBytes} from 'node:crypto';
import {readFileSync} from 'node:fs';
import {expect, test, type APIRequestContext, type Page} from '@playwright/test';

const fixturePath = process.env.PHASE1_FIXTURE;
const fixture = fixturePath ? JSON.parse(readFileSync(fixturePath, 'utf8')) as {
  admin: string; citizen: string; officer: string; password: string; evidenceCase: string;
  outsideCase: string; closedCase: string; disputedCase: string; protectedCase: string; protectedOfficer: string;
} : undefined;
const api = process.env.ADMIN_E2E_API || 'http://127.0.0.1:8124';

test.skip(!fixture, 'Use an isolated FastAPI fixture and set PHASE1_FIXTURE.');
test.use({trace: 'off', screenshot: 'off', video: 'off', actionTimeout: 12000});

const suffix = () => randomBytes(6).toString('hex');

async function apiLogin(request: APIRequestContext, username: string, password: string) {
  const response = await request.post(api + '/api/auth/login', {data: {identifier: username, password}});
  expect(response.status()).toBe(200);
  return {Authorization: 'Bearer ' + (await response.json()).access_token};
}

async function login(page: Page, username: string, password: string, path: string) {
  await page.goto('/login');
  await page.getByLabel('Username or email').fill(username);
  await page.getByLabel('Password', {exact: true}).fill(password);
  await page.getByRole('button', {name: 'Sign in', exact: true}).click();
  await expect(page).toHaveURL(path);
}

async function go(page: Page, name: string) {
  const nav = page.getByRole('navigation', {name: 'Auditor navigation'});
  const menu = nav.getByRole('button', {name: 'Menu', exact: true});
  if (await menu.isVisible() && (await menu.getAttribute('aria-expanded')) !== 'true') await menu.press('Enter');
  await nav.getByRole('button', {name, exact: true}).click();
  await expect(page.getByRole('heading', {name: name === 'Auditor Dashboard' ? 'Auditor workspace' : name, exact: true, level: 1})).toBeVisible();
  await expect(page.locator('.v4-skeleton:visible')).toHaveCount(0);
  await expect(page.getByText('Loading results.',{exact:true})).toHaveCount(0);
  await page.waitForLoadState('networkidle');
  await page.screenshot({path:test.info().outputPath('section-'+name.replace(/[^a-z0-9]+/gi,'-')+'.png'),fullPage:true});

}

async function inspect(page: Page, id: string) {
  const form = page.locator('#auditor-main > form');
  await form.getByLabel('Grievance ID', {exact: true}).fill(id);
  await form.getByRole('button', {name: 'Inspect grievance', exact: true}).click();
}

test('citizen and officer sessions are rejected by the auditor portal and its API', async ({page}) => {
  for (const [username, path] of [[fixture!.citizen, '/citizen/dashboard'], [fixture!.officer, '/officer']]) {
    await login(page, username, fixture!.password, path);
    await page.goto('/auditor');
    await expect(page.getByText('You do not have access to this portal.')).toBeVisible();
    await expect(page.getByRole('navigation', {name: 'Auditor navigation'})).toHaveCount(0);
    const token = await page.evaluate(() => sessionStorage.getItem('nivaran_access_token'));
    const response = await page.request.get(api + '/api/auditor/audit', {headers: {Authorization: 'Bearer ' + token}});
    expect(response.status()).toBe(403);
  }
});

test('auditor uses scoped read-only records and verifies current work only', async ({page, request}) => {
  test.setTimeout(120000);
  const seed = fixture!;
  const admin = await apiLogin(request, seed.admin, seed.password);
  const citizen = await apiLogin(request, seed.citizen, seed.password);
  const reviewer = await apiLogin(request, seed.protectedOfficer, seed.password);
  const authorizedReview = await request.post(api + '/api/officer/grievances/' + seed.protectedCase + '/review', {
    headers: reviewer, data: {decision: 'approve', reviewer: 'Synthetic reviewer', reason: 'Delegated review authorizes synthetic case routing.'},
  });
  expect(authorizedReview.status()).toBe(200);
  const protectedOrder = (await authorizedReview.json()).work_order_id;
  expect((await request.post(api + '/api/officer/work-orders/' + protectedOrder + '/evidence', {
    headers: reviewer, data: {idempotency_key: 'audit-protected-' + suffix(), evidence_type: 'text', caption: 'Synthetic protected evidence metadata.'},
  })).status()).toBe(201);
  expect((await request.post(api + '/api/officer/work-orders/' + protectedOrder + '/complete', {
    headers: reviewer, data: {completion_note: 'Synthetic protected completion assertion for the audit fixture.'},
  })).status()).toBe(200);
  const protectedFeedback = await request.post(api + '/api/grievances/' + seed.protectedCase + '/feedback', {
    headers: citizen, data: {resolution: 'resolved', work_order_id: protectedOrder},
  });
  expect((await protectedFeedback.json()).status).toBe('HUMAN_REVIEW');
  const protectedClosure = await request.post(api + '/api/officer/grievances/' + seed.protectedCase + '/approve-verified-resolution', {
    headers: reviewer, data: {work_order_id: protectedOrder, reason: 'Auditor fixture records a separately authorized protected closure.'},
  });
  expect(protectedClosure.status()).toBe(200);
  const username = 'auditor-qa-' + suffix();
  const password = randomBytes(22).toString('hex');
  const created = await request.post(api + '/api/auth/staff', {headers: admin, data: {
    role: 'auditor', username, email: username + '@example.test', password, authorized_district_code: 'D001',
  }});
  expect(created.status()).toBe(201);
  const auditorId = (await created.json()).user.user_id;
  const privateEvidence = await request.post(api + '/api/private-evidence/cases/' + seed.evidenceCase, {
    headers: citizen, multipart: {file: {name: 'audit-demo.pdf', mimeType: 'application/pdf',
      buffer: Buffer.from('%PDF-1.4\n1 0 obj\n<<>>\nendobj\n%%EOF')}},
  });
  expect(privateEvidence.status()).toBe(201);
  const privateRef = await privateEvidence.json();
  const publicMetadata = await request.post(api + '/api/grievances/' + seed.evidenceCase + '/evidence', {
    headers: citizen, data: {idempotency_key: 'audit-meta-' + suffix(), evidence_type: 'text', caption: 'Synthetic evidence metadata for isolated browser verification.'},
  });
  expect(publicMetadata.status()).toBe(201);
  const evidenceRef = (await publicMetadata.json()).evidence_id;

  const incident = 'INC-AUDIT-' + suffix();
  expect((await request.post(api + '/api/incident-groups', {headers: admin, data: {incident_id: incident, rationale: 'Manual audit fixture coordination.'}})).status()).toBe(201);
  expect((await request.post(api + '/api/incident-members', {headers: admin, data: {incident_id: incident, grievance_id: seed.evidenceCase}})).status()).toBe(201);

  await page.setViewportSize({width: 1440, height: 1000});
  await page.route('**/api/auditor/audit?*',r=>r.abort());
  await login(page, username, password, '/auditor');
  const retryAudit=page.getByRole('button',{name:'Retry',exact:true});
  await expect(retryAudit).toBeVisible();
  await page.unroute('**/api/auditor/audit?*');
  const restoredAudit=page.waitForResponse(r=>r.url().includes('/api/auditor/audit?')&&r.ok());
  await retryAudit.click();
  await restoredAudit;
  await expect(retryAudit).toHaveCount(0);
  await expect(page.getByRole('heading', {name: 'Auditor workspace'})).toBeVisible();
  await expect(page.getByText('Read-only access', {exact: true})).toBeVisible();
  const token = await page.evaluate(() => sessionStorage.getItem('nivaran_access_token'));
  const headers = {Authorization: 'Bearer ' + token};
  const summary = await (await request.get(api + '/api/auditor/dashboard', {headers})).json();
  await expect(page.locator('.admin-metric').filter({hasText: 'Accessible grievances'}).locator('strong')).toHaveText(String(summary.case_count));
  await expect(page.locator('.admin-metric').filter({hasText: 'Completion assertions'}).locator('strong')).toHaveText(/^\d+$/);
  await page.screenshot({path: test.info().outputPath('auditor-desktop.png'), fullPage: true});
  await page.setViewportSize({width: 390, height: 844});
  await page.screenshot({path: test.info().outputPath('auditor-mobile.png'), fullPage: true});
  await page.setViewportSize({width: 1440, height: 1000});

  const scoped = await request.get(api + '/api/auditor/audit?grievance_id=' + seed.outsideCase, {headers});
  expect(scoped.status()).toBe(404);
  expect((await request.get(api + '/api/trust/cases/' + seed.outsideCase, {headers})).status()).toBe(403);
  expect((await request.get(api + '/api/officer/grievances/' + seed.evidenceCase + '/workbench', {headers})).status()).toBe(403);
  expect((await request.get(api + `/api/private-evidence/${privateRef.evidence_id}/versions/${privateRef.version}?download=true`, {headers})).status()).toBe(403);
  const safeQueue = await (await request.get(api + '/api/officer/queue?search=' + seed.evidenceCase, {headers})).json();
  const order = safeQueue.work_orders[0].work_order_id;
  const mutations = [
    ['POST', '/api/admin/grievances/' + seed.evidenceCase + '/assignment', {reason: 'Synthetic denied assignment.', assignee_user_id: auditorId}],
    ['POST', '/api/officer/grievances/' + seed.evidenceCase + '/review', {decision: 'approve', reviewer: 'Synthetic auditor', reason: 'Synthetic denied decision.'}],
    ['POST', '/api/officer/work-orders/' + order + '/complete', {completion_note: 'Synthetic denied completion assertion.'}],
    ['POST', '/api/grievances/' + seed.evidenceCase + '/feedback', {fixed: true, work_order_id: order}],
    ['POST', '/api/admin/categories/C003/policy-versions', {district_code: 'D001', sla_days: 15, reason: 'Synthetic denied policy mutation.'}],
    ['PATCH', '/api/admin/staff/' + auditorId, {is_active: false, reason: 'Synthetic denied account mutation.'}],
    ['POST', '/api/incident-members', {incident_id: incident, grievance_id: seed.closedCase}],
    ['POST', '/api/officer/sla/scan', {}],
  ] as const;
  for (const [method, path, data] of mutations) {
    expect((await request.fetch(api + path, {method, headers, data})).status(), path).toBe(403);
  }
  expect((await request.delete(api + '/api/auditor/audit', {headers})).status()).toBe(405);

  await go(page, 'Grievance Oversight');
  const register = page.getByRole('region', {name: 'Authorized grievance register'}).filter({has: page.getByRole('searchbox', {name: 'Grievance ID'})});
  await register.getByRole('searchbox', {name: 'Grievance ID'}).fill(seed.outsideCase);
  await register.getByRole('button', {name: 'Apply filters'}).click();
  await expect(register.getByText('No records found.')).toBeVisible();
  await register.getByRole('searchbox', {name: 'Grievance ID'}).fill(seed.protectedCase);
  await register.getByRole('button', {name: 'Apply filters'}).click();
  await expect(register.getByRole('row').filter({hasText: seed.protectedCase})).toContainText('Withheld');
  await go(page, 'Audit Explorer');
  await page.getByLabel('Grievance ID', {exact: true}).fill(seed.closedCase);
  await page.getByLabel('Exact action code').fill('AUTO_CLOSE');
  await page.getByRole('button', {name: 'Apply filters'}).click();
  const auditTable = page.getByRole('table', {name: 'Audit Explorer'});
  await expect(auditTable.getByRole('button', {name: seed.closedCase, exact: true})).toBeVisible();
  await auditTable.locator('summary').click();
  await expect(auditTable.getByText('PROOFLOCK_PASSED', {exact: true})).toBeVisible();
  await auditTable.getByRole('button', {name: seed.closedCase, exact: true}).click();
  await expect(page.getByRole('heading', {name: seed.closedCase, exact: true})).toBeVisible();

  await go(page, 'Trust Trail');
  await expect(page.getByText('Local chain verified', {exact: true})).toBeVisible();
  const caseLedger = await (await request.get(api + '/api/trust/cases/' + seed.closedCase, {headers})).json();
  expect(caseLedger.head).toMatch(/^[a-f0-9]{64}$/);
  await expect(page.locator('code').filter({hasText: caseLedger.head})).toBeVisible();
  await expect(page.getByRole('table', {name: 'Recorded reasons and outcomes'})).toBeVisible();
  await go(page, 'Policy Decision Certificates');
  const certificate=page.getByRole('region', {name: 'Policy Decision Certificate'});
  await expect(certificate).toContainText('PROOFLOCK_PASSED');
  const decision=page.getByRole('combobox',{name:'Select a recorded decision',exact:true});
  const originalDecision=await decision.inputValue();
  const alternative=await decision.locator('option').evaluateAll(opts=>opts.find(o=>!(o as HTMLOptionElement).selected)?.getAttribute('value'));
  expect(alternative).toBeTruthy();
  await decision.selectOption(alternative!);
  await expect(decision).toHaveValue(alternative!);
  await decision.selectOption(originalDecision);
  await expect(certificate).toContainText('PROOFLOCK_PASSED');
  await expect(page.getByText(/provides no external notarization/)).toBeVisible();

  await go(page, 'ProofLock Verification');
  const proof = page.getByRole('region', {name: 'Current ProofLock verification'});
  await expect(proof.getByText('Citizen-verified resolution', {exact: true})).toBeVisible();
  await page.screenshot({path: test.info().outputPath('auditor-prooflock-desktop.png'), fullPage: true});
  await page.route('**/api/notifications?channel=citizen_portal', async route => {
    const received = await route.fetch();
    const payload = await received.json();
    await route.fulfill({response: received, json: {...payload, notifications: payload.notifications.filter(
      (item: {grievance_id: string; event_key: string}) => item.grievance_id !== seed.closedCase || item.event_key !== 'resolution-citizen-confirmed')}});
  });
  await go(page, 'Trust Trail');
  await go(page, 'ProofLock Verification');
  await expect(proof.getByText('Verification evidence unavailable', {exact: true})).toBeVisible();
  await page.unroute('**/api/notifications?channel=citizen_portal');
  await inspect(page, seed.disputedCase);
  await expect(proof.getByText('Citizen reported disputed or partial resolution', {exact: true})).toBeVisible();
  const corrective = await request.post(api + '/api/officer/grievances/' + seed.disputedCase + '/corrective-actions', {
    headers: admin, data: {idempotency_key: 'audit-corrective-' + suffix(), action: 'Inspect the affected service and repair the reported failure.'},
  });
  expect(corrective.status()).toBe(201);
  await go(page, 'System Health');
  await expect(page.getByRole('table', {name: 'System Health'})).toContainText('Database integrity');
  await go(page, 'ProofLock Verification');
  await expect(proof.getByText('Current work is unverified', {exact: true})).toBeVisible();

  await inspect(page, seed.protectedCase);
  await expect(proof.getByText('Protected verification linkage withheld', {exact: true})).toBeVisible();
  await expect(proof.getByText(/separately authorized protected closure decision is recorded/)).toBeVisible();
  await expect(proof).not.toContainText(protectedOrder);
  await go(page, 'Human Review Decisions');
  await expect(page.getByRole('table', {name: 'Human Review Decisions'})).toContainText(seed.protectedCase);
  await go(page, 'Grievance Oversight');
  await expect(page.getByRole('region', {name: seed.protectedCase})).toContainText('Withheld');
  await expect(page.locator('#auditor-main')).not.toContainText('only-owner@example.test');
  await expect(page.locator('#auditor-main')).not.toContainText('Protected synthetic locality');
  await go(page, 'Evidence Integrity');
  await expect(page.getByText('Evidence references are withheld for protected cases.')).toBeVisible();
  await inspect(page, seed.evidenceCase);
  await expect(page.getByRole('table', {name: 'Recorded evidence references'})).toContainText(evidenceRef);
  await expect(page.locator('#auditor-main')).not.toContainText(privateRef.evidence_id);
  await expect(page.getByRole('link', {name: /Download/})).toHaveCount(0);

  await go(page, 'Incident Evidence');
  await page.getByLabel('Incident ID', {exact: true}).fill(incident);
  await page.getByRole('button', {name: 'Open incident', exact: true}).click();
  const incidentCard = page.getByRole('region', {name: incident});
  await expect(incidentCard).toContainText(seed.evidenceCase);
  await expect(incidentCard).toContainText('Manual audit fixture coordination.');
  await expect(page.getByRole('button', {name: /Create incident|Link grievance|Split member|Update incident status/})).toHaveCount(0);
  await go(page, 'SLA and Escalation Audit');
  await page.getByRole('combobox', {name: 'Simulated clock', exact: true}).selectOption('5');
  await expect(page.getByText('Simulated results', {exact: true})).toBeVisible();
  await expect(page.getByRole('button', {name: 'Persist SLA escalations'})).toHaveCount(0);

  for (const width of [320, 390, 768, 1440]) {
    await page.setViewportSize({width, height: 900});
    await go(page, 'Auditor Dashboard');
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(width);
  }
  await page.setViewportSize({width: 390, height: 844});
  const language = page.locator('.admin-utility select');
  for (const [locale, title] of [['hi', 'लेखा परीक्षा कार्यक्षेत्र'], ['mr', 'लेखापरीक्षण कार्यक्षेत्र'], ['en', 'Auditor workspace']]) {
    await language.selectOption(locale);
    await expect(page.getByRole('heading', {name: title, level: 1, exact: true})).toBeVisible();
    if (locale === 'mr') await page.screenshot({path: test.info().outputPath('auditor-marathi-mobile.png'), fullPage: true});
  }
  await page.getByRole('button', {name: 'Sign out', exact: true}).click();
  await expect(page).toHaveURL('/login');
  expect((await request.get(api + '/api/auth/me', {headers})).status()).toBe(401);

  await login(page, username, password, '/auditor');
  await expect(page.getByRole('heading', {name: 'Auditor workspace'})).toBeVisible();
  await page.evaluate(() => sessionStorage.setItem('nivaran_access_token_expiry', String(Date.now() - 1000)));
  await expect(page.getByText('Your session is no longer active. Sign in again.')).toBeVisible();
  await expect(page.getByRole('navigation', {name: 'Auditor navigation'})).toHaveCount(0);
});
