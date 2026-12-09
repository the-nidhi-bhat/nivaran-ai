import {randomBytes} from 'node:crypto';
import {readFileSync} from 'node:fs';
import {expect, test, type APIRequestContext, type Page} from '@playwright/test';

const api = 'http://127.0.0.1:8124';
test.skip(!process.env.PHASE1_FIXTURE,'Run with the isolated synthetic FastAPI fixture.');
test.use({trace:'off',video:'off',screenshot:'off',actionTimeout:12000,
  launchOptions:{args:['--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream']}});

async function register(request:APIRequestContext,district_code?:string){
  const username='citizen-qa-'+randomBytes(5).toString('hex');
  const password=randomBytes(24).toString('hex');
  const res=await request.post(api+'/api/auth/register',{data:{username,password,email:username+'@example.test',district_code}});
  expect(res.status()).toBe(201);
  const row=await res.json();
  return {username,password,id:row.user.user_id,token:row.access_token};
}

async function signIn(page:Page, account:{username:string;password:string}){
  await page.goto('/login');
  await page.getByLabel('Username or email').fill(account.username);
  await page.getByLabel('Password',{exact:true}).fill(account.password);
  await page.getByRole('button',{name:'Sign in',exact:true}).click();
  await expect(page).toHaveURL('/citizen/dashboard');
  await expect(page.getByRole('heading',{name:'Citizen dashboard'})).toBeVisible();
}

test('public navigation, citizen dashboard, easy and normal reporting through a verified receipt and corrective repair',async({page,request,browser})=>{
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
  await complaint.fill('The public water tap has been dry since last Tuesday.');
  await page.getByLabel('Allow advisory analysis of this sample complaint').check();
  const advice=page.waitForResponse(response=>new URL(response.url()).pathname==='/api/intake/draft', {timeout:30000});
  await page.getByRole('button',{name:/Analyze/}).click();
  expect((await advice).status()).toBe(200);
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
  await page.getByRole('button',{name:'Normal Mode',exact:true}).click();
  await expect(complaint).toHaveValue('The public water tap has been dry since last Tuesday.');
  await page.locator('.citizen-tools select').selectOption('hi');
  await expect(page.locator('textarea[name=description]')).toHaveValue('The public water tap has been dry since last Tuesday.');
  await page.locator('.citizen-tools select').selectOption('en');
  await page.getByRole('button',{name:'Continue',exact:true}).click();
  await expect(page.getByText('Original complaint',{exact:true})).toBeVisible();
  await page.getByRole('button',{name:'Edit details',exact:true}).click();
  await complaint.fill('The public water tap beside the school has been dry since Tuesday.');
  await page.getByRole('button',{name:'Continue',exact:true}).click();
  const created=page.waitForResponse(response=>new URL(response.url()).pathname==='/api/grievances' && response.request().method()==='POST');
  await page.getByRole('button',{name:'Save draft and continue',exact:true}).click();
  const draft=await created;
  expect(draft.status()).toBe(201);
  expect(draft.request().postDataJSON().district_code).toBe('D001');
  const ref=(await draft.json()).grievance_id;
  const submit=page.getByRole('button',{name:'Confirm and submit',exact:true});
  await expect(submit).toBeDisabled();
  let confirmCount=0;
  page.on('request',request=>{if(new URL(request.url()).pathname.endsWith('/confirm')&&request.method()==='POST') confirmCount++;});
  await page.locator('#citizen-review').locator('..').getByRole('checkbox').check();
  const confirmed=page.waitForResponse(response=>new URL(response.url()).pathname.endsWith('/confirm'));
  await submit.evaluate(button=>{(button as HTMLButtonElement).click();(button as HTMLButtonElement).click();});
  expect((await confirmed).status()).toBe(200);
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
      await officer.getByRole('button', {name: 'Record evidence metadata', exact: true}).click();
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
    await officer.reload();
    await officer.locator('.command-sidebar nav').getByRole('link', {name: 'Human review', exact: true}).click();
    await officer.getByRole('combobox', {name: 'Select grievance'}).selectOption(ref);
    await officer.getByRole('combobox', {name: 'Human decision', exact: true}).selectOption('approve');
    await officer.getByLabel('Reason', {exact: true}).fill('Citizen dispute confirmed. Authorize corrective repair.');
    const review = officer.waitForResponse(r => r.url().endsWith('/review') && r.request().method() === 'POST');
    await officer.getByRole('button', {name: 'Record human decision'}).click();
    expect((await review).status()).toBe(200);
    await recordRepair('Synthetic second repair restored the school water supply.');
    const secondOrder = await verdict(true);
    expect(firstOrder).toBeTruthy();
    expect(secondOrder).toBeTruthy();
    expect(secondOrder).not.toBe(firstOrder);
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
});

test('Saathi creates an owner-only server draft and voice fallback leaves manual input available',async({page,context,request})=>{
  test.setTimeout(90000);
  const owner=await register(request);
  const helper=await register(request);
  await signIn(page,owner);
  await page.goto('/citizen');
  const saathi=page.getByRole('region',{name:'Saathi Assisted Filing'});
  await saathi.locator('summary').click();
  await saathi.getByLabel('Helper account ID').fill(String(helper.id));
  await saathi.getByLabel('Allow clarification on the assisted draft').check();
  await saathi.getByLabel(/My helper may prepare one routine draft/).check();
  const granted=page.waitForResponse(response=>new URL(response.url()).pathname==='/api/saathi/consents');
  await saathi.getByRole('button',{name:'Grant consent'}).click();
  const grant=await granted;
  expect(grant.status()).toBe(201);
  const consent=(await grant.json()).consent_id;
  const helperPage=await context.newPage();
  await signIn(helperPage,helper);
  await helperPage.goto('/citizen');
  const helperPanel=helperPage.getByRole('region',{name:'Saathi Assisted Filing'});
  await helperPanel.locator('summary').click();
  await helperPanel.getByLabel('Helper consent ID').fill(consent);
  await helperPanel.getByRole('button',{name:'Help with a citizen’s draft',exact:true}).click();
  await helperPage.getByRole('textbox',{name:'Describe the problem',exact:true}).fill('A public water tap is leaking in the synthetic test locality.');
  await helperPage.getByRole('combobox',{name:'Suggested category',exact:true}).selectOption('C003');
  await helperPage.getByLabel('Incident landmark or description').fill('Sample civic landmark');
  await helperPage.getByRole('button',{name:'Continue',exact:true}).click();
  const saved=helperPage.waitForResponse(response=>new URL(response.url()).pathname.endsWith('/draft')&&response.request().method()==='POST');
  await helperPage.getByRole('button',{name:'Save assisted draft',exact:true}).click();
  const outcome=await saved;
  expect(outcome.status()).toBe(200);
  const draft=(await outcome.json()).grievance_id;
  await expect(helperPage.getByRole('button',{name:'Confirm and submit',exact:true})).toHaveCount(0);
  expect((await request.post(api+`/api/grievances/${draft}/confirm`,{headers:{Authorization:'Bearer '+helper.token},data:{}})).status()).toBe(403);
  await saathi.getByRole('button',{name:'Check consent'}).click();
  await saathi.getByRole('link',{name:'Continue draft'}).click();
  await expect(page.getByRole('textbox',{name:'Describe the problem',exact:true})).toHaveValue(/public water tap/);

  await page.locator('#voice-reporting summary').click();
  const voice=page.locator('.voice-box');
  await voice.getByRole('button',{name:'Record',exact:true}).click();
  await expect(voice.getByRole('button',{name:'Stop',exact:true})).toBeVisible();
  await expect(voice.getByText(/Recording duration.*1 s/)).toBeVisible();
  await voice.getByRole('button',{name:'Stop',exact:true}).click();
  await expect(voice.locator('audio')).toBeVisible();
  await page.route('**/api/voice/transcribe',route=>route.abort());
  await voice.getByRole('checkbox').check();
  await voice.getByRole('button',{name:/Transcribe/i}).click();
  await expect(voice.getByRole('alert')).toBeVisible();
  await expect(page.getByRole('textbox',{name:'Describe the problem',exact:true})).toBeEditable();
  await page.getByRole('button',{name:'Continue',exact:true}).click();
  await page.getByRole('button',{name:'Save draft and continue',exact:true}).click();
  await page.getByRole('checkbox',{name:/I checked the details/}).check();
  await page.getByRole('button',{name:'Confirm and submit',exact:true}).click();
  await expect(page.getByRole('heading',{name:'Submission receipt',exact:true})).toBeVisible();
  await expect(page.getByText(draft,{exact:true})).toBeVisible();
});

test('staff roles cannot load the citizen workspace or dashboard endpoint',async({page,request})=>{
  const fixture=JSON.parse(readFileSync(process.env.PHASE1_FIXTURE!,'utf8'));
  await page.goto('/login');
  await page.getByLabel('Username or email').fill(fixture.officer);
  await page.getByLabel('Password',{exact:true}).fill(fixture.password);
  await page.getByRole('button',{name:'Sign in',exact:true}).click();
  await expect(page).toHaveURL('/officer');
  const token=await page.evaluate(()=>sessionStorage.getItem('nivaran_access_token'));
  expect((await request.get(api+'/api/citizen/dashboard',{headers:{Authorization:'Bearer '+token}})).status()).toBe(403);
  await page.goto('/citizen');
  await expect(page.getByText('You do not have access to this portal.')).toBeVisible();
});
