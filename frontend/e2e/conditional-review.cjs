// Run against the disposable --expanded-controls fixture and a production build on port 3100.
const {chromium,expect}=require('@playwright/test');
const fs=require('node:fs');
const seed=JSON.parse(fs.readFileSync(process.argv[2],'utf8'));
const baseURL='http://127.0.0.1:3100';
(async()=>{
 const browser=await chromium.launch({executablePath:'C:/Program Files/BraveSoftware/Brave-Browser/Application/brave.exe'});
 const done=id=>console.log('UI-'+id+' conditional effect passed');
 try{
  const run=async(role,username,exercise)=>{
   const ctx=await browser.newContext({baseURL,viewport:{width:1440,height:930},reducedMotion:'reduce'});
   try{
    const p=await ctx.newPage();p.setDefaultTimeout(90000);
    await p.goto('/login');await p.locator('[name=identifier]').fill(username);
    await p.locator('input[name=password]').fill(seed.password);
    await p.locator('form button[type=submit]').click();await p.waitForURL('/'+role);
    await exercise(p);
   }catch(err){
    console.log(role,err.name,err.stack.split('\n').filter(s=>s.includes('conditional-review')).slice(0,2));
    process.exitCode=1;
   }finally{await ctx.close()}
  };
  const capture=async(p,name)=>{
    await p.screenshot({path:'../reports/product-completion/closure/conditional/'+name+'.png',mask:[p.locator('input[type=password]')]});
  };
  const button=(page,name)=>page.getByRole('button',{name,exact:true});
  const nav=(p,name)=>button(p.locator('.admin-sidebar'),name).press('Enter');
  const pages=async(box,n)=>{
   const first=box.locator('tbody tr').first();
   const value=await first.innerText();
   await button(box,'Next').click();await expect.poll(()=>first.innerText()).not.toBe(value);done(n);
   await button(box,'Previous').click();await expect.poll(()=>first.innerText()).toBe(value);done(n-1);
  };
  if(!process.argv.includes('--grouping-only')){
  await run('admin',seed.admin,async p=>{
   await nav(p,'User and Officer Management');
   const row=p.getByRole('row').filter({hasText:'fixture-regional-admin'});
   await row.locator('summary').press('Enter');
   const role=row.locator('input[name=delegated_roles]').first();
   await role.check();await expect(role).toBeChecked();await role.uncheck();await expect(role).not.toBeChecked();done(151);
   const limit=row.locator('input[name=limit]');
   await limit.fill('2');await expect(limit).toHaveValue('2');done(152);await capture(p,'staff-delegation');
   await nav(p,'Grievance Management');
   await pages(p.getByRole('region',{name:'Regional grievance register'}).filter({has:p.getByRole('searchbox')}),178);
  });
  await run('auditor','fixture-auditor',async p=>{
   await nav(p,'SLA and Escalation Audit');
   await pages(p.locator('section[aria-labelledby=audit-overdue]'),230);await capture(p,'overdue');
  });
  await run('officer',seed.officer,async p=>{
   await p.locator('.command-sidebar a[href="#work-orders"]').click();
   await p.getByRole('combobox',{name:'Select grievance'}).selectOption(seed.evidenceCase);
   await p.getByLabel('Evidence caption',{exact:true}).fill('Synthetic unsent test of recovery from a lost connection.');
   await p.route('**/api/officer/work-orders/**/evidence',r=>r.abort(),{times:1});
   await button(p,'Record evidence metadata').click();
   const reload=button(p.locator('.operational-workspace'),'Refresh workspace');
   await expect(reload).toBeVisible();await capture(p,'work-order-retry');
   const refreshed=p.waitForResponse(r=>r.url().includes('/api/officer/')&&r.ok());
   await reload.click();await refreshed;done(399);
  });
  }
  if(!process.argv.includes('--skip-grouping'))await run('officer',seed.officer,async p=>{
   await p.locator('.command-sidebar a[href="#radar"]').click();
   const radar=p.locator('#radar');
   for(let attempt=0;attempt<3;attempt++){
    try{await expect(radar).toContainText('MULTILINGUAL_E5_REVIEW_CANDIDATES',{timeout:25000});break}
    catch(error){
     console.log('Synthetic radar state', (await radar.innerText()).slice(0,220));
     const retry=radar.getByRole('button',{name:/^(Retry|Try again|Refresh results)$/i}).first();
     if(attempt===2)throw error;
     if(await retry.isVisible())await retry.click();
    }
   }
   await capture(p,'incident-loaded');
   const candidate=p.locator('.operation-candidate').filter({has:p.locator('textarea:enabled')}).first();
   const reason=candidate.locator('textarea');
   await reason.fill('Two synthetic reports identify the same water pipe beside the library.');
   await expect(reason).toHaveValue(/Two synthetic reports/);done(348);await capture(p,'incident-candidate');
   await button(candidate,'Approve group').click();
   const link=p.getByRole('button',{name:/Open incident .*INC-/}).first();
   await expect(link).toBeVisible();done(347);
   const incident=(await link.innerText()).match(/INC-[a-f0-9]+/i)[0];
   await expect(p.getByRole('heading',{name:incident,exact:true})).toBeVisible();
   const manual=p.locator('#radar').getByRole('textbox',{name:'Incident ID',exact:true});
   await manual.fill('INC-UNAVAILABLE');
   await p.locator('#radar').getByRole('button',{name:'Open incident',exact:true}).click();
   await expect(p.getByRole('heading',{name:incident,exact:true})).toHaveCount(0);
   await link.click();
   await expect(p.getByRole('heading',{name:incident,exact:true})).toBeVisible();done(350);await capture(p,'incident-reopened');
  });
  if(!process.argv.includes('--grouping-only'))await run('officer',seed.officer,async p=>{
   const credit=p.locator('.command-banner a');
   const url=await credit.getAttribute('href');
   const response=p.waitForResponse(r=>r.url()===url);
   await credit.click();const status=(await response).status();console.log('commons',status);
   expect(status).toBe(200);done(377);
  });
 }finally{await browser.close()}
})().catch(err=>{console.error(err.name);process.exitCode=1});
