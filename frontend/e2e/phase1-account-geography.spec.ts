import {readFileSync} from 'node:fs';
import {randomBytes} from 'node:crypto';
import {expect, test, type Page} from '@playwright/test';

const fixturePath = process.env.PHASE1_FIXTURE;
const fixture = fixturePath ? JSON.parse(readFileSync(fixturePath, 'utf8')) as {
  officer: string; admin: string; password: string;
} : undefined;
test.skip(!fixture, 'Start the local FastAPI fixture and set PHASE1_FIXTURE to its browser-input.json path.');
test.use({trace: 'off', screenshot: 'off', video: 'off'});

const credentials = () => {
  const username = 'phase1-' + randomBytes(6).toString('hex');
  return {username, email: username + '@example.test', password: randomBytes(23).toString('hex')};
};

async function signIn(page: Page, username: string, password: string, path: string) {
  await page.goto('/login');
  await page.getByLabel('Username or email').fill(username);
  await page.getByLabel('Password', {exact: true}).fill(password);
  await page.getByRole('button', {name: 'Sign in', exact: true}).click();
  await expect(page).toHaveURL(path);
}

test('login credentials stay out of the URL before client hydration', async ({browser}) => {
  const context = await browser.newContext({
    baseURL: process.env.E2E_BASE_URL || 'http://127.0.0.1:3100',
    javaScriptEnabled: false,
  });
  const page = await context.newPage();
  await page.goto('/login');
  await page.getByLabel('Username or email').fill('test-user-identifier');
  await page.getByLabel('Password', {exact: true}).fill('test-only-password');
  const submission = page.waitForRequest(request => request.url().includes('/login'));
  await page.getByRole('button', {name: 'Sign in', exact: true}).click();
  const request = await submission;
  expect(request.method()).toBe('POST');
  expect(new URL(request.url()).search).toBe('');
  await context.close();
});

test('citizen registration, recovery, session revocation and authorization', async ({page, context}) => {
  const citizen = credentials();
  const replacement = credentials().password;
  await page.goto('/login');
  await page.getByLabel('Password', {exact: true}).fill(citizen.password);
  await page.getByRole('button', {name: 'Show password'}).click();
  await expect(page.getByLabel('Password', {exact: true})).toHaveAttribute('type', 'text');
  await page.getByRole('button', {name: 'Hide password'}).click();
  await expect(page.getByLabel('Password', {exact: true})).toHaveAttribute('type', 'password');
  await page.getByLabel('Password', {exact: true}).clear();
  await page.screenshot({path: test.info().outputPath('sign-in-desktop.png')});
  await page.getByRole('link', {name: 'Create citizen account'}).click();
  await page.getByLabel('Username', {exact: true}).fill(citizen.username);
  await page.getByLabel('Email', {exact: true}).fill(citizen.email);
  await page.getByLabel('New password', {exact: true}).fill(citizen.password);
  await page.getByLabel('Confirm password', {exact: true}).fill(replacement);
  await page.getByRole('button', {name: 'Create account'}).click();
  await expect(page.locator('.account-main').getByRole('alert')).toContainText('Passwords must match');
  await page.getByLabel('Confirm password', {exact: true}).fill(citizen.password);
  await page.locator('.geo-selector > details > summary').first().click();
  await page.getByRole('combobox', {name: 'State or union territory'}).selectOption('1');
  await page.getByRole('button', {name: 'Create account'}).click();
  await expect(page.locator('.account-main').getByRole('alert')).toContainText('Choose a district or clear the residential location.');
  await page.getByText('Find a location across India', {exact: true}).click();
  await page.getByRole('searchbox').fill('L001');
  await page.getByRole('button', {name: /Nanded Town.*L001/}).click();
  const registration = page.waitForRequest(request => request.url().endsWith('/api/auth/register'));
  await page.getByRole('button', {name: 'Create account'}).click();
  const fields = (await registration).postDataJSON();
  expect({district_code: fields.district_code, subdistrict_code: fields.subdistrict_code, locality_code: fields.locality_code, role: fields.role})
    .toEqual({district_code: 'D001', subdistrict_code: 'S001', locality_code: 'L001', role: undefined});
  await expect(page).toHaveURL('/citizen/dashboard');

  await page.goto('/account/staff');
  await expect(page.locator('.account-main').getByRole('alert')).toContainText('You do not have access');
  await expect(page.getByRole('button', {name: 'Create staff account'})).toHaveCount(0);
  await page.goto('/account/security');
  const issue = page.getByRole('region', {name: 'Create recovery code'});
  await issue.getByLabel('Current password').fill(citizen.password);
  await issue.getByRole('button', {name: 'Create recovery code'}).click();
  await expect(issue.locator('code')).toBeVisible();
  const code = await issue.locator('code').innerText();
  await issue.getByRole('button', {name: 'Hide recovery code'}).click();

  const second = await context.newPage();
  await signIn(second, citizen.username, citizen.password, '/citizen/dashboard');
  await second.close();
  await page.reload();
  const revoke = page.getByRole('button', {name: /Revoke session/});
  await expect(revoke).toHaveCount(2);
  await revoke.first().click();
  await expect(revoke).toHaveCount(1);
  await expect(page.getByText('Session revoked.', {exact: true})).toBeVisible();
  await page.getByRole('button', {name: 'Sign out'}).click();
  await expect(page).toHaveURL('/login');

  await page.getByRole('link', {name: 'Forgot password?'}).click();
  await page.getByLabel('Recovery code', {exact: true}).fill(code);
  await page.getByLabel('New password', {exact: true}).fill(replacement);
  await page.getByLabel('Confirm password', {exact: true}).fill(replacement);
  await page.getByRole('button', {name: 'Reset password'}).click();
  await expect(page.getByRole('status')).toContainText('Password updated');
  await signIn(page, citizen.username, replacement, '/citizen/dashboard');
});

test('staff provisioning, portal access, expiry and existing officer compatibility', async ({page}) => {
  await signIn(page, fixture!.admin, fixture!.password, '/admin');
  await page.getByRole('link', {name: 'Staff provisioning'}).click();
  const staff = credentials();
  await page.getByLabel('Username', {exact: true}).fill(staff.username);
  await page.getByLabel('Email', {exact: true}).fill(staff.email);
  await page.getByLabel('New password', {exact: true}).fill(staff.password);
  await page.getByLabel('Confirm password', {exact: true}).fill(staff.password);
  await page.getByLabel('Staff role').selectOption('auditor');
  await page.getByText('Find a location across India', {exact: true}).click();
  await page.getByRole('searchbox').fill('D001');
  await page.getByRole('button', {name: /Nanded.*D001/}).click();
  await page.getByRole('button', {name: 'Create staff account', exact: true}).click();
  await expect(page.getByRole('status').filter({hasText: 'Staff account created'})).toBeVisible();
  await page.getByRole('link', {name: 'Account security'}).click();
  await page.getByRole('button', {name: 'Sign out'}).click();
  await expect(page).toHaveURL('/login');

  await signIn(page, staff.username, staff.password, '/auditor');
  await expect(page.getByRole('heading', {name: 'Auditor workspace'})).toBeVisible();
  await expect(page.getByRole('link', {name: 'Staff provisioning'})).toHaveCount(0);
  await page.evaluate(() => sessionStorage.setItem('nivaran_access_token_expiry', String(Date.now() - 1000)));
  await expect(page.getByText('Your session is no longer active. Sign in again.')).toBeVisible();
  await expect.poll(() => page.evaluate(() => sessionStorage.getItem('nivaran_access_token'))).toBeNull();

  await signIn(page, fixture!.officer, fixture!.password, '/officer');
  await expect(page.getByRole('heading', {name: 'Officer Command Center'})).toBeVisible();
  await expect(page.getByText('Demo Water Supply Officer', {exact: false}).first()).toBeVisible();
});

test('responsive language switching, geography pagination, reset, retry and stale request', async ({page}) => {
  await page.setViewportSize({width: 390, height: 844});
  await page.goto('/register');
  const language = page.locator('.account-utility select');
  for (const [locale, heading] of [['hi', 'नागरिक खाता बनाएं'], ['mr', 'नागरिक खाते तयार करा'], ['en', 'Create citizen account']]) {
    await language.selectOption(locale);
    await expect(page.locator('.account-shell')).toHaveAttribute('lang', locale);
    await expect(page.getByRole('heading', {name: heading})).toBeVisible();
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(390);
    if (locale === 'mr') await page.screenshot({path: test.info().outputPath('sign-up-marathi-mobile.png'), fullPage: true});
  }

  let fail = true;
  await page.route('**/geography/regions?*', async route => {
    if (fail) {
      fail = false;
      await route.fulfill({status: 503, json: {detail: 'Geographic reference database unavailable'}});
    } else {
      const url = new URL(route.request().url());
      url.searchParams.set('limit', '1');
      await route.continue({url: url.toString()});
    }
  });
  await page.locator('.geo-selector > details > summary').first().click();
  await expect(page.locator('.account-main').getByRole('alert')).toContainText('Geographic reference data is unavailable.');
  await page.getByRole('button', {name: 'Retry'}).click();
  await expect(page.getByText('Page 1 / 2')).toBeVisible();
  await page.getByRole('button', {name: 'Next', exact: true}).click();
  await expect(page.getByText('Page 2 / 2')).toBeVisible();
  await page.getByRole('combobox', {name: 'State or union territory'}).selectOption('1');
  await page.getByRole('combobox', {name: 'District', exact: true}).selectOption('10');
  await page.getByRole('combobox', {name: 'Subdistrict'}).selectOption('100');
  await page.getByRole('combobox', {name: 'Locality'}).selectOption('1000');
  await expect(page.getByText(/Location selected.*Nanded Town/)).toBeVisible();
  await page.screenshot({path: test.info().outputPath('geography-mobile.png'), fullPage: true});
  await page.getByRole('button', {name: 'Previous', exact: true}).click();
  await page.getByRole('combobox', {name: 'State or union territory'}).selectOption('2');
  await expect(page.getByRole('combobox', {name: 'District', exact: true})).toHaveValue('');
  await expect(page.getByRole('combobox', {name: 'Subdistrict'})).toHaveCount(0);

  let release!: () => void;
  const hold = new Promise<void>(resolve => {release = resolve;});
  await page.route('**/geography/search?query=Nanded&*', async route => {
    await hold;
    await route.continue().catch(() => {});
  });
  await page.getByText('Find a location across India', {exact: true}).click();
  const search = page.getByRole('searchbox');
  const oldRequest = page.waitForRequest(request => request.url().includes('/search?query=Nanded&'));
  await search.fill('Nanded');
  await oldRequest;
  await search.fill('zz-no-such-place');
  await expect(page.getByText('No locations found.').last()).toBeVisible();
  release();
  await expect(page.locator('.geo-search .geo-results')).toHaveCount(0);
});

test('local sample details create a real citizen and return to the requested filing form', async ({page}) => {
  await page.goto('/citizen');
  await page.locator('.citizen-entry a[href^="/register"]').click();
  const fill = page.getByRole('button', {name:'Fill sample details'});
  await fill.click();
  const username=page.locator('input[name="username"]');
  const identifier=await username.inputValue();
  expect(identifier).toMatch(/^visitor-/);
  await expect(page.locator('input[name="email"]')).toHaveValue(identifier+'@example.test');
  await fill.click();
  await expect(username).toHaveValue(identifier);
  const password=randomBytes(24).toString('hex');
  await page.getByLabel('New password',{exact:true}).fill(password);
  await page.getByLabel('Confirm password',{exact:true}).fill(password);
  const result=page.waitForResponse(r=>r.request().method()==='POST' && r.url().includes('/auth/register'));
  await page.getByRole('button',{name:'Create account',exact:true}).click();
  expect((await result).ok()).toBe(true);
  await expect(page).toHaveURL('/citizen');
  await expect(page.locator('textarea[name=description]')).toBeEditable();
  await page.screenshot({path:test.info().outputPath('sample-citizen.png')});
});
