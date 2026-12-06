const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {chromium, expect} = require('@playwright/test');
const fixturePath = process.argv[2];
assert.ok(fixturePath, 'Pass the browser-input.json path printed by serve_fixture.py');
const out = path.join(path.dirname(fixturePath), 'screenshots');
fs.mkdirSync(out, {recursive: true});
const fixture = JSON.parse(fs.readFileSync(fixturePath, 'utf8'));
const base = 'http://127.0.0.1:3000';
const api = 'http://127.0.0.1:8124';
const sidebar = page => page.locator('.command-sidebar nav');
const results = page => page.locator('.command-pagination [role=status]');
const priorities = page => page.locator('.command-priorities');
const evidence = 'Synthetic site inspection recorded for the leaking valve.';

async function login(page, identifier, destination) {
  await page.goto(base + '/login');
  await page.getByLabel('Username or email').fill(identifier);
  await page.getByLabel('Password').fill(fixture.password);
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
  await expect(preview).toContainText(evidence);
  await expect(preview.locator('img')).toHaveCount(0);
}
async function widthCheck(page, width) {
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth);
  assert.equal(overflow, false, 'No page overflow at ' + width);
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
      await mobile.close();
      console.log('PASS responsive queue and localization at ' + width + 'px');
    }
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
