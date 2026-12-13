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
