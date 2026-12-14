import {readFileSync} from 'node:fs';
import {api, register, signIn} from './fixture-accounts';
import {expect, test} from '@playwright/test';

import {verifyRepair} from './verified-repair';
test.skip(!process.env.PHASE1_FIXTURE,'Run with the isolated synthetic FastAPI fixture.');
test.use({trace:'off',video:'off',screenshot:'off',actionTimeout:12000,
  launchOptions:{args:['--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream']}});

test('citizen dispute, regional clearance, corrective work and verified closure', async ({page,request,browser}) => {
  const ref = await verifyRepair({page,request,browser}, true);
  const fixture = JSON.parse(readFileSync(process.env.PHASE1_FIXTURE!, 'utf8'));
  const admin = await request.post(api + '/api/auth/login', {
    data: {identifier: fixture.admin, password: fixture.password},
  });
  expect(admin.status()).toBe(200);
  const headers = {Authorization: 'Bearer ' + (await admin.json()).access_token};
  const record = await request.get(api + '/api/grievances/' + ref, {headers});
  expect(record.status()).toBe(403);
  const scoped = await request.get(api + '/api/admin/grievances?limit=100', {headers});
  expect(scoped.status()).toBe(200);
  expect((await scoped.json()).grievances).toContainEqual(expect.objectContaining({grievance_id:ref, status:'CLOSED'}));
  const username = 'trail-' + ref.toLowerCase();
  const created = await request.post(api + '/api/auth/staff', {
    headers, data: {role:'auditor', username, email:username+'@example.test',
      password:fixture.password, authorized_district_code:'D001'},
  });
  expect(created.status()).toBe(201);
  const auditor = await browser.newPage();
  try {
    await auditor.goto('/login?portal=auditor');
    await auditor.getByLabel('Username or email').fill(username);
    await auditor.getByLabel('Password', {exact:true}).fill(fixture.password);
    await auditor.getByRole('button', {name:'Sign in', exact:true}).click();
    const nav = auditor.getByRole('navigation', {name:'Auditor navigation'});
    await nav.getByRole('button', {name:'Audit Explorer'}).click();
    await auditor.getByLabel('Grievance ID', {exact:true}).fill(ref);
    await auditor.getByLabel('Exact action code').fill('AUTO_CLOSE');
    await auditor.getByRole('button', {name:'Apply filters'}).click();
    await auditor.getByRole('table', {name:'Audit Explorer'}).getByRole('button', {name:ref, exact:true}).click();
    await expect(auditor.getByRole('heading', {name:ref, exact:true})).toBeVisible();
    await nav.getByRole('button', {name:'Trust Trail'}).click();
    await expect(auditor.getByText('Local chain verified', {exact:true})).toBeVisible();
    await expect(auditor.getByRole('table', {name:'Recorded reasons and outcomes'})).toBeVisible();
    await auditor.screenshot({path:test.info().outputPath('closed-trail.png')});
  } finally {
    await auditor.close();
  }
});

test('Hindi and Marathi disclosures require delegated review even under a routine category', async ({page, request, browser}) => {
  test.setTimeout(180000);
  const owner = await register(request);
  await signIn(page, owner);
  const cases = new Map<string,string>();
  for (const text of [
    'वह हर शाम मेरा पीछा करता है और अकेला पाकर धमकाता है।',
    'तो रोज माझा पाठलाग करतो. घरी जाताना मला असुरक्षित वाटते.',
  ]) {
    await page.goto('/citizen');
    await page.getByRole('textbox', {name: 'Describe the problem', exact: true}).fill(text);
    await page.getByText('Find a location across India', {exact: true}).press('Enter');
    await page.getByRole('searchbox', {name: 'Search by name or code'}).fill('D001');
    await page.getByRole('button', {name: /Nanded.*D001/}).press('Enter');
    await page.getByRole('combobox', {name: 'Suggested category', exact: true}).selectOption('C003');
    await page.getByLabel('Incident landmark or description').fill('Synthetic test landmark');
    await page.getByRole('button', {name: 'Continue', exact: true}).press('Enter');
    await page.getByRole('button', {name: 'Save draft and continue', exact: true}).press('Enter');
    const submit = page.getByRole('button', {name: 'Confirm and submit', exact: true});
    await expect(submit).toBeDisabled();
    await page.locator('#citizen-review').locator('..').getByRole('checkbox').press('Space');
    await expect(submit).toBeEnabled();
    const response = page.waitForResponse(r => r.url().endsWith('/confirm') && r.request().method() === 'POST');
    await submit.press('Enter');
    const result = await response;
    expect(result.status()).toBe(200);
    const body = await result.json();
    expect(body.status).toBe('HUMAN_REVIEW');
    expect(body.work_order_created).toBe(false);
    expect(body.protected_disclosure_review).toBe(true);
    cases.set(body.grievance_id, body.department_id);
  }
  expect(cases.size).toBe(2);
  const fixture = JSON.parse(readFileSync(process.env.PHASE1_FIXTURE!, 'utf8'));
  const login = await request.post(api + '/api/auth/login', {
    data: {identifier: fixture.admin, password: fixture.password},
  });
  expect(login.status()).toBe(200);
  const headers = {Authorization: 'Bearer ' + (await login.json()).access_token};
  // Ambiguous disclosures can retain a different department under a safety hold.
  // Provision each reviewer in the department actually returned by the server.
  for (const [id, department] of cases) {
    const username = 'review-' + id.toLowerCase();
    const staff = await request.post(api + '/api/auth/staff', {headers, data: {
      role: 'officer', username, email: username + '@example.test', password: fixture.password,
      department_assignment: department, authorized_district_code: 'D001',
    }});
    expect(staff.status()).toBe(201);
    const user = (await staff.json()).user;
    const grant = await request.post(api + '/api/auth/staff/' + user.user_id + '/review-delegations', {
      headers, data: {district_code: 'D001', reason: 'Synthetic review in authorized district only.'},
    });
    expect(grant.status()).toBe(201);
    const reviewer = await browser.newPage({viewport: {width: 1672, height: 941}});
    try {
      await reviewer.goto(new URL('/login', page.url()).href);
      await reviewer.getByLabel('Username or email').fill(username);
      await reviewer.getByLabel('Password', {exact: true}).fill(fixture.password);
      await reviewer.getByRole('button', {name: 'Sign in', exact: true}).press('Enter');
      await reviewer.waitForURL('**/officer');
      await reviewer.locator('.command-sidebar nav').getByRole('link', {name: 'Human review', exact: true}).press('Enter');
      await reviewer.getByRole('combobox', {name: 'Select grievance'}).selectOption(id);
      await expect(reviewer.locator('section[aria-labelledby="operational-grievance"]')).toContainText('Protected details are withheld.');
      await expect(reviewer.getByText(/मेरा पीछा|माझा पाठलाग|Synthetic test landmark/)).toHaveCount(0);
      await reviewer.getByRole('combobox', {name: 'Human decision', exact: true}).selectOption('approve');
      await reviewer.getByLabel('Reason', {exact: true}).fill('Synthetic delegated reviewer authorizes routing only.');
      const review = reviewer.waitForResponse(r => r.url().endsWith('/' + id + '/review') && r.request().method() === 'POST');
      await reviewer.getByRole('button', {name: 'Record human decision'}).press('Enter');
      expect((await review).status()).toBe(200);
      const readback = await request.get(api + '/api/grievances/' + id, {headers: {Authorization: 'Bearer ' + owner.token}});
      expect(readback.status()).toBe(200);
      expect((await readback.json()).status).toBe('ASSIGNED');
    } finally {
      await reviewer.close();
    }
  }
});
