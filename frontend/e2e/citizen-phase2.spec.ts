import {readFileSync} from 'node:fs';
import {randomUUID} from 'node:crypto';
import {expect, test} from '@playwright/test';

const api = 'http://127.0.0.1:8124';
test.skip(!process.env.PHASE1_FIXTURE, 'Run with the isolated synthetic FastAPI fixture.');
test.use({trace: 'off', video: 'off', screenshot: 'off', actionTimeout: 15000});

test('citizen phase 2 modules use recorded backend data end to end', async ({page, request, context}) => {
  test.setTimeout(120000);
  const fixture = JSON.parse(readFileSync(process.env.PHASE1_FIXTURE!, 'utf8'));

  await page.goto('/login');
  await page.getByLabel('Username or email').fill(fixture.citizen);
  await page.getByLabel('Password', {exact: true}).fill(fixture.password);
  await page.getByRole('button', {name: 'Sign in', exact: true}).click();
  await expect(page).toHaveURL('/citizen/dashboard');
  const token = await page.evaluate(() => sessionStorage.getItem('nivaran_access_token'));
  expect(token).toBeTruthy();
  await page.setViewportSize({width: 1440, height: 900});
  await page.screenshot({path: test.info().outputPath('citizen-dashboard-desktop.png'), fullPage: true});
  await page.setViewportSize({width: 390, height: 844});
  await page.screenshot({path: test.info().outputPath('citizen-dashboard-mobile.png'), fullPage: true});
  await page.setViewportSize({width: 1440, height: 900});
  const nav = page.getByRole('navigation', {name: 'Citizen navigation'});

  await nav.getByRole('link', {name: 'My Grievances'}).click();
  await expect(page).toHaveURL('/citizen/grievances');
  await expect(page.getByRole('heading', {name: 'My Grievances'})).toBeVisible();
  await expect(page.getByText(/Total recorded grievances: \d+/)).toBeVisible();
  const firstId = (await page.locator('.citizen-list strong').first().textContent())!.trim();
  await page.getByLabel('Status').selectOption('AWAITING_CITIZEN');
  await expect(page.getByText(/Total recorded grievances:/)).toBeVisible();
  await page.getByLabel('Status').selectOption('');
  const searchResponse = page.waitForResponse(response => {
    const url = new URL(response.url());
    return url.pathname === '/api/grievances/search' && url.searchParams.get('q') === firstId;
  });
  await page.getByLabel('Search my grievances').fill(firstId);
  expect((await searchResponse).status()).toBe(200);
  await expect(page.getByText(firstId, {exact: true})).toBeVisible();
  await page.getByLabel('Search my grievances').fill('zzz-no-match');
  await expect(page.getByText('No records match this search.')).toBeVisible();
  await page.getByLabel('Search my grievances').fill('');
  await expect(page.getByRole('status').filter({hasText: /Page 1 \//})).toBeVisible();

  await nav.getByRole('link', {name: 'Notifications'}).click();
  await expect(page).toHaveURL('/citizen/notifications');
  await expect(page.getByRole('heading', {name: 'Notification center'})).toBeVisible();
  const ackResponse = page.waitForResponse(response => response.url().endsWith('/acknowledge'));
  await page.getByRole('button', {name: 'Mark as read'}).first().click();
  expect((await ackResponse).status()).toBe(200);
  await page.reload();
  await expect(page.getByText('Delivery: ACKNOWLEDGED').first()).toBeVisible();
  await expect(page.getByRole('link', {name: /NIV-/}).first()).toBeVisible();

  await nav.getByRole('link', {name: 'Profile and Settings'}).click();
  await expect(page).toHaveURL('/citizen/profile');
  await expect(page.getByRole('heading', {name: 'Profile and Settings'})).toBeVisible();
  await page.getByLabel('Display name').fill('Citizen QA ' + Date.now());
  const patched = page.waitForResponse(response => new URL(response.url()).pathname === '/api/auth/me' && response.request().method() === 'PATCH');
  await page.getByRole('button', {name: 'Save profile'}).click();
  expect((await patched).status()).toBe(200);
  await expect(page.getByText('Profile updated.')).toBeVisible();

  await nav.getByRole('link', {name: 'Setu Offline'}).click();
  await expect(page).toHaveURL('/citizen/setu');
  await expect(page.getByRole('heading', {name: 'Setu Offline'})).toBeVisible();
  await page.getByLabel('Description').fill('Synthetic offline draft about a blocked drain near the school gate.');
  await page.getByLabel('Category').selectOption('C003');
  await page.getByLabel('Broad location').fill('School Lane');
  await context.setOffline(true);
  const saveLocal = page.getByRole('button', {name: 'Save on this device'});
  for (const text of ['तो रोज माझा पाठलाग करतो.', 'वह हर शाम मेरा पीछा करता है।', 'Private contact person@example.test']) {
    await page.getByLabel('Description').fill(text);
    await expect(saveLocal).toBeDisabled();
  }
  await page.getByLabel('Description').fill('Synthetic offline draft about a blocked drain near the school gate.');
  await expect(page.getByText(/Device offline/)).toBeVisible();
  await page.getByRole('button', {name: 'Save on this device'}).click();
  await expect(page.getByText('Draft saved on this device. Submission is still pending.')).toBeVisible();
  await expect(page.getByRole('button', {name: 'Synchronize draft (creates a server draft)'})).toBeDisabled();
  await context.setOffline(false);
  await expect(page.getByText(/Device online/)).toBeVisible();
  const created = page.waitForResponse(response => new URL(response.url()).pathname === '/api/setu/sync' && response.request().method() === 'POST');
  await page.getByRole('button', {name: 'Synchronize draft (creates a server draft)'}).click();
  const createdResponse = await created;
  expect(createdResponse.status()).toBe(200);
  const createdBody = await createdResponse.json();
  expect(createdBody.operations[0].state).toBe('accepted');
  await expect(page.getByText(/Synchronization acknowledgement:/)).toBeVisible();
  await page.getByLabel('Description').fill('Synthetic offline draft about a blocked drain near the east school gate.');
  const changed=page.waitForResponse(r=>r.url().endsWith('/api/setu/sync')&&r.request().method()==='POST');
  await page.getByRole('button',{name:'Synchronize changes'}).click();
  expect((await (await changed).json()).operations[0].state).toBe('accepted');
  await page.getByRole('checkbox', {name: 'I confirm this reported issue is accurate and I authorize submission.'}).check();
  const confirmed = page.waitForResponse(response => new URL(response.url()).pathname === '/api/setu/sync' && response.request().method() === 'POST');
  await page.getByRole('button', {name: 'Confirm synchronized draft'}).click();
  const confirmedResponse = await confirmed;
  expect(confirmedResponse.status()).toBe(200);
  const confirmedBody = await confirmedResponse.json();
  expect(confirmedBody.operations[0].state).toBe('accepted');
  await expect(page.getByText(/Confirmed submission:/)).toBeVisible();

  await page.locator('section[aria-labelledby=setu-drafts] a[href^="/track"]').first().click();
  await expect(page).toHaveURL(/\/track\?case=NIV-/);
  const list = await request.get(api + '/api/citizen/grievances?limit=50', {headers: {Authorization: 'Bearer ' + token}});
  expect(list.status()).toBe(200);
  const awaiting = (await list.json()).cases.find((item: {status: string}) => item.status === 'AWAITING_CITIZEN');
  expect(awaiting, 'The synthetic fixture should produce an awaiting-citizen case.').toBeTruthy();

  await page.goto('/track?case=' + awaiting.grievance_id);
  await page.locator('form').getByRole('button').first().click();
  await expect(page.getByRole('heading', {name: awaiting.grievance_id, exact: true})).toBeVisible();
  await expect(page.getByRole('heading', {name: 'Work-order progress'})).toBeVisible();
  await expect(page.getByRole('heading', {name: 'Resolution evidence'})).toBeVisible();
  await expect(page.getByRole('heading', {name: 'Has your problem been fixed?'})).toBeVisible();
  await page.getByRole('button', {name: 'Partially resolved', exact: true}).click();
  await page.getByRole('button',{name:/Cancel/}).click();
  await expect(page.getByLabel(/Explanation/)).toHaveCount(0);
  const disclosure=page.locator('aside details summary').first();
  await disclosure.press('Enter');
  await expect(disclosure.locator('..')).toHaveJSProperty('open',true);
  await page.getByRole('button', {name: 'Partially resolved', exact: true}).click();
  await page.getByLabel(/Explanation/).fill('The leak is reduced but the drain still blocks the school gate.');
  await page.getByLabel('Dispute reason').selectOption('incomplete_work');
  await page.getByRole('checkbox', {name: /I confirm this response is accurate/}).check();
  // Simulate a lost connection without returning a fabricated response.
  await page.route('**/feedback', route => route.abort('connectionfailed'), {times:1});
  await page.getByRole('button', {name:'Confirm my response', exact:true}).click();
  await expect(page.getByText('Check the latest status before responding again.')).toBeVisible();
  for (const locale of ['hi','mr','en']) {
    await page.locator('.service-tools select').selectOption(locale);
    await expect(page.locator('html')).toHaveAttribute('lang',locale);
    await expect(page.locator('main button[aria-pressed]')).toHaveCount(0);
  }
  await page.getByRole('button', {name:'Check the latest status', exact:true}).click();
  await page.getByRole('button', {name:'Partially resolved', exact:true}).click();
  await page.getByLabel(/Explanation/).fill('The leak is reduced but the drain still blocks the school gate.');
  await page.getByLabel('Dispute reason').selectOption('incomplete_work');
  await page.getByRole('checkbox', {name:/I confirm this response is accurate/}).check();
  const feedback = page.waitForResponse(response => response.url().endsWith('/feedback') && response.request().method() === 'POST');
  await page.getByRole('button', {name: 'Confirm my response', exact: true}).click();
  expect((await feedback).status()).toBe(200);
  await expect(page.getByRole('heading', {name: 'Report a resolution outcome'})).toBeVisible();
});

test('Setu synchronization is idempotent and owner scoped', async ({request}) => {
  const fixture = JSON.parse(readFileSync(process.env.PHASE1_FIXTURE!, 'utf8'));
  const login = async (identifier: string) => {
    const response = await request.post(api + '/api/auth/login', {data: {identifier, password: fixture.password}});
    expect(response.status()).toBe(200);
    return (await response.json()).access_token as string;
  };
  const citizenToken = await login(fixture.citizen);
  const officerToken = await login(fixture.officer);
  const draftId = randomUUID();
  const operationId = randomUUID();
  const payload = {
    operations: [{
      operation_id: operationId, draft_id: draftId, action: 'create', expected_version: 0,
      fields: {description: 'Synthetic setu idempotency check for a blocked roadside drain.', category_id: 'C003', broad_location: 'School Lane'},
      citizen_confirmed: false,
    }],
  };
  const headers = {Authorization: 'Bearer ' + citizenToken};
  const first = await request.post(api + '/api/setu/sync', {headers, data: payload});
  expect(first.status()).toBe(200);
  const firstReceipt = (await first.json()).operations[0];
  expect(firstReceipt.state).toBe('accepted');
  const retried = await request.post(api + '/api/setu/sync', {headers, data: payload});
  expect(retried.status()).toBe(200);
  const retryReceipt = (await retried.json()).operations[0];
  expect(retryReceipt.state).toBe('accepted');
  expect(retryReceipt.grievance_id).toBe(firstReceipt.grievance_id);
  expect(retryReceipt.receipt_id).toBe(firstReceipt.receipt_id);
  const changed = await request.post(api + '/api/setu/sync', {headers, data: {
    operations: [{...payload.operations[0], fields: {...payload.operations[0].fields, broad_location: 'Different Lane'}}],
  }});
  expect(changed.status()).toBe(200);
  expect((await changed.json()).operations[0]).toMatchObject({state: 'conflict', reason: 'operation_payload_changed'});
  const fetched = await request.get(api + '/api/setu/drafts/' + draftId, {headers});
  expect(fetched.status()).toBe(200);
  expect((await fetched.json()).description).toContain('Synthetic setu idempotency check');
  const stranger = await request.post(api + '/api/auth/register', {data: {
    username: 'setu-stranger-' + randomUUID().slice(0, 8), password: randomUUID(),
    email: 'setu-stranger-' + randomUUID().slice(0, 8) + '@example.test',
  }});
  expect(stranger.status()).toBe(201);
  const strangerToken = (await stranger.json()).access_token as string;
  expect((await request.get(api + '/api/setu/drafts/' + draftId, {headers: {Authorization: 'Bearer ' + strangerToken}})).status()).toBe(404);
  expect((await request.post(api + '/api/setu/sync', {headers: {Authorization: 'Bearer ' + officerToken}, data: payload})).status()).toBe(403);
});

test('citizen phase 2 pages fit mobile and desktop viewports', async ({page}) => {
  test.setTimeout(90000);
  const fixture = JSON.parse(readFileSync(process.env.PHASE1_FIXTURE!, 'utf8'));
  await page.goto('/login');
  await page.getByLabel('Username or email').fill(fixture.citizen);
  await page.getByLabel('Password', {exact: true}).fill(fixture.password);
  await page.getByRole('button', {name: 'Sign in', exact: true}).click();
  await expect(page).toHaveURL('/citizen/dashboard');

  for (const [path, heading] of [
    ['/citizen/grievances', 'My Grievances'],
    ['/citizen/notifications', 'Notification center'],
    ['/citizen/profile', 'Profile and Settings'],
    ['/citizen/setu', 'Setu Offline'],
    ['/track?case=' + fixture.disputedCase, fixture.disputedCase],
  ] as const) {
    await page.goto(path);
    if (path.startsWith('/track')) await page.locator('form').getByRole('button').first().click();
    await expect(page.getByRole('heading', {name: heading, exact: true})).toBeVisible();
    for (const width of [390, 1440]) {
      await page.setViewportSize({width, height: 900});
      expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(width);
      await page.screenshot({path: test.info().outputPath(`${heading.replace(/\W+/g, '-').toLowerCase()}-${width}.png`), fullPage: true});
    }
  }
});
