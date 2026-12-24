import {api, register, signIn} from './fixture-accounts';
import {readFileSync} from 'node:fs';
import {expect, test} from '@playwright/test';

import {verifyRepair} from './verified-repair';
test.skip(!process.env.PHASE1_FIXTURE,'Run with the isolated synthetic FastAPI fixture.');
test.use({trace:'off',video:'off',screenshot:'off',actionTimeout:12000,
  launchOptions:{args:['--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream']}});

test('public navigation, citizen dashboard, easy and normal reporting through a verified receipt and corrective repair', async ({page,request,browser}) => {
  await verifyRepair({page,request,browser}, false);
});

test('Saathi creates an owner-only server draft and voice fallback leaves manual input available',async({page,context,request})=>{
  test.setTimeout(150000);
  const owner=await register(request);
  const helper=await register(request);
  await signIn(page,owner);
  await page.goto('/citizen');
  const saathi=page.getByRole('region',{name:'Saathi Assisted Filing'});
  await saathi.locator('summary').click();
  await saathi.locator('input[name=minutes]').fill('45');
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
  const cancel=helperPanel.getByRole('button',{name:'Cancel assistance'});
  await cancel.click();
  await expect(cancel).toHaveCount(0);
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
  const revise=async (text:string)=>{
    const ack=helperPage.waitForResponse(r=>r.url().endsWith('/draft') && r.request().method()==='POST');
    await helperPage.getByRole('button',{name:'Update assisted description'}).click();
    const response=await ack;
    expect(response.status()).toBe(200);
    expect((await response.json()).grievance_id).toBe(draft);
    await expect(helperPage.locator('textarea').first()).toHaveValue(text);
  };
  const update='A public water tap is leaking beside the synthetic school entrance.';
  await helperPage.locator('section[aria-labelledby=assisted-draft-result] textarea').fill(update);
  await revise(update);
  await helperPage.goto('/citizen');
  await helperPanel.locator('summary').click();
  await helperPanel.getByLabel('Helper consent ID').fill(consent);
  await helperPanel.getByRole('button',{name:'Help with a citizen’s draft',exact:true}).click();
  const revision=update+' The ground is wet.';
  await helperPage.locator('#complaint-description').fill(revision);
  await revise(revision);
  await saathi.getByRole('button',{name:'Check consent'}).click();
  await saathi.getByRole('link',{name:'Continue draft'}).click();
  await expect(page.getByRole('textbox',{name:'Describe the problem',exact:true})).toHaveValue(revision);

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
  await page.locator('section[aria-labelledby=citizen-receipt] a[href="/citizen/dashboard"]').click();
  await expect(page).toHaveURL('/citizen/dashboard');
  await page.goto('/citizen');
  await saathi.locator('summary').click();
  await saathi.getByLabel('Consent ID',{exact:true}).fill(consent);
  await saathi.getByRole('button',{name:'Check consent'}).click();
  const revoked=page.waitForResponse(r=>r.url().endsWith('/'+consent)&&r.request().method()==='DELETE');
  await saathi.getByRole('button',{name:'Revoke consent'}).click();
  expect((await revoked).ok()).toBe(true);
  await expect(saathi.getByText('Revoked',{exact:true})).toBeVisible();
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

test('draft pagination and recovery retain the selected server draft',async({page,request})=>{
  test.setTimeout(100000);
  await page.goto('/account/security');
  await page.locator('.v4-alert a[href="/portals"]').filter({hasText:/Sign in/i}).click();
  await expect(page).toHaveURL('/portals');
  const owner=await register(request);
  for(let i=0;i<6;i++){
    const saved=await request.post(api+'/api/grievances',{headers:{Authorization:'Bearer '+owner.token},
      data:{description:'Synthetic water tap number '+i+' is leaking outside the library.',category_id:'C003',broad_location:'Library gate '+i}});
    expect(saved.ok()).toBe(true);
  }
  await signIn(page,owner);
  await page.locator('a[href="#drafts"]').click();
  await expect(page).toHaveURL(/#drafts$/);
  const drafts=page.locator('section[aria-labelledby=drafts]');
  await expect(drafts.locator('li')).toHaveCount(5);
  const first=await drafts.locator('strong').first().innerText();
  await drafts.getByRole('button',{name:'Next'}).click();
  await expect(drafts.locator('li')).toHaveCount(1);
  await drafts.getByRole('button',{name:'Previous'}).click();
  await expect(drafts.locator('strong').first()).toHaveText(first);
  await page.route('**/api/grievances/'+first,r=>r.abort(),{times:1});
  await drafts.locator('a').first().click();
  await page.getByRole('button',{name:'Retry',exact:true}).click();
  await expect(page.locator('#complaint-description')).toHaveValue(/Synthetic water tap/);
  await page.goto('/citizen/dashboard');
  await page.locator('.action-desk a[href="/citizen/setu"]').click();
  await expect(page).toHaveURL('/citizen/setu');
});
