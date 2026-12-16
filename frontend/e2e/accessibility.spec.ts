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
  await page.locator('.service-access a[href="/portals"]').click();
  await expect(page.locator('.portal-picker a')).toHaveCount(4);
  await page.locator(`.portal-picker a[href="/login?portal=${portal}"]`).click();
  await expect(page.getByRole('link', {name: 'Change portal'})).toBeVisible();
  await expect(page).toHaveURL('/login?portal=' + portal);
  await page.screenshot({path: test.info().outputPath(portal + '-login.png')});
  if (portal !== 'citizen') {
    await expect(page.getByText(/Staff accounts are provisioned/)).toBeVisible();
    await expect(page.locator('.account-main a[href="/register"]')).toHaveCount(0);
  }
  await page.setViewportSize({width:390,height:844});
  await page.screenshot({path:test.info().outputPath(portal+'-login-mobile.png'),fullPage:true});
  await page.setViewportSize({width:1280,height:800});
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

  for (const [name, path] of Object.entries({landing: '/', portals:'/portals', login: '/login', register: '/register'})) {
    await page.goto(path, {waitUntil: 'networkidle'});
    await page.screenshot({path: test.info().outputPath(name + '.png'),fullPage:true});
  }
  for (const portal of portals) {
    const portalPage = portal.name === 'citizen' ? page : await context.newPage();
    await login(portalPage, portal.username, portal.name === 'auditor' ? password : fixture!.password, portal.path, portal.apiPath);
    await portalPage.waitForLoadState('networkidle');
    await portalPage.screenshot({path: test.info().outputPath(portal.name + '.png')});
    await portalPage.setViewportSize({width: 768, height: 1024});
    await portalPage.screenshot({path: test.info().outputPath(portal.name + '-tablet.png')});
    expect(await portalPage.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(768);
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
    // Expire only this isolated synthetic session, after recording dashboard accessibility.
    const revoked=await portalPage.evaluate(async endpoint=>{
      const token=sessionStorage.getItem('nivaran_access_token');
      const response=await fetch(endpoint+'/api/auth/logout',{method:'POST',headers:{Authorization:'Bearer '+token}});
      sessionStorage.setItem('nivaran_access_token_expiry',String(Date.now()-1000));
      return response.ok;
    },api);
    expect(revoked).toBe(true);
    await portalPage.reload();
    await expect.poll(()=>portalPage.evaluate(()=>sessionStorage.getItem('nivaran_access_token')===null)).toBe(true);
    await expect(portalPage.getByRole('button',{name:/^(Sign out|Logout)$/i}).first()).toBeHidden();
    console.log(portal.name,'revocation and local expiry passed');
    if (portalPage !== page) await portalPage.close();
  }

  writeFileSync(test.info().outputPath('axe-accessibility.json'), JSON.stringify(findings, null, 2));
  const blocking = findings.flatMap(item => item.violations
    .filter(violation => violation.impact === 'critical' || violation.impact === 'serious')
    .map(violation => ({portal: item.portal, ...violation})));
  expect(blocking, JSON.stringify(blocking, null, 2)).toEqual([]);
});

test('public routes, keyboard shortcuts and localized Easy Mode', async ({page}) => {
  test.setTimeout(180000);
  const errors: string[] = [];
  page.on('pageerror', error => errors.push(error.name));
  page.on('console', message => { if (message.type() === 'error') errors.push('console error'); });
  page.on('response', response => {
    if (response.status() >= 400) errors.push(new URL(response.url()).pathname);
  });
  for (const route of ['/', '/portals', '/help', '/about', '/how-it-works', '/setu', '/track', '/login', '/register', '/account/recovery']) {
    await page.goto(route, {waitUntil:'networkidle'});
    await expect(page.locator('main').first()).toBeVisible();
    for (const width of [1280,768,390]) {
      await page.setViewportSize({width,height:844});
      expect.soft(await page.evaluate(() => document.documentElement.scrollWidth), route).toBeLessThanOrEqual(width);
      // Resize may replace srcset candidates or remount lazy images. Check the
      // live nodes on every attempt and report the exact assets still missing.
      await expect.poll(async () => page.evaluate(async () => {
        const images=Array.from(document.images);
        for (const image of images) {
          if (!image.naturalWidth) image.scrollIntoView({block:'center',behavior:'instant'});
          await image.decode().catch(()=>{});
        }
        window.scrollTo({top:0,behavior:'instant'});
        await new Promise<void>(resolve=>requestAnimationFrame(()=>resolve()));
        const missing:string[]=[];
        for (const image of Array.from(document.images)) {
          try { await image.decode(); } catch { missing.push(image.currentSrc||image.src); }
          if (!image.complete || !image.naturalWidth) missing.push(image.currentSrc||image.src);
        }
        return missing;
      }), {message:route+' at '+width,timeout:20000}).toEqual([]);
    }
    await page.screenshot({path:test.info().outputPath((route.slice(1).replace('/','-') || 'home')+'-mobile.png')});
    const scan = await new AxeBuilder({page}).withTags(['wcag2a','wcag2aa','wcag21a','wcag21aa']).analyze();
    expect.soft(scan.violations.filter(v => ['critical','serious'].includes(v.impact || '')).map(v => [v.id,v.nodes.map(n=>n.target)]),route).toEqual([]);
  }
  await page.goto('/', {waitUntil:'networkidle'});
  await page.keyboard.press('Tab');
  await expect(page.locator('.skip-content')).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(page.locator('#service-content')).toBeFocused();
  await page.locator('.service-menu').click();
  await expect(page.locator('#public-navigation')).toBeVisible();
  await page.locator('.service-menu').click();
  await expect(page.locator('.public-shortcut')).toHaveCount(4);
  await page.locator('.service-tools button[aria-pressed]').press('Enter');
  await expect(page.locator('.easy-tile')).toHaveCount(4);
  for (const locale of ['hi','mr','en']) {
    await page.locator('.service-tools select').selectOption(locale);
    await expect(page.locator('html')).toHaveAttribute('lang',locale);
    expect.soft(await page.evaluate(() => document.documentElement.scrollWidth), locale).toBeLessThanOrEqual(390);
    await page.screenshot({path:test.info().outputPath('easy-'+locale+'.png'),fullPage:true});
  }
  await page.locator('.easy-tile[href="/track#verification"]').press('Enter');
  await expect(page.locator('#verification')).toBeVisible();
  for (const id of ['privacy','accessibility']) {
    await page.locator('footer a[href="/help#'+id+'"]').press('Enter');
    await expect(page.locator('#'+id)).toBeVisible();
  }
  expect(errors).toEqual([]);
});
