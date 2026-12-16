import {readFileSync} from 'node:fs';
import {expect, test, type PlaywrightTestArgs, type PlaywrightWorkerArgs} from '@playwright/test';
import {api, register, signIn} from './fixture-accounts';

export async function verifyRepair({page, request, browser}: Pick<PlaywrightTestArgs & PlaywrightWorkerArgs, 'page'|'request'|'browser'>, regionalReview: boolean) {
  test.setTimeout(180000);
  await page.setViewportSize({width:1440,height:1000});
  await page.goto('/');
  await expect(page.getByRole('heading',{name:'Report. Resolve. Verify.'})).toBeVisible();
  await expect(page.getByRole('heading',{name:'ProofLock',exact:true})).toBeVisible();
  await expect(page.getByRole('heading',{name:'Trust Trail',exact:true})).toHaveCount(1);
  await page.screenshot({path:test.info().outputPath('citizen-home-desktop.png')});
  await page.getByRole('link',{name:'Learn How It Works'}).click();
  await expect(page).toHaveURL('/how-it-works');
  await page.getByRole('link',{name:'Sign up',exact:true}).click();
  await expect(page).toHaveURL('/register');
  await page.goto('/citizen');
  await expect(page.getByText('Sign in to continue.')).toBeVisible();

  const owner=await register(request,'D002');
  await signIn(page,owner);
  await expect(page.getByRole('region',{name:'Registered residential location'})).toContainText('D002');
  await page.getByRole('link',{name:'Report New Grievance'}).click();
  await page.getByRole('button',{name:'Easy Mode',exact:true}).last().click();
  const complaint=page.getByRole('textbox',{name:'Describe the problem',exact:true});
  await page.screenshot({path:test.info().outputPath('filing.png'),fullPage:true});
  await complaint.fill('The public water tap has been dry for 3 days.');
  await page.getByLabel('Allow advisory analysis of this sample complaint').check();
  // Hold one advisory call long enough to exercise cancellation before any model runs.
  let release!:()=>void;
  const held=new Promise<void>(resolve=>{release=resolve});
  await page.route('**/api/intake/draft',async route=>{await held;await route.abort().catch(()=>{});},{times:1});
  const pending=page.waitForRequest(r=>r.url().endsWith('/api/intake/draft')&&r.method()==='POST');
  await page.getByRole('button',{name:/Analyze/}).click();
  await pending;
  try {
    await page.getByRole('button',{name:'Stop analysis'}).click();
    await expect(page.getByText(/Analysis stopped/)).toBeVisible();
    await expect(complaint).toHaveValue('The public water tap has been dry for 3 days.');
  } finally { release(); }
  const advice=page.waitForResponse(response=>new URL(response.url()).pathname==='/api/intake/draft', {timeout:30000});
  await page.getByRole('button',{name:/Analyze/}).click();
  expect((await advice).status()).toBe(200);
  await expect(page.getByText(/Check these details.*for 3 days/)).toBeVisible();
  const prepared=(await (await advice).json()).editable_draft;
  await page.getByRole('button',{name:'Apply prepared draft'}).click();
  await expect(complaint).toHaveValue(prepared.description);
  await complaint.fill('The public water tap has been dry for 3 days.');
  await page.getByLabel('Your clarification').fill('Please record that the tap is near the school entrance.');
  const clarified=page.waitForResponse(response=>new URL(response.url()).pathname==='/api/intake/clarify');
  await page.getByRole('button',{name:'Update draft',exact:true}).click();
  expect((await clarified).status()).toBe(200);

  const search=page.getByText('Find a location across India',{exact:true});
  await search.click();
  await page.getByRole('searchbox',{name:'Search by name or code'}).fill('D001');
  await page.getByRole('button',{name:/Nanded.*D001/}).click();
  await page.getByRole('combobox',{name:'Suggested category',exact:true}).selectOption('C003');
  await page.getByLabel('Incident landmark or description').fill('Public tap by the school entrance');
  if (regionalReview) {
    const file=page.getByLabel(/Optional private evidence/);
    await file.setInputFiles({name:'oversized.pdf',mimeType:'application/pdf',buffer:Buffer.alloc(2097153)});
    await expect(file).toHaveAttribute('aria-invalid','true');
    await file.setInputFiles({name:'sample.pdf',mimeType:'application/pdf',buffer:Buffer.from('%PDF-1.4\n1 0 obj\n<<>>\nendobj\n%%EOF')});
    await expect(file).toHaveAttribute('aria-invalid','false');
  }
  await page.getByRole('button',{name:'Normal Mode',exact:true}).click();
  await expect(complaint).toHaveValue('The public water tap has been dry for 3 days.');
  await page.locator('.citizen-tools select').selectOption('hi');
  await expect(page.locator('textarea[name=description]')).toHaveValue('The public water tap has been dry for 3 days.');
  await page.locator('.citizen-tools select').selectOption('en');
  await page.getByRole('button',{name:'Continue',exact:true}).click();
  await expect(page.getByText('Original complaint',{exact:true})).toBeVisible();
  await page.getByRole('button',{name:'Edit details',exact:true}).click();
  await complaint.fill('The public water tap beside the school has been dry since Tuesday.');
  await page.getByRole('button',{name:'Continue',exact:true}).click();
  const attachmentSaved=regionalReview ? page.waitForResponse(r=>r.url().includes('/api/private-evidence/cases/') && r.request().method()==='POST') : undefined;
  const created=page.waitForResponse(response=>new URL(response.url()).pathname==='/api/grievances' && response.request().method()==='POST');
  await page.getByRole('button',{name:'Save draft and continue',exact:true}).click();
  const draft=await created;
  expect(draft.status()).toBe(201);
  expect(draft.request().postDataJSON().district_code).toBe('D001');
  const ref=(await draft.json()).grievance_id;
  if(attachmentSaved){
    const saved=await attachmentSaved;
    expect(saved.status()).toBe(201);
    expect(new URL(saved.url()).pathname).toBe('/api/private-evidence/cases/'+ref);
    await expect(page.getByText('Private evidence saved.',{exact:true})).toBeVisible();
  }
  const submit=page.getByRole('button',{name:'Confirm and submit',exact:true});
  await expect(submit).toBeDisabled();
  let confirmCount=0;
  page.on('request',request=>{if(new URL(request.url()).pathname.endsWith('/confirm')&&request.method()==='POST') confirmCount++;});
  await page.locator('#citizen-review').locator('..').getByRole('checkbox').check();
  const confirmed=page.waitForResponse(response=>new URL(response.url()).pathname.endsWith('/confirm'));
  await submit.evaluate(button=>{(button as HTMLButtonElement).click();(button as HTMLButtonElement).click();});
  expect((await confirmed).status()).toBe(200);
  expect((await (await confirmed).json()).status).toBe('ASSIGNED');
  await expect(page.getByRole('heading',{name:'Submission receipt',exact:true})).toBeVisible();
  await expect(page.getByText(ref,{exact:true})).toBeVisible();
  expect(confirmCount).toBe(1);
  await page.screenshot({path:test.info().outputPath('citizen-receipt-desktop.png'),fullPage:true});
  await page.getByRole('link',{name:'Track grievance',exact:true}).click();
  await expect(page).toHaveURL('/track?case='+ref);
  await page.locator('form').getByRole('button').first().click();
  await expect(page.getByRole('heading',{name:ref,exact:true})).toBeVisible();

  const fixture = JSON.parse(readFileSync(process.env.PHASE1_FIXTURE!, 'utf8'));
  const officer = await browser.newPage({viewport: {width: 1672, height: 941}});
  try {
    await officer.goto(new URL('/login', page.url()).href);
    await officer.getByLabel('Username or email').fill(fixture.officer);
    await officer.getByLabel('Password', {exact: true}).fill(fixture.password);
    await officer.getByRole('button', {name: 'Sign in', exact: true}).click();
    await officer.waitForURL('**/officer');

    const openWork = async () => {
      await officer.locator('.command-sidebar nav').getByRole('link', {name: 'Work Orders', exact: true}).click();
      await officer.getByRole('combobox', {name: 'Select grievance'}).selectOption(ref);
      await expect(officer.locator('.operational-workspace')).toContainText(ref);
    };
    const fileBytes = Buffer.from('%PDF-1.4\n1 0 obj\n<<>>\nendobj\n%%EOF');
    let attachment: {evidence_id: string; version: number};
    const recordRepair = async (caption: string) => {
      await openWork();
      await officer.getByLabel('Resolution evidence file').setInputFiles({
        name: 'repair.pdf', mimeType: 'application/pdf', buffer: fileBytes,
      });
      const upload = officer.waitForResponse(r => new URL(r.url()).pathname === '/api/private-evidence/cases/' + ref);
      await officer.getByRole('button', {name: 'Upload resolution evidence', exact: true}).click();
      const uploaded = await upload;
      expect(uploaded.status()).toBe(201);
      attachment = await uploaded.json();
      await officer.getByLabel('Evidence caption', {exact: true}).fill(caption);
      await officer.getByRole('button', {name: 'Record evidence metadata', exact: true}).click({timeout:30000});
      await expect(officer.getByText(caption, {exact: true}).first()).toBeVisible();
      await officer.getByLabel('Completion note', {exact: true}).fill(caption);
      const completed = officer.waitForResponse(r => r.url().endsWith('/complete') && r.request().method() === 'POST');
      await officer.getByRole('button', {name: 'Record completion assertion', exact: true}).click();
      expect((await completed).status()).toBe(200);
    };
    const verdict = async (resolved: boolean) => {
      await page.reload();
      await page.locator('form').getByRole('button').first().click();
      await expect(page.getByRole('heading', {name: 'Has your problem been fixed?'})).toBeVisible();
      await expect(page.getByText(resolved ? /Synthetic second repair restored/ : /Synthetic first repair at/).first()).toBeVisible();
      await page.screenshot({path:test.info().outputPath(resolved?'corrected.png':'prooflock.png'),fullPage:true});
      const filePath = '/api/private-evidence/' + attachment.evidence_id + '/versions/' + attachment.version;
      const downloaded = page.waitForResponse(r => new URL(r.url()).pathname === filePath && new URL(r.url()).searchParams.get('download') === 'true');
      await page.getByRole('button', {name: /Download evidence/}).last().click();
      const documentResponse = await downloaded;
      expect(documentResponse.status()).toBe(200);
      expect(await documentResponse.body()).toEqual(fileBytes);
      const other = await register(request);
      const denied = await request.get(api + filePath + '?download=true', {headers: {Authorization: 'Bearer ' + other.token}});
      expect(denied.status()).toBe(403);
      await page.getByRole('button', {name: resolved ? 'Yes, my problem is fixed' : 'No, my problem is still unresolved', exact: true}).click();
      if (!resolved) await page.getByLabel(/Explanation/).fill('The school tap still has no water.');
      await page.getByRole('checkbox', {name: /I confirm this response is accurate/}).check();
      const response = page.waitForResponse(r => r.url().endsWith('/feedback') && r.request().method() === 'POST');
      await page.getByRole('button', {name: 'Confirm my response', exact: true}).click();
      const feedback = await response;
      expect(feedback.status()).toBe(200);
      expect(new URL(feedback.url()).pathname).toBe('/api/grievances/' + ref + '/feedback');
      expect((await feedback.json()).status).toBe(resolved ? 'CLOSED' : 'REOPENED');
      return feedback.request().postDataJSON().work_order_id;
    };

    await recordRepair('Synthetic first repair at the school tap.');
    const firstOrder = await verdict(false);
    if (regionalReview) {
      const login = await request.post(api + '/api/auth/login', {
        data: {identifier: fixture.admin, password: fixture.password},
      });
      expect(login.status()).toBe(200);
      const headers = {Authorization: 'Bearer ' + (await login.json()).access_token};
      const command = (action: string) => request.post(api + '/api/agent/run', {
        headers, data: {action, payload: {grievance_id: ref, reason: 'Authorized corrective review after citizen dispute.'}},
      });
      expect((await command('clear_dispute')).status()).toBe(200);
      expect((await command('approve_review')).status()).toBe(200);
      expect((await command('clear_dispute')).status()).toBe(409);
      await officer.reload();
    } else {
      await officer.reload();
      await officer.locator('.command-sidebar nav').getByRole('link', {name: 'Human review', exact: true}).click();
      await officer.getByRole('combobox', {name: 'Select grievance'}).selectOption(ref);
      await officer.getByRole('combobox', {name: 'Human decision', exact: true}).selectOption('approve');
      await officer.getByLabel('Reason', {exact: true}).fill('Citizen dispute confirmed. Authorize corrective repair.');
      const review = officer.waitForResponse(r => r.url().endsWith('/review') && r.request().method() === 'POST');
      await officer.getByRole('button', {name: 'Record human decision'}).click();
      expect((await review).status()).toBe(200);
    }
    await recordRepair('Synthetic second repair restored the school water supply.');
    const secondOrder = await verdict(true);
    expect(firstOrder).toBeTruthy();
    expect(secondOrder).toBeTruthy();
    expect(secondOrder).not.toBe(firstOrder);
    const readback = await request.get(api + '/api/grievances/' + ref, {
      headers: {Authorization: 'Bearer ' + owner.token},
    });
    expect(readback.status()).toBe(200);
    expect((await readback.json()).status).toBe('CLOSED');
  } finally {
    await officer.close();
  }

  await page.goto('/citizen/dashboard');
  for(const width of [320,390,768,1440]){
    await page.setViewportSize({width,height:844});
    await expect(page.getByRole('heading',{name:'Citizen dashboard'})).toBeVisible();
    expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBe(width);
  }
  await page.setViewportSize({width:390,height:844});
  const language=page.locator('.citizen-tools select');
  for(const [value,label] of [['hi','नागरिक डैशबोर्ड'],['mr','नागरिक डॅशबोर्ड'],['en','Citizen dashboard']]){
    await language.selectOption(value);
    await expect(page.getByRole('heading',{name:label,exact:true})).toBeVisible();
    if(value==='mr') await page.screenshot({path:test.info().outputPath('citizen-dashboard-mobile.png'),fullPage:true});
  }
  await page.evaluate(()=>sessionStorage.setItem('nivaran_access_token_expiry',String(Date.now()-1000)));
  await expect(page.getByText('Your session is no longer active. Sign in again.')).toBeVisible();
  return ref;
}
