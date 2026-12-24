const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {chromium, expect} = require('@playwright/test');
const fixturePath = process.argv[2];
assert.ok(fixturePath, 'Pass the browser-input.json path printed by serve_fixture.py');
const out = path.join(path.dirname(fixturePath), 'screenshots');
fs.mkdirSync(out, {recursive: true});
const fixture = JSON.parse(fs.readFileSync(fixturePath, 'utf8'));
const base = process.env.E2E_BASE_URL || 'http://127.0.0.1:3000';
const api = 'http://127.0.0.1:8124';
const sidebar = page => page.locator('.command-sidebar nav');
const results = page => page.locator('.command-pagination [role=status]');
const priorities = page => page.locator('.command-priorities');
const evidence = 'Synthetic site inspection recorded for the leaking valve.';

async function login(page, identifier, destination) {
  await page.goto(base + '/login');
  await page.getByLabel('Username or email').fill(identifier);
  await page.getByLabel('Password', {exact: true}).fill(fixture.password);
  const loginResponse = page.waitForResponse(response => response.url().endsWith('/api/auth/login') && response.request().method() === 'POST');
  await page.getByRole('button', {name: 'Sign in', exact: true}).click();
  assert.equal((await loginResponse).status(), 200, 'Real login succeeded');
  await page.waitForURL('**' + destination);
}
async function capture(page, name) {
  await page.evaluate(() => document.fonts.ready);
  await page.screenshot({path: path.join(out, name), fullPage: true, animations: 'disabled'});
}
async function choose(page, button) {
  await page.getByRole('button', {name: button, exact: true}).click();
}
async function openCase(page) {
  await choose(page, 'View case ' + fixture.evidenceCase);
  const preview = page.locator('.command-preview-panel');
  await expect(preview).toContainText(evidence, {timeout: 15000});
  await expect(preview.locator('img')).toHaveCount(0);
}
async function widthCheck(page, width) {
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth);
  assert.equal(overflow, false, 'No page overflow at ' + width);
}

async function apiCall(token, route, body, expected = 200) {
  const response = await fetch(api + route, {
    method: body === undefined ? 'GET' : 'POST',
    headers: {'Content-Type': 'application/json', ...(token ? {Authorization: 'Bearer ' + token} : {})},
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  assert.equal(response.status, expected, route);
  return response.json();
}

async function operations(browser, desktop, bearer) {
  const workbench = id => '/api/officer/grievances/' + id + '/workbench';
  const pick = (page, id) => page.getByRole('combobox', {name: 'Select grievance'}).selectOption(id);
  const section = (page, name) => sidebar(page).getByRole('link', {name, exact: true}).click();
  const acknowledged = page => expect(page.getByText('Action acknowledged by server.')).toBeVisible();
  const record = async (page, field, value, action) => {
    await page.getByLabel(field, {exact: true}).fill(value);
    await choose(page, action);
  };
  await expect(desktop.locator('section[aria-labelledby="operational-grievance"]')).toContainText(fixture.evidenceCase);
  await expect(desktop.getByText('AI advisory has no workflow authority.')).toBeVisible();
  await capture(desktop, 'case-workbench.png');
  await desktop.locator('section[aria-labelledby="operational-grievance"]').getByRole('button',{name:'Policy Decision Certificate'}).click();
  await expect(desktop.locator('section[aria-labelledby="policy-certificate-record"]')).toContainText('Policy version',{timeout:20000});
  await expect(desktop.locator('section[aria-labelledby="policy-certificate-record"]')).toContainText(fixture.evidenceCase);
  await capture(desktop, 'policy-certificate.png');
  await apiCall(bearer, workbench(fixture.protectedCase), undefined, 403);
  await apiCall(bearer, '/api/trust/cases/' + fixture.outsideCase, undefined, 403);

  await section(desktop, 'ProofLock 2.0');
  const outage='**/api/officer/grievances/*/workbench';
  await desktop.route(outage,r=>r.abort());
  await pick(desktop, fixture.closedCase);
  const previewRetry=desktop.locator('.command-preview-panel').getByRole('button',{name:'Retry'});
  await expect(previewRetry).toBeVisible({timeout:15000});
  await desktop.unroute(outage);
  await previewRetry.click();
  await expect(desktop.locator('section[aria-labelledby="prooflock-status"]')).toContainText('Citizen-verified resolution');
  await capture(desktop, 'prooflock.png');
  await desktop.route(outage,r=>r.abort());
  await pick(desktop, fixture.disputedCase);
  const detailRetry=desktop.locator('.operational-workspace').getByRole('button',{name:'Retry'}).first();
  await expect(detailRetry).toBeVisible({timeout:15000});
  await desktop.unroute(outage);
  await detailRetry.click();
  await expect(desktop.locator('section[aria-labelledby="prooflock-status"]')).toContainText('Disputed resolution');
  await expect(desktop.getByRole('button', {name: 'Record completion assertion'})).toHaveCount(0);
  await desktop.locator('section[aria-labelledby="prooflock-status"]').getByRole('button',{name:'Human review'}).click();
  for (const [choice, event] of [['reject', 'REVIEW_REJECTED'], ['escalate', 'REVIEW_ESCALATED'], ['approve', 'REVIEW_APPROVED']]) {
    await desktop.getByRole('combobox', {name: 'Human decision', exact: true}).selectOption(choice);
    await expect(desktop.getByRole('button', {name: 'Record human decision'})).toBeDisabled();
    await record(desktop, 'Reason', 'Synthetic review decision with an operational reason.', 'Record human decision');
    await acknowledged(desktop);
    await expect(desktop.locator('section[aria-labelledby="operational-policy"]')).toContainText(event.replaceAll('_', ' '));
  }
  const reviewed = await apiCall(bearer, workbench(fixture.disputedCase));
  assert.equal(reviewed.status, 'ASSIGNED');
  assert.equal(reviewed.review_status.open_dispute, false);
  assert.equal(reviewed.work_orders.length, 2);
  await section(desktop, 'Work Orders');
  await expect(desktop.getByText('Corrective work order', {exact: true})).toBeVisible();
  const orderButtons=desktop.getByRole('list',{name:'Select work order'}).getByRole('button');
  await expect(orderButtons).toHaveCount(2);
  await orderButtons.nth(1).click();
  await expect(orderButtons.nth(1)).toHaveAttribute('aria-pressed','true');
  await orderButtons.first().click();
  await expect(orderButtons.first()).toHaveAttribute('aria-pressed','true');
  await choose(desktop, 'Claim work order');
  await acknowledged(desktop);
  await expect(desktop.getByRole('button', {name: 'Claim work order', exact: true})).toHaveCount(0);
  await record(desktop, 'Evidence caption', 'Synthetic corrective site evidence after replacement.', 'Record evidence metadata');
  await acknowledged(desktop);
  await expect(desktop.getByText('Synthetic corrective site evidence after replacement.', {exact: true}).first()).toBeVisible();
  await capture(desktop, 'work-orders.png');
  await record(desktop, 'Completion note', 'Synthetic corrective work was completed and tested.', 'Record completion assertion');
  await acknowledged(desktop);
  await section(desktop, 'ProofLock 2.0');
  await expect(desktop.locator('section[aria-labelledby="prooflock-status"]')).toContainText('Awaiting citizen verification');
  const citizen = await apiCall(null, '/api/auth/login', {identifier: fixture.citizen, password: fixture.password});
  assert.equal((await apiCall(citizen.access_token, '/api/grievances/' + fixture.disputedCase + '/feedback', {resolution: 'resolved'})).status, 'CLOSED');
  await choose(desktop, 'Refresh workspace');
  await pick(desktop, fixture.disputedCase);
  await expect(desktop.locator('section[aria-labelledby="prooflock-status"]')).toContainText('Citizen-verified resolution');

  await section(desktop, 'Work Orders');
  await pick(desktop, fixture.evidenceCase);
  await record(desktop, 'Completion note', 'Synthetic first completion submitted for citizen review.', 'Record completion assertion');
  await acknowledged(desktop);
  const partial = await apiCall(citizen.access_token, '/api/grievances/' + fixture.evidenceCase + '/feedback', {resolution: 'partial'});
  assert.equal(partial.status, 'PARTIALLY_RESOLVED');
  await choose(desktop, 'Refresh workspace');
  await section(desktop, 'ProofLock 2.0');
  await pick(desktop, fixture.evidenceCase);
  await record(desktop, 'Corrective instructions', 'Recheck the synthetic case after the partial citizen verdict.', 'Open corrective action');
  await acknowledged(desktop);
  const correction = await apiCall(bearer, workbench(fixture.evidenceCase));
  assert.equal(correction.grievance_id, fixture.evidenceCase);
  assert.equal(correction.status, 'ASSIGNED');
  assert.equal(correction.work_orders.length, 2);

  const reviewer = await browser.newPage({viewport: {width: 1672, height: 941}});
  try {
    await login(reviewer, fixture.protectedOfficer, '/officer');
    await section(reviewer, 'Human review');
    await pick(reviewer, fixture.protectedCase);
    await expect(reviewer.locator('section[aria-labelledby="operational-grievance"]')).toContainText('Protected details are withheld.');
    await expect(reviewer.getByText(/only-owner@example.test|Protected synthetic locality/)).toHaveCount(0);
    await expect(reviewer.getByText('Automatic closure is restricted.')).toBeVisible();
    await capture(reviewer, 'human-review.png');
    await record(reviewer, 'Reason', 'Synthetic delegated review authorizes routing only.', 'Record human decision');
    await acknowledged(reviewer);
    await section(reviewer, 'Work Orders');
    await record(reviewer, 'Completion note', 'Synthetic protected work completion assertion.', 'Record completion assertion');
    await expect(reviewer.getByRole('alert').filter({hasText: 'Required evidence is missing'})).toBeVisible();
    await record(reviewer, 'Evidence caption', 'Synthetic protected completion evidence.', 'Record evidence metadata');
    await acknowledged(reviewer);
    await record(reviewer, 'Completion note', 'Synthetic protected work completion assertion.', 'Record completion assertion');
    await acknowledged(reviewer);
    await section(reviewer, 'ProofLock 2.0');
    await expect(reviewer.locator('section[aria-labelledby="prooflock-status"]')).toContainText('Awaiting citizen verification');
    await expect(reviewer.getByRole('button', {name: 'Approve protected closure'})).toHaveCount(0);
    const feedback = await apiCall(citizen.access_token, '/api/grievances/' + fixture.protectedCase + '/feedback', {resolution: 'resolved'});
    assert.equal(feedback.status, 'HUMAN_REVIEW');
    await choose(reviewer, 'Refresh workspace');
    await pick(reviewer, fixture.protectedCase);
    await record(reviewer, 'Reason', 'Verified the current citizen confirmation and required protected review.', 'Approve protected closure');
    await acknowledged(reviewer);
    await expect(reviewer.locator('section[aria-labelledby="prooflock-status"]')).toContainText('Citizen-verified resolution');
  } finally {
    await reviewer.close();
  }
  console.log('PASS officer workflow: certificates, protected review, corrective order, claim, evidence conflicts, completion and citizen verification.');
}

async function intelligence(browser, desktop, bearer) {
  const section = (page, name) => sidebar(page).getByRole('link', {name, exact: true}).click();
  const citizen = await apiCall(null, '/api/auth/login', {identifier: fixture.citizen, password: fixture.password});
  async function confirm(description) {
    const item = await apiCall(citizen.access_token, '/api/grievances', {
      description, category_id: 'C003', broad_location: 'Nanded', district_code: 'D001',
      subdistrict_code: 'S001', locality_code: 'L001',
    }, 201);
    await apiCall(citizen.access_token, '/api/grievances/' + item.grievance_id + '/confirm', {citizen_token: item.citizen_token});
    return item.grievance_id;
  }
  const first = await confirm('A roadside water pipe appears damaged near Shivaji Nagar and water is flowing onto the road.');
  const second = await confirm('Water leaks onto the roadside from a damaged pipe near Shivaji Nagar.');
  const memory = await apiCall(bearer, '/api/officer/case-memory/' + first);
  assert.ok(memory.supporting_cases.length > 0, 'The real corpus returns historical evidence');
  assert.ok(memory.supporting_cases.every(row => !row.description && !row.resolution_text));
  await apiCall(bearer, '/api/officer/case-memory/' + fixture.outsideCase, undefined, 403);
  await apiCall(bearer, '/api/officer/case-memory/' + fixture.protectedCase, undefined, 403);
  await choose(desktop, 'Refresh workspace');
  await section(desktop, 'Case memory');
  await desktop.getByRole('combobox', {name: 'Select grievance'}).selectOption(first);
  await expect(desktop.locator('#memory')).toContainText(memory.is_semantic_rag ? 'Semantic retrieval' : 'Lexical fallback (BM25)');
  await expect(desktop.locator('#memory')).toContainText(memory.supporting_cases[0].historical_grievance_id);
  if (!memory.is_semantic_rag) await expect(desktop.locator('#memory')).not.toContainText('Semantic cosine');
  await capture(desktop, 'case-memory.png');

  await section(desktop, 'RootCause Radar');
  const radar = await apiCall(bearer, '/api/officer/insights');
  await expect(desktop.locator('#radar')).toContainText(radar.incident_analysis.analysis_mode);
  await capture(desktop, 'rootcause-radar.png');
  const evidence = desktop.locator('#incident-evidence');
  await evidence.locator('summary').click();
  await evidence.getByLabel('Grouping rationale', {exact: true}).fill('Synthetic follow-up groups two water-service reports while preserving both cases.');
  await evidence.getByRole('button', {name: 'Create incident', exact: true}).click();
  await expect(evidence.getByText('Recorded incident', {exact: true})).toBeVisible();
  const incidentId = await evidence.getByLabel('Incident ID', {exact: true}).inputValue();
  for (const id of [first, second]) {
    await evidence.getByRole('combobox', {name: 'Select grievance'}).selectOption(id);
    await evidence.getByRole('button', {name: 'Link grievance', exact: true}).click();
    await expect(evidence.getByRole('button', {name: 'Split member · ' + id, exact: true})).toBeVisible();
  }
  const incidentPath = '/api/incident-groups/' + incidentId;
  const linked = await apiCall(bearer, incidentPath);
  assert.deepEqual(linked.members.map(row => row.grievance_id).sort(), [first, second].sort());
  assert.ok(linked.members.every(row => row.status === 'ASSIGNED'));
  await capture(desktop, 'incident-evidence.png');
  await apiCall(bearer, '/api/incident-members', {incident_id: incidentId, grievance_id: fixture.outsideCase}, 403);
  await apiCall(bearer, incidentPath + '/status', {status: 'RESOLVED', reason: 'Synthetic invalid attempt while reports are still assigned.'}, 409);
  await evidence.getByRole('button', {name: 'Split member · ' + second, exact: true}).click();
  await expect(evidence.getByRole('button', {name: 'Split member · ' + second, exact: true})).toHaveCount(0);
  await evidence.getByLabel('Reason', {exact: true}).fill('Synthetic follow-up ended for the coordination group.');
  await evidence.getByRole('button', {name: 'Update incident status', exact: true}).click();
  await expect(evidence.getByText('DISMISSED', {exact: true})).toBeVisible();
  for (const id of [first, second]) {
    const record = await apiCall(bearer, '/api/officer/grievances/' + id + '/workbench');
    assert.equal(record.grievance_id, id);
    assert.equal(record.status, 'ASSIGNED');
  }

  await section(desktop, 'SLA Rescue');
  await expect(desktop.locator('#sla')).toContainText('Deterministic historical baseline');
  await expect(desktop.locator('#sla')).toContainText('Hours overdue');
  await expect(desktop.getByRole('button', {name: 'Persist SLA escalations'})).toHaveCount(0);
  await capture(desktop, 'sla-rescue.png');
  const realAlert = radar.sla_alerts.find(item => item.grievance_id === fixture.evidenceCase);
  const simulated = await apiCall(bearer, '/api/officer/insights?simulate_days_ahead=4');
  assert.equal(simulated.simulated_clock, true);
  const simulatedAlert = simulated.sla_alerts.find(item => item.grievance_id === realAlert.grievance_id);
  assert.ok(Math.abs(realAlert.hours_remaining - simulatedAlert.hours_remaining - 96) < 0.2);
  await desktop.locator('#sim-clock').selectOption('4');
  await expect(desktop.getByText('Simulated alerts are read-only and do not change the dashboard or queue.')).toBeVisible();
  await desktop.locator('#sim-clock').selectOption('0');
  await expect(desktop.locator('#sla').getByText('Simulated results', {exact: true})).toHaveCount(0);

  const admin = await browser.newPage({viewport: {width: 1672, height: 941}});
  try {
    await login(admin, fixture.admin, '/admin');
    await admin.goto(base + '/officer#sla');
    await expect(admin.locator('#sla')).toBeVisible();
    await choose(admin, 'Persist SLA escalations');
    await expect(admin.getByRole('status').filter({hasText: 'Escalation scan'})).toBeVisible();
    const before = await apiCall(bearer, '/api/notifications?channel=sla_rescue');
    const repeatScan = admin.waitForResponse(response => response.url().includes('/api/officer/sla/scan') && response.request().method() === 'POST');
    await choose(admin, 'Persist SLA escalations');
    const repeatResponse = await repeatScan;
    assert.equal(repeatResponse.status(), 200);
    assert.equal((await repeatResponse.json()).persisted_count, 0);
    const after = await apiCall(bearer, '/api/notifications?channel=sla_rescue');
    assert.equal(after.notifications.length, before.notifications.length);
  } finally {
    await admin.close();
  }

  await section(desktop, 'Trust Trail');
  await desktop.getByRole('combobox', {name: 'Select grievance'}).selectOption(fixture.disputedCase);
  const trail = await apiCall(bearer, '/api/trust/cases/' + fixture.disputedCase);
  assert.equal(trail.chain_valid, true);
  await expect(desktop.locator('#trust-trail')).toContainText(trail.events[0].event_id);
  await expect(desktop.locator('#trust-trail')).toContainText('Citizen-verified resolution');
  await capture(desktop, 'trust-trail.png');

  await choose(desktop, 'Refresh workspace');
  await desktop.locator('.command-notification').click();
  await expect(desktop.locator('#notifications')).toContainText('Officer notification records');
  const feed = await apiCall(bearer, '/api/notifications');
  const pending = feed.notifications.find(item => item.state === 'PENDING');
  assert.ok(pending);
  const previous = Number(await desktop.locator('.command-notification b').textContent());
  await desktop.getByRole('button', {name: 'Acknowledge · ' + pending.notification_id, exact: true}).click();
  await expect(desktop.locator('#notifications')).toContainText('Action acknowledged by server.');
  await expect(desktop.locator('.command-notification b')).toHaveText(String(previous - 1));
  const record = await apiCall(bearer, '/api/notifications?state=ACKNOWLEDGED');
  assert.ok(record.notifications.some(item => item.notification_id === pending.notification_id));
  await capture(desktop, 'notifications.png');
  for (const width of [320, 390, 768]) {
    await desktop.setViewportSize({width, height: 844});
    for (const id of ['memory', 'radar', 'incident-evidence', 'sla', 'trust-trail', 'notifications']) {
      await desktop.goto(base + '/officer#' + id);
      await expect(desktop.locator('#' + id).first()).toBeVisible();
      await widthCheck(desktop, width);
    }
    await desktop.locator('.command-utility select').selectOption('hi');
    await expect(desktop.getByRole('heading', {name: 'अधिकारी सूचना रिकॉर्ड'})).toBeVisible();
    await desktop.locator('.command-utility select').selectOption('mr');
    await expect(desktop.getByRole('heading', {name: 'अधिकारी सूचना नोंदी'})).toBeVisible();
    await desktop.locator('.command-utility select').selectOption('en');
  }
  await desktop.setViewportSize({width: 1672, height: 941});
  console.log('PASS intelligence: real retrieval and mode, incident identity and scope, real and simulated SLA, idempotent escalation, trust ledger and notification acknowledgement.');
}

(async () => {
  const browser = await chromium.launch({headless: true});
  const pageErrors = [];
  try {
    const desktop = await browser.newPage({viewport: {width: 1672, height: 941}});
    desktop.on('pageerror', error => pageErrors.push(error.message));
    await desktop.goto(base + '/');
    await expect(desktop.locator('.service-header')).toBeVisible();
    await desktop.goto(base + '/officer');
    await expect(desktop.getByRole('link', {name: 'Sign in'})).toBeVisible();
    await expect(desktop.getByRole('heading', {name: 'Priority Actions'})).toHaveCount(0);
    await login(desktop, fixture.citizen, '/citizen/dashboard');
    await desktop.goto(base + '/officer');
    await expect(desktop.locator('.command-gate')).toContainText('requires an authorized staff account');
    await login(desktop, fixture.officer, '/officer');
    await expect(desktop.locator('.command-welcome')).toContainText('Demo Water Supply Officer');
    await expect(desktop.locator('.command-welcome')).toContainText('Water Supply Department');
    await expect(desktop.locator('.command-welcome')).toContainText('Nanded');
    await expect(desktop.locator('.command-metrics button')).toHaveCount(5);
    await expect(desktop.locator('.command-metrics button').filter({hasText: 'In progress'})).toContainText('1');
    assert.equal(await desktop.locator('.command-metrics button').evaluateAll(items => new Set(items.map(item => item.getBoundingClientRect().top)).size), 1);
    await expect(results(desktop)).toContainText('1–1 of 1 grievances');
    await expect(priorities(desktop).locator('button')).toHaveCount(6);
    await choose(desktop, 'All grievances');
    await expect(results(desktop)).toContainText('1–5 of 12 grievances');
    await openCase(desktop);
    await widthCheck(desktop, 1672);
    await capture(desktop, 'desktop-dashboard.png');

    const header = desktop.locator('.command-top-nav');
    await header.getByText('Reports', {exact: true}).click();
    await header.getByRole('link', {name: 'Trust Trail', exact: true}).click();
    await expect(desktop.locator('#trust-trail')).toBeVisible();
    await header.getByText('Intelligence', {exact: true}).click();
    await header.getByRole('link', {name: 'SLA Rescue', exact: true}).click();
    await expect(desktop.locator('#sla')).toBeVisible();
    await desktop.locator('.command-notification').click();
    await expect(desktop.locator('#notifications')).toBeVisible();
    await desktop.locator('.command-account').click();
    await expect(desktop.getByRole('heading', {name: 'Account profile'})).toBeVisible();
    await sidebar(desktop).getByRole('link', {name: 'Grievance Queue', exact: true}).click();
    await expect(results(desktop)).toContainText('1–10 of 12 grievances');
    await expect(desktop.getByText(fixture.outsideCase)).toHaveCount(0);
    await capture(desktop, 'desktop-queue.png');
    await choose(desktop, 'Next');
    await expect(results(desktop)).toContainText('11–12 of 12 grievances');
    await choose(desktop, 'Page 1');
    await expect(results(desktop)).toContainText('1–10 of 12 grievances');
    await choose(desktop, 'Disputed');
    await expect(results(desktop)).toContainText('1–1 of 1 grievances');
    await choose(desktop, 'Pending Actions');
    await expect(results(desktop)).toContainText('1–10 of 10 grievances');
    await priorities(desktop).getByRole('button', {name: /SLA Alerts/}).click();
    await expect(desktop.getByRole('button', {name: 'SLA Alerts', exact: true})).toHaveAttribute('aria-pressed', 'true');
    await openCase(desktop);
    await priorities(desktop).getByRole('button', {name: /Disputes and corrective/}).click();
    await expect(results(desktop)).toContainText('1–1 of 1 grievances');
    await priorities(desktop).getByRole('button', {name: /Pending work orders/}).click();
    await expect(desktop.locator('#work-orders')).toBeVisible();
    await priorities(desktop).getByRole('button', {name: /Human review/}).click();
    await expect(desktop.locator('#human-review')).toBeVisible();
    await priorities(desktop).getByRole('button', {name: /Pending citizen verification/}).click();
    await expect(results(desktop)).toContainText('1–1 of 1 grievances');
    await choose(desktop, 'All grievances');
    await choose(desktop, 'Filters');
    await desktop.getByRole('combobox', {name: /^Sort by/}).selectOption('deadline');
    await expect(desktop.locator('tbody tr').first()).toContainText(fixture.evidenceCase);
    await desktop.getByRole('searchbox').fill('West Junction');
    await choose(desktop, 'Search');
    await expect(results(desktop)).toContainText('1–1 of 1 grievances');
    await desktop.getByRole('combobox', {name: /^Status/}).selectOption('CLOSED');
    await expect(desktop.getByText('No grievances match these filters.')).toBeVisible();
    await choose(desktop, 'Open Case Workbench');
    await expect(desktop.locator('#case-detail')).toContainText(fixture.evidenceCase);
    const bearer = await desktop.evaluate(() => sessionStorage.getItem('nivaran_access_token'));

    for (const width of [320, 390, 768]) {
      const mobile = await browser.newPage({viewport: {width, height: 844}, isMobile: true, hasTouch: true, deviceScaleFactor: 1});
      mobile.on('pageerror', error => pageErrors.push(error.message));
      await mobile.addInitScript(token => sessionStorage.setItem('nivaran_access_token', token), bearer);
      await mobile.goto(base + '/officer');
      await expect(mobile.getByRole('heading', {name: 'My Grievances'})).toBeVisible();
      await expect(results(mobile)).toContainText('1–1 of 1 grievances');
      assert.ok(await mobile.evaluate(() => document.querySelector('.command-priorities').getBoundingClientRect().top <
        document.getElementById('command-queue-heading').getBoundingClientRect().top), 'Priorities appear above the queue');
      await widthCheck(mobile, width);
      if (width === 390) {
        await choose(mobile, 'All grievances');
        await expect(results(mobile)).toContainText('1–5 of 12 grievances');
        await capture(mobile, 'mobile-dashboard.png');
      }
      await choose(mobile, 'Workspace sections');
      await sidebar(mobile).getByRole('link', {name: 'Grievance Queue', exact: true}).click();
      await expect(results(mobile)).toContainText('1–10 of 12 grievances');
      await openCase(mobile);
      await widthCheck(mobile, width);
      assert.ok(await mobile.locator('.command-case-action button').first().evaluate(button => {
        const box = button.getBoundingClientRect();
        return box.x >= 0 && box.right <= window.innerWidth && box.height >= 44;
      }), 'View control is visible horizontally and has a 44px tap target');
      if (width === 390) await capture(mobile, 'mobile-queue.png');
      for (const [locale, queue] of [['hi', 'शिकायतों की सूची'], ['mr', 'तक्रारींची यादी']]) {
        await mobile.locator('.command-utility select').selectOption(locale);
        await expect(mobile.locator('html')).toHaveAttribute('lang', locale);
        await expect(mobile.locator('#command-queue-heading')).toHaveText(queue);
        await widthCheck(mobile, width);
      }
      await mobile.locator('.command-utility select').selectOption('en');
      await choose(mobile, 'Open Case Workbench');
      await expect(mobile.locator('section[aria-labelledby="operational-grievance"]')).toContainText(fixture.evidenceCase);
      await widthCheck(mobile, width);
      for (const fragment of ['policy-certificate', 'human-review', 'work-orders', 'prooflock']) {
        await mobile.locator('.command-utility select').selectOption('en');
        await choose(mobile, 'Workspace sections');
        await sidebar(mobile).locator('a[href="#' + fragment + '"]').click();
        await expect(mobile.locator('.operational-workspace')).toContainText(fixture.evidenceCase);
        await widthCheck(mobile, width);
      }
      await mobile.close();
      console.log('PASS responsive queue and localization at ' + width + 'px');
    }
    await operations(browser, desktop, bearer);
    await intelligence(browser, desktop, bearer);
    await choose(desktop, 'Logout');
    await expect(desktop.getByRole('dialog')).toBeVisible();
    await desktop.keyboard.press('Escape');
    await expect(desktop.getByRole('dialog')).toHaveCount(0);
    await choose(desktop, 'Logout');
    await desktop.getByRole('dialog').getByRole('button', {name: 'Logout', exact: true}).click();
    await desktop.waitForURL('**/login');
    assert.equal((await fetch(api + '/api/auth/me', {headers: {Authorization: 'Bearer ' + bearer}})).status, 401);
    assert.deepEqual(pageErrors, []);
    console.log('PASS production officer regression at 1672px, 320px, 390px and 768px, including real sessions, scope, navigation, metrics, evidence, queue controls and server logout.');
  } finally {
    await browser.close();
  }
})().catch(error => {console.error(error); process.exitCode = 1;});
