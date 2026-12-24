import {randomBytes} from 'node:crypto';
import {readFileSync} from 'node:fs';
import {expect, test, type Page} from '@playwright/test';

const fixturePath = process.env.PHASE1_FIXTURE;
const fixture = fixturePath ? JSON.parse(readFileSync(fixturePath, 'utf8')) as {
  admin: string; citizen: string; officer: string; password: string;
  evidenceCase: string; outsideCase: string; closedCase: string; protectedCase: string;
} : undefined;
const api = process.env.ADMIN_E2E_API || 'http://127.0.0.1:8124';
test.skip(!fixture, 'Start the documented isolated synthetic backend fixture with PHASE1_FIXTURE.');
test.use({trace: 'off', screenshot: 'off', video: 'off', actionTimeout: 12000});

async function login(page: Page, username: string, destination: string) {
  await page.goto('/login');
  await page.getByLabel('Username or email').fill(username);
  await page.getByLabel('Password', {exact: true}).fill(fixture!.password);
  await page.getByRole('button', {name: 'Sign in', exact: true}).click();
  await expect(page).toHaveURL(destination);
}

async function navigate(page: Page, name: string) {
  const nav = page.getByRole('navigation', {name: 'Regional administrator navigation'});
  const mobile = nav.getByRole('button', {name: 'Menu', exact: true});
  if (await mobile.isVisible() && (await mobile.getAttribute('aria-expanded')) !== 'true') await mobile.click();
  await nav.getByRole('button', {name, exact: true}).click();
  await expect(page.getByRole('heading', {name, level: 1, exact: true})).toBeVisible();
  await expect(page.locator('.v4-skeleton:visible')).toHaveCount(0);
  await expect(page.getByText('Loading results.',{exact:true})).toHaveCount(0);
  await page.waitForLoadState('networkidle');
  await page.screenshot({path:test.info().outputPath('section-'+name.replace(/[^a-z0-9]+/gi,'-')+'.png'),fullPage:true});

}

test('citizens and officers cannot open the regional workspace or its summary API', async ({page}) => {
  for (const [username, portal] of [[fixture!.citizen, '/citizen/dashboard'], [fixture!.officer, '/officer']]) {
    await login(page, username, portal);
    await page.goto('/admin');
    await expect(page.getByText('You do not have access to this portal.')).toBeVisible();
    await expect(page.getByRole('navigation', {name: 'Regional administrator navigation'})).toHaveCount(0);
    const token = await page.evaluate(() => sessionStorage.getItem('nivaran_access_token'));
    expect((await page.request.get(api + '/api/admin/dashboard', {headers: {Authorization: 'Bearer ' + token}})).status()).toBe(403);
  }
});

test('regional administrator uses scoped governance, oversight and operations', async ({page,request}) => {
  test.setTimeout(150000);
  const data = fixture!;
  const staffName = 'admin-qa-' + randomBytes(5).toString('hex');
  const staffPassword = randomBytes(24).toString('hex');
  await page.setViewportSize({width: 1440, height: 1024});
  await login(page, data.admin, '/admin');
  await expect(page.locator('.admin-brand')).toHaveText(/NIVARAN AI.*Regional administrator/);
  const token = await page.evaluate(() => sessionStorage.getItem('nivaran_access_token'));
  const headers = {Authorization: 'Bearer ' + token};
  const summary = await (await page.request.get(api + '/api/admin/dashboard', {headers})).json();
  await expect(page.locator('.admin-metric').filter({hasText: 'Total grievances'}).locator('strong')).toHaveText(String(summary.case_count));
  await expect(page.locator('.admin-metric').filter({hasText: 'Active work orders'}).locator('strong')).toHaveText(/^\d+$/);
  await expect(page.getByRole('region', {name: 'Recent activity'}).getByRole('table')).toBeVisible();
  await page.screenshot({path: test.info().outputPath('regional-admin-desktop.png'), fullPage: true});
  await page.setViewportSize({width: 390, height: 844});
  await page.screenshot({path: test.info().outputPath('regional-admin-mobile.png'), fullPage: true});
  await page.setViewportSize({width: 1440, height: 1024});

  await navigate(page, 'Grievance Management');
  const register = page.getByRole('region', {name: 'Regional grievance register'}).filter({has: page.getByRole('searchbox')});
  await expect(register.getByRole('row').first()).toBeVisible();
  const forward=register.getByRole('button',{name:'Next',exact:true});
  if(await forward.isVisible()){
    await forward.click();
    await expect(register.getByText(/^Page 2 \//)).toBeVisible();
    await register.getByRole('button',{name:'Previous',exact:true}).click();
    await expect(register.getByText(/^Page 1 \//)).toBeVisible();
    console.log('UI-177 UI-178 page changes passed');
  }
  await register.getByRole('searchbox').fill(data.outsideCase);
  await expect(register.getByRole('status')).toContainText('0 Matching grievances');
  await register.getByRole('searchbox').fill(data.protectedCase);
  await expect(register.getByRole('status')).toContainText('0 Matching grievances');
  await register.getByRole('searchbox').fill(data.evidenceCase);
  await expect(register.getByRole('row').filter({hasText: data.evidenceCase})).toBeVisible();
  await register.getByRole('combobox', {name: 'Sort', exact: true}).selectOption('deadline');
  await register.getByRole('button', {name: 'View grievance ' + data.evidenceCase}).click();
  await expect(page.getByRole('heading',{name:'Grievance details', exact:true})).toBeVisible({timeout:30000});
  await expect(page.getByText('Synthetic site inspection recorded for the leaking valve.', {exact: true}).first()).toBeVisible();
  const assignment = page.getByRole('region', {name: 'Assign or transfer work order'});
  const staffBefore = await (await page.request.get(api + '/api/admin/staff', {headers})).json();
  const officer = staffBefore.staff.find((item: {username: string}) => item.username === data.officer);
  await assignment.getByRole('combobox', {name: 'Assigned officer', exact: true}).selectOption(String(officer.user_id));
  await assignment.getByLabel('Reason').fill('Confirm the synthetic regional work assignment.');
  const assigned = page.waitForResponse(response => response.url().endsWith('/assignment') && response.request().method() === 'POST', {timeout: 12000});
  await assignment.getByRole('button', {name: 'Save assignment'}).click();
  expect((await assigned).status()).toBe(200);
  await expect(page.getByRole('region', {name: 'Assign or transfer work order'}).getByText('Change recorded.')).toBeVisible();

  await page.getByRole('button',{name:'Policy Decision Certificate',exact:true}).first().click();
  await page.getByRole('button',{name:'Back to case overview'}).click();
  await expect(assignment).toBeVisible();
  await navigate(page, 'User and Officer Management');
  await page.getByRole('region', {name: 'Directly managed staff'}).getByRole('link', {name: 'Staff Provisioning'}).click();
  await page.getByRole('button',{name:'Create staff account',exact:true}).waitFor();
  await page.screenshot({path:test.info().outputPath('staff-entry.png'),fullPage:true});
  await page.getByLabel('Username', {exact: true}).fill(staffName);
  await page.getByLabel('Email', {exact: true}).fill(staffName + '@example.test');
  await page.getByLabel('New password', {exact: true}).fill(staffPassword);
  await page.getByLabel('Confirm password', {exact: true}).fill(staffPassword);
  await page.getByRole('combobox', {name: 'Staff role', exact: true}).selectOption('auditor');
  await page.getByText('Find a location across India', {exact: true}).click();
  await page.getByRole('searchbox').fill('D001');
  await page.getByRole('button', {name: /Nanded.*D001/}).click();
  await page.getByRole('button', {name: 'Create staff account', exact: true}).click();
  await expect(page.getByText('Staff account created. The staff member can now sign in.')).toBeVisible();
  await page.getByRole('link', {name: 'Go to my portal'}).click();
  await navigate(page, 'User and Officer Management');
  const staffRow = page.getByRole('row').filter({hasText: staffName});
  await staffRow.getByText(/Manage staff/).click();
  await staffRow.getByRole('combobox', {name: 'Account status', exact: true}).selectOption('inactive');
  await staffRow.getByLabel('Reason').fill('Deactivate the synthetic account to verify governance.');
  await staffRow.getByRole('button', {name: 'Save staff changes'}).click();
  await expect(staffRow.getByText('Inactive', {exact: true}).first()).toBeVisible();
  await staffRow.getByRole('combobox', {name: 'Account status', exact: true}).selectOption('active');
  await staffRow.getByLabel('Reason').fill('Restore the synthetic account after governance verification.');
  await staffRow.getByRole('button', {name: 'Save staff changes'}).click();
  await expect(staffRow.locator('.v4-badge')).toHaveText('Active');
  const enrollment = await request.post(api + '/api/auth/login', {data: {identifier: staffName, password: staffPassword}});
  expect(enrollment.status()).toBe(200);
  const enrollmentSession = (await enrollment.json()).access_token;
  const issued = await request.post(api + '/api/auth/recovery-code', {
    data: {password: staffPassword}, headers: {Authorization: 'Bearer ' + enrollmentSession},
  });
  expect(issued.status()).toBe(200);
  const approval = page.waitForResponse(response => response.url().endsWith('/authorize-recovery'), {timeout: 12000});
  await staffRow.getByRole('button', {name: 'Authorize staff recovery'}).click();
  expect((await approval).status()).toBe(200);

  let failedRegionReads=0;
  await page.route('**/geography/regions?limit=1',r=>{failedRegionReads++;return r.abort()});
  await navigate(page, 'Geographic Jurisdictions');
  const retryArea=page.getByRole('region',{name:'Assigned regional coverage'}).getByRole('button',{name:'Retry',exact:true}).first();
  // Let the two automatic retries finish before exercising the manual retry.
  await expect.poll(()=>failedRegionReads,{timeout:15000}).toBeGreaterThanOrEqual(3);
  await expect(retryArea).toBeVisible();
  await page.unroute('**/geography/regions?limit=1');
  const recovered=page.waitForResponse(r=>r.url().endsWith('/geography/regions?limit=1')&&r.ok());
  await retryArea.click();
  await recovered;
  await expect(page.getByText('Geographic reference data is unavailable.')).toHaveCount(0);
  await expect(page.getByRole('region', {name: 'Assigned regional coverage'})).toContainText('D001');
  await navigate(page, 'Departments');
  const area = page.getByRole('region', {name: 'Configure a department service area'});
  await area.getByRole('combobox', {name: 'Department', exact: true}).selectOption('D020');
  await area.getByText('Find a location across India', {exact: true}).click();
  await area.getByRole('searchbox').fill('D002');
  await area.getByRole('button', {name: /D002$/}).click();
  await expect(area.getByText('Choose a location within your assigned jurisdiction.')).toBeVisible();
  await expect(area.getByRole('button', {name: 'Add service area'})).toBeDisabled();
  await area.getByRole('searchbox').fill('D001');
  await area.getByRole('button', {name: /Nanded.*D001/}).click();
  await area.getByLabel('Reason').fill('Configure the synthetic department service jurisdiction.');
  await area.getByRole('button', {name: 'Add service area'}).click();
  const serviceArea = page.getByRole('row').filter({hasText: /^D020.*R001.*D001/});
  await serviceArea.getByText('Revoke service area', {exact: true}).click();
  await serviceArea.getByRole('button', {name: 'Confirm revocation'}).click();
  await expect(serviceArea).toHaveCount(0);

  await navigate(page, 'Categories');
  await expect(page.getByRole('table', {name: 'Category Master'}).getByText('C003', {exact: true})).toBeVisible();
  await navigate(page, 'Policy Management');
  const policy = page.getByRole('region', {name: 'Create a policy version'});
  await policy.getByRole('combobox', {name: 'Category', exact: true}).selectOption('C003');
  await policy.getByLabel('SLA days', {exact: true}).fill('18');
  await policy.getByLabel('Reason').fill('Synthetic test of versioned SLA configuration.');
  const savedPolicy = page.waitForResponse(response => response.url().endsWith('/policy-versions'), {timeout: 12000});
  await policy.getByRole('button', {name: 'Save policy version'}).click();
  expect((await savedPolicy).status()).toBe(201);
  await expect(page.getByRole('table', {name: 'Current regional policy versions'}).getByText('18', {exact: true})).toBeVisible();
  await navigate(page, 'SLA Configuration');
  await expect(page.getByRole('table', {name: 'Current regional policy versions'}).getByText('18', {exact: true})).toBeVisible();

  await navigate(page, 'Incidents');
  const evidence = page.getByRole('region', {name: 'Incident Evidence Card'});
  await evidence.locator('summary').filter({hasText: /^Create incident$/}).click();
  const incident = 'INC-QA-' + randomBytes(5).toString('hex');
  await evidence.getByLabel('New incident ID').fill(incident);
  await evidence.getByLabel('Grouping rationale').fill('Synthetic case coordination for browser verification.');
  await evidence.getByRole('button', {name: 'Create incident', exact: true}).click();
  const coordination = page.getByRole('region', {name: 'Incident coordination'});
  await coordination.getByRole('combobox', {name: 'Select grievance', exact: true}).selectOption(data.evidenceCase);
  await coordination.getByRole('button', {name: 'Link grievance'}).click();
  const incidentTable = page.getByRole('table', {name: 'Recorded regional incidents'});
  await expect(incidentTable.getByText(incident, {exact: true})).toBeVisible();
  await coordination.getByRole('combobox', {name: 'Select grievance', exact: true}).selectOption(data.closedCase);
  await coordination.getByRole('button', {name: 'Link grievance'}).click();
  await expect(incidentTable.getByText(new RegExp(data.closedCase))).toBeVisible();
  await page.getByRole('button', {name: new RegExp('Split member.*' + data.closedCase)}).click();
  await expect(incidentTable.getByText(new RegExp(data.closedCase))).toHaveCount(0);
  await coordination.getByRole('combobox',{name:'Incident status',exact:true}).selectOption('DISMISSED');
  await coordination.getByLabel('Reason').fill('Dismiss this synthetic incident coordination record.');
  const dismissed = page.waitForResponse(response => new URL(response.url()).pathname === '/api/incident-groups/' + incident + '/status' && response.request().method() === 'POST', {timeout: 12000});
  await coordination.getByRole('button', {name: 'Update incident status'}).click();
  expect((await dismissed).status()).toBe(200);
  const dismissedRow=incidentTable.getByRole('row').filter({hasText: incident});
  await expect(dismissedRow).toContainText('DISMISSED');
  await dismissedRow.getByRole('button',{name:'Open incident'}).click();
  await expect(evidence.getByRole('textbox',{name:'Incident ID',exact:true})).toHaveValue(incident);
  await evidence.getByRole('textbox',{name:'Incident ID',exact:true}).fill('INC-UNAVAILABLE');
  await evidence.getByRole('button',{name:'Open incident',exact:true}).click();
  await expect(page.getByRole('heading',{name:incident,exact:true})).toHaveCount(0);
  await dismissedRow.getByRole('button',{name:'Open incident'}).click();
  await expect(page.getByRole('heading',{name:incident,exact:true})).toBeVisible();
  await page.getByRole('button',{name:'Show incident candidates'}).click();
  await expect(page.getByRole('button',{name:'Show incident candidates'})).toHaveCount(0);
  await evidence.getByRole('textbox',{name:'Incident ID',exact:true}).fill(incident);
  await evidence.getByRole('button',{name:'Open incident',exact:true}).click();
  const member=page.getByRole('button',{name:data.evidenceCase,exact:true}).first();
  await expect(member).toBeVisible();
  await member.click();
  await expect(page.getByRole('heading',{name:'Grievance details',exact:true})).toBeVisible({timeout:30000});

  await navigate(page, 'Escalations');
  await page.getByRole('combobox', {name: 'Simulated clock', exact: true}).selectOption('5');
  await expect(page.getByText('Simulated results', {exact: true})).toBeVisible();
  await expect(page.getByRole('button', {name: 'Persist SLA escalations'})).toBeDisabled();
  await page.getByRole('combobox', {name: 'Simulated clock', exact: true}).selectOption('0');
  const scan = page.waitForResponse(response => new URL(response.url()).pathname === '/api/officer/sla/scan' && response.request().method() === 'POST', {timeout: 12000});
  await page.getByRole('button', {name: 'Persist SLA escalations'}).click();
  expect((await scan).status()).toBe(200);
  await expect(page.getByRole('table', {name: 'Recorded SLA escalations'}).getByText(data.evidenceCase, {exact: true})).toBeVisible();
  await page.getByRole('table',{name:'Recorded SLA escalations'}).getByRole('button',{name:data.evidenceCase,exact:true}).first().click();
  await expect(page.getByRole('heading',{name:'Grievance details',exact:true})).toBeVisible({timeout:30000});
  await page.getByRole('button', {name: /^Notifications/}).click();
  const acknowledgement = page.waitForResponse(response => response.url().endsWith('/acknowledge'), {timeout: 12000});
  await page.getByRole('button', {name: /^Acknowledge/}).first().click();
  expect((await acknowledgement).status()).toBe(200);

  await navigate(page, 'Analytics');
  const category = page.getByRole('region', {name: 'Category distribution'});
  await expect(category.locator('meter')).toHaveCount(1);
  await expect(category.locator('meter')).toHaveAttribute('value', String(summary.case_count));
  await expect(page.getByRole('region', {name: 'Submissions by month (UTC)'}).locator('canvas')).toBeVisible();
  await navigate(page, 'Audit Logs');
  await page.getByLabel('Search events').fill(data.evidenceCase);
  await expect(page.getByRole('table', {name: 'Audit Logs'}).getByText(data.evidenceCase, {exact: true}).first()).toBeVisible();
  expect(await page.locator('.admin-content').innerText()).not.toContain('only-owner@example.test');
  await navigate(page, 'System Health');
  await expect(page.getByRole('table', {name: 'System Health'})).toContainText('Database integrity');

  for (const width of [320, 390, 768, 1440]) {
    await page.setViewportSize({width, height: 900});
    await navigate(page, 'Dashboard');
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(width);
  }
  await page.setViewportSize({width: 390, height: 844});
  const language = page.locator('.admin-utility select');
  for (const [locale, title] of [['hi', 'डैशबोर्ड'], ['mr', 'डॅशबोर्ड'], ['en', 'Dashboard']]) {
    await language.selectOption(locale);
    await expect(page.locator('.admin-shell')).toHaveAttribute('lang', locale);
    await expect(page.getByRole('heading', {name: title, exact: true})).toBeVisible();
    if (locale === 'mr') await page.screenshot({path: test.info().outputPath('regional-admin-marathi-mobile.png'), fullPage: true});
  }
  await page.getByRole('button', {name: 'Sign out', exact: true}).click();
  await expect(page).toHaveURL('/login');
  expect((await page.request.get(api + '/api/auth/me', {headers})).status()).toBe(401);
});
