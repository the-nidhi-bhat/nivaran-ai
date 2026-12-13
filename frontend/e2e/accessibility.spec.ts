import {randomBytes} from 'node:crypto';
import {readFileSync, writeFileSync} from 'node:fs';
import AxeBuilder from '@axe-core/playwright';
import {expect, test, type Page} from '@playwright/test';

const fixturePath = process.env.PHASE1_FIXTURE;
const fixture = fixturePath ? JSON.parse(readFileSync(fixturePath, 'utf8')) as {
  admin: string; citizen: string; officer: string; password: string;
} : undefined;
const api = process.env.E2E_API_URL || 'http://127.0.0.1:8124';

test.skip(!fixture, 'Run with the isolated synthetic FastAPI fixture.');
test.use({trace: 'off', screenshot: 'off', video: 'off', actionTimeout: 15000});

async function login(page: Page, username: string, password: string, destination: string, dashboardPath: string) {
  await page.goto('/');
  const portal = destination.split('/')[1];
  await page.locator(`.portal-picker a[href="/login?portal=${portal}"]`).click();
  await expect(page.getByRole('link', {name: 'Change portal'})).toBeVisible();
  await expect(page).toHaveURL('/login?portal=' + portal);
  await page.screenshot({path: test.info().outputPath(portal + '-login.png')});
  if (portal !== 'citizen') {
    await expect(page.getByText(/Staff accounts are provisioned/)).toBeVisible();
    await expect(page.locator('.account-main a[href="/register"]')).toHaveCount(0);
  }
  await page.getByLabel('Username or email').fill(username);
  await page.getByLabel('Password', {exact: true}).fill(password);
  const dashboardLoaded = page.waitForResponse(response => {
    const url = new URL(response.url());
    return url.origin === api && url.pathname === dashboardPath;
  });
  await page.getByRole('button', {name: 'Sign in', exact: true}).click();
  await expect(page).toHaveURL(destination);
  expect((await dashboardLoaded).status()).toBe(200);
}

test('all four role portals have no critical or serious axe violations', async ({page, request, context}) => {
  test.setTimeout(180000);
  const adminLogin = await request.post(api + '/api/auth/login', {
    data: {identifier: fixture!.admin, password: fixture!.password},
  });
  expect(adminLogin.status()).toBe(200);
  const adminToken = (await adminLogin.json()).access_token;
  const username = 'a11y-auditor-' + randomBytes(5).toString('hex');
  const password = randomBytes(24).toString('hex');
  const createdAuditor = await request.post(api + '/api/auth/staff', {
    headers: {Authorization: 'Bearer ' + adminToken},
    data: {
      role: 'auditor',
      username,
      email: username + '@example.test',
      password,
      authorized_district_code: 'D001',
    },
  });
  expect(createdAuditor.status()).toBe(201);

  const portals = [
    {name: 'citizen', username: fixture!.citizen, path: '/citizen/dashboard', apiPath: '/api/citizen/dashboard'},
    {name: 'officer', username: fixture!.officer, path: '/officer', apiPath: '/api/officer/dashboard'},
    {name: 'regional-admin', username: fixture!.admin, path: '/admin', apiPath: '/api/admin/dashboard'},
    {name: 'auditor', username, path: '/auditor', apiPath: '/api/auditor/dashboard'},
  ];
  const findings: Array<{portal: string; violations: Array<{id: string; impact: string | null; description: string; targets: string[]}>}> = [];

  for (const [name, path] of Object.entries({landing: '/', login: '/login', register: '/register'})) {
    await page.goto(path, {waitUntil: 'networkidle'});
    await page.screenshot({path: test.info().outputPath(name + '.png')});
  }
  for (const portal of portals) {
    const portalPage = portal.name === 'citizen' ? page : await context.newPage();
    await login(portalPage, portal.username, portal.name === 'auditor' ? password : fixture!.password, portal.path, portal.apiPath);
    await portalPage.waitForLoadState('networkidle');
    await portalPage.screenshot({path: test.info().outputPath(portal.name + '.png')});
    await portalPage.setViewportSize({width: 390, height: 844});
    await portalPage.screenshot({path: test.info().outputPath(portal.name + '-mobile.png')});
    expect(await portalPage.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
    await portalPage.setViewportSize({width: 1280, height: 720});
    const results = await new AxeBuilder({page: portalPage})
      .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'])
      .analyze();
    findings.push({
      portal: portal.name,
      violations: results.violations.map(violation => ({
        id: violation.id,
        impact: violation.impact ?? null,
        description: violation.description,
        targets: violation.nodes.map(node => JSON.stringify(node.target)),
      })),
    });
    if (portalPage !== page) await portalPage.close();
  }

  writeFileSync(test.info().outputPath('axe-accessibility.json'), JSON.stringify(findings, null, 2));
  const blocking = findings.flatMap(item => item.violations
    .filter(violation => violation.impact === 'critical' || violation.impact === 'serious')
    .map(violation => ({portal: item.portal, ...violation})));
  expect(blocking, JSON.stringify(blocking, null, 2)).toEqual([]);
});
