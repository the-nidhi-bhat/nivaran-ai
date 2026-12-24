const {chromium,expect}=require('@playwright/test');
const fs=require('node:fs'),path=require('node:path');
const dir=path.resolve('../reports/acceptance-run/probe27');
const fixture=process.env.PHASE1_FIXTURE||fs.readFileSync(path.join(dir,'fixture-path.txt'),'utf8').trim();
const seed=JSON.parse(fs.readFileSync(fixture,'utf8'));
const dest=path.join(dir,'views');fs.mkdirSync(dest,{recursive:true});
const baseURL='http://127.0.0.1:3100',api='http://127.0.0.1:8124';
const codes=new Set(fs.readFileSync('../reports/product-completion/closure/baseline.tsv','utf8').split(/\r?\n/).filter(r=>r.includes('unverified')).map(r=>Number(r.slice(3,6))));
const key=i=>'UI-'+String(i).padStart(3,'0');
(async()=>{
 const b=await chromium.launch({executablePath:'C:/Program Files/BraveSoftware/Brave-Browser/Application/brave.exe'});
 try{
 const c=await b.newContext({baseURL,reducedMotion:'reduce',viewport:{width:1366,height:890}});
 const p=await c.newPage();p.setDefaultTimeout(8000);p.setDefaultNavigationTimeout(45000);
 p.on('pageerror',e=>console.log('pageerror',e.name));
 p.on('dialog',d=>d.accept());
 const log=(id,msg)=>console.log(key(id),stage,msg);
 const get=i=>p.locator('[data-ui="'+key(i)+'"]:visible').first();
 const done=new Set();let stage='setup';
 const wait=async()=>{await p.waitForLoadState('networkidle',{timeout:6000}).catch(()=>{});await p.waitForTimeout(200)};
 const shot=async name=>{await wait();await p.screenshot({path:path.join(dest,name+'.png'),fullPage:true,mask:[p.locator('input[type=password]')]})};
 const goto=async url=>{stage=url;await p.goto(url);await wait()};
 const press=async i=>get(i).press('Enter');
 async function exercise(i){
  const el=get(i);
  if(done.has(i)||!await el.count()||!await el.isEnabled())return;
  const [tag,type]=await el.evaluate(e=>[e.tagName,e.type]);
  let result;
  if(tag==='SELECT'){
   const entry=await el.evaluate(e=>[...e.options].find(o=>!o.disabled&&!o.selected&&o.value)?.value);
   if(!entry)return;
   await el.selectOption(entry);await expect(el).toHaveValue(entry);result='selection retained';
  }else if(type==='checkbox'){
   const orig=await el.isChecked();await el.press('Space');expect(await el.isChecked()).toBe(!orig);result='checked state changed';
  }else if(['INPUT','TEXTAREA'].includes(tag)){
   const val=type==='date'?'2026-12-01':type==='number'?'5':i===68||i===211||i===296?seed.closedCase:i===69?'synthetic-invalid':i===250?'15':'Synthetic local review';
   await el.fill(val);await expect(el).toHaveValue(val);result='input retained';
  }else if(tag==='SUMMARY'){
   const state=()=>el.evaluate(e=>e.parentElement.open);
   const prev=await state();await el.press('Enter');expect(await state()).toBe(!prev);result='disclosure toggled';
  }else if(tag==='A'){
   const href=await el.getAttribute('href');if(!href?.startsWith('/')&&!href?.startsWith('#'))return;
   const url=new URL(href,p.url());if(url.origin!==baseURL)return;
   await press(i);await p.waitForURL(url.href,{timeout:4000});
   await p.locator(url.hash||'main').first().waitFor({state:'attached'});result='destination rendered';
  }else if(await el.getAttribute('aria-pressed')!==null){
   const orig=await el.getAttribute('aria-pressed');await press(i);
   await expect(el).toHaveAttribute('aria-pressed',orig==='true'?'false':'true');result='pressed state changed';
  }else return;
  done.add(i);log(i,result)
 }
 async function attempt(i){try{await exercise(i)}catch(e){log(i,'CHECK '+e.name)}}
 async function scan(name){
  stage=name;await shot(stage);
  const ids=[...new Set(await p.locator('[data-ui]:visible').evaluateAll(es=>es.map(e=>+e.dataset.ui.slice(3))))].filter(i=>codes.has(i));
  console.log('screen',stage,ids.join(','));
  for(const id of ids)if(![194,203,239,108,109,110,106,114,118,122,130,132,134,137,84,85,86,93,160,366,363,387,131,99].includes(id)){
    const el=get(id);if(await el.count()&&await el.evaluate(e=>e.tagName!=='A'))await attempt(id)
  }
 }
 async function login(role){
  await c.clearCookies();await goto('/login');await p.evaluate(()=>sessionStorage.clear());await goto('/login');
  if(role==='auditor'){
   const auth=await c.request.post(api+'/api/auth/login',{data:{identifier:seed.admin,password:seed.password}});
   const token=(await auth.json()).access_token;
   seed.auditor='audit-'+Date.now();
   const staff=await c.request.post(api+'/api/auth/staff',{headers:{Authorization:'Bearer '+token},data:{role:'auditor',username:seed.auditor,email:seed.auditor+'@example.test',password:seed.password,authorized_district_code:'D001'}});
   expect(staff.status()).toBe(201)
  }
  await p.locator('input[name=identifier]').fill(seed[role]);await p.locator('input[name=password]').fill(seed.password);await p.locator('form button[type=submit]').click();
  await p.waitForURL(role==='citizen'?'/citizen/dashboard':'/'+role);await wait()
 }
 const roles=process.argv.slice(2);
 const check=async(i,fn)=>{try{await fn();log(i,'effect passed')}catch(e){log(i,'CHECK '+e.name+' '+e.message.split('\n')[0].slice(0,68))}};
 const nav=async(id,n)=>{await p.locator('[data-ui="'+key(id)+'"]:visible').nth(n).press('Enter');await wait()};
 const follow=async(url,ids)=>{for(const i of ids){stage=url;await goto(url);await attempt(i)}};
 const click=async(i,assert)=>check(i,async()=>{await press(i);await assert()});
 const visible=i=>expect(get(i)).toBeVisible({timeout:3000});
 const pages=async(next,prev,items)=>{
   const snapshot=()=>p.locator(items).first().innerText({timeout:3000});
   const first=await snapshot();
   await click(next,()=>expect.poll(snapshot).not.toBe(first));
   await click(prev,()=>expect.poll(snapshot).toBe(first));
 };
 if(roles.includes('guest')){
   await follow('/login',[56]);await follow('/account/recovery',[84]);await follow('/citizen',[132,134]);await follow('/officer',[372]);await follow('/help',[415]);
   await goto('/officer');await press(365);await attempt(367);await attempt(366);
   await goto('/');await check(8,async()=>{await press(8);await p.waitForURL('**/civic/credits.txt');expect((await p.locator('body').innerText()).length).toBeGreaterThan(50)});
   await goto('/about');await check(412,async()=>{const [tab]=await Promise.all([c.waitForEvent('page'),press(412)]);await tab.waitForLoadState();expect(tab.url()).toContain('/civic/credits.txt');await tab.close()});
 }
 if(roles.includes('citizen')){
   await login('citizen');
   await follow('/citizen/dashboard',[237,239,108,106,114]);await follow('/citizen/notifications',[122]);await follow('/citizen/grievances',[118]);await follow('/citizen/profile',[130]);await follow('/account/security',[85]);
   await goto('/citizen/profile');stage='profile';const name=await get(127).inputValue();await get(127).fill('Changed name');await click(129,()=>expect(get(127)).toHaveValue(name));
   await goto('/citizen/notifications');await check('page',()=>pages(125,124,'.citizen-list li'));
   await goto('/citizen/grievances');await check('page',()=>pages(120,119,'.citizen-list li'));
   await goto('/citizen/setu');stage='setu';
   const fill=async()=>{await get(261).fill('Synthetic local water leak outside the library near the main entrance.');await get(262).selectOption('C003');await get(263).fill('Library')};
   await fill();await get(260).locator('button[type=submit]').click();await visible(269);await shot('setu-saved');
   await click(268,()=>expect(get(261)).toHaveValue(''));
   await click(269,()=>expect(get(263)).toHaveValue('Library'));
   await click(270,()=>expect(get(269)).toHaveCount(0));
   await goto('/citizen');stage='filing';await get(23).fill('Synthetic local tap leaking at the school outside the entrance.');await get(26).selectOption('C003');await get(27).fill('School');
   await click(36,()=>visible(37));await get(23).fill('Other');await click(37,()=>expect(get(23)).toHaveValue(/Synthetic/));
   await get(28).setInputFiles({name:'sample.pdf',mimeType:'application/pdf',buffer:Buffer.from('%PDF-1.4\n%%EOF')});
   await press(280);await wait();await visible(42);log(280,'review rendered');await shot('filing-review');await click(42,()=>expect(get(42)).toHaveCount(0));
   await goto('/citizen');await press(246);await attempt(250);await attempt(254);await shot('assisted');
   await goto('/citizen/profile');await click(131,()=>p.waitForURL('**/login',{timeout:5000}));
 }
 if(roles.includes('admin')){
   await login('admin');stage='regional';
   await follow('/admin',[199,194]);await follow('/account/security',[86]);await follow('/account/staff',[93]);
   await goto('/account/staff');await attempt(99);await get(98).selectOption('regional_admin');await attempt(101);await attempt(102);
   await check(104,async()=>{await get(104).fill('1');await expect(get(104)).toHaveValue('1')});await shot('staff-roles');
   await goto('/admin');await nav(197,5);await attempt(160);
   for(const [i,title] of [[187,'Grievance Management'],[188,'Escalations'],[189,'Incidents'],[190,'Audit Logs'],[193,'Notifications']]){
     await goto('/admin');await click(i,()=>expect(p.locator('h1:visible').first()).toHaveText(title))
   }
   await goto('/admin');await nav(197,2);await click(182,()=>visible(167));
   await nav(197,1);await get(167).fill('unknown');await click(175,()=>expect(get(167)).toHaveValue(''));
   await wait();await press(176);await wait();await shot('regional-case');await attempt(181);await click(183,()=>expect(get(183)).toHaveCount(0));
   await nav(197,3);await press(148);await attempt(151);await attempt(152);await shot('regional-staff');
   await nav(197,12);await click(191,()=>expect(p.locator('h1:visible').first()).toHaveText('Case Oversight'));
 }
 if(roles.includes('auditor')){
   await login('auditor');stage='audit';await follow('/auditor',[208,206,203]);await goto('/auditor');
   await click(207,()=>visible(223));await nav(205,2);await click(232,()=>visible(211));await shot('audit-selected');
   await nav(205,3);await get(211).fill(seed.closedCase);
   await check(210,async()=>{await get(210).locator('button[type=submit]').click();await wait();await visible(214)});
   await shot('audit-trail');await attempt(213);await click(214,()=>visible(218));
   await nav(205,7);await get(227).fill('SYNTHETIC-UNKNOWN');await check(226,async()=>{const [r]=await Promise.all([p.waitForResponse(r=>r.url().includes('SYNTHETIC-UNKNOWN')),get(226).locator('button[type=submit]').click()]);expect([404,403,422]).toContain(r.status())});
 }
 if(roles.includes('officer')){
   await login('officer');stage='officer';await attempt(364);
   const at=part=>expect.poll(()=>new URL(p.url()).hash).toBe('#'+part);
   await click(368,()=>at('notifications'));await click(371,()=>at('profile'));await click(363,()=>at('overview'));
   await p.setViewportSize({width:390,height:844});await click(369,()=>at('profile'));await p.setViewportSize({width:1366,height:890});
   await nav(375,0);await click(380,()=>expect.poll(()=>new URL(p.url()).hash).not.toBe('#overview'));
   await nav(375,0);await click(379,()=>expect.poll(()=>new URL(p.url()).hash).not.toBe('#overview'));
   await nav(375,1);await press(312);await attempt(313);await nav(375,0);await nav(375,1);
   await goto('/officer#queue');await check(321,async()=>{await press(323);await wait();await press(321);await expect(get(321)).toBeDisabled()});
   await click(318,()=>expect(get(318).locator('..')).toHaveAttribute('aria-sort','ascending'));
   await click(320,()=>visible(384));await shot('officer-preview');
   await click(319,()=>at('case-detail'));await shot('officer-detail');
   for(const n of [3,4,5,6,7,11,12]){
     await nav(375,n);await scan('selected-'+n);
     if(n===12){await check(360,async()=>{await Promise.all([p.waitForResponse(r=>r.url().includes('notification')&&r.ok()),press(360)])});await click(361,()=>expect.poll(()=>new URL(p.url()).hash).not.toBe('#notifications'))}
   }
   await nav(375,13);await press(376);await shot('logout');await click(385,()=>expect(p.getByRole('dialog')).toHaveCount(0));
 }
 async function retry(id,route,path,open){
   stage='retry-'+id;
   await check(id,async()=>{
    const glob='**/api/'+path+'*';
    const fail=r=>r.fulfill({status:503,json:{detail:'Synthetic outage'}});
    await p.route(glob,fail);
    try{
      await goto(route);
      if(open)await open();
      await visible(id);await shot(stage);
    }finally{await p.unroute(glob,fail)}
    const ok=p.waitForResponse(r=>r.url().includes('/api/'+path)&&r.ok(),{timeout:9000});
    await Promise.all([press(id),ok]);
    await expect(get(id)).toHaveCount(0);
   })
 }
 if(roles.includes('failure')){
   await login('citizen');
   for(const [id,path] of [[105,'citizen/dashboard'],[111,'citizen/grievances'],[117,'citizen/grievances'],[121,'notifications'],[88,'auth/sessions'],[136,'auth/me'],[25,'categories'],[247,'saathi/consent-text']]){
     await retry(id,({117:'/citizen/grievances',121:'/citizen/notifications',88:'/account/security',25:'/citizen',247:'/citizen'})[id]||'/citizen/dashboard',path,id===247?()=>press(246):null)
   }
   await goto('/citizen?draft='+seed.closedCase);await attempt(21);
   await goto('/admin');await attempt(137);await goto('/admin');await attempt(135);
   await goto('/officer');await attempt(374);
   await login('admin');await retry(198,'/admin','admin/dashboard');await retry(100,'/account/staff','departments');
   await retry(201,'/admin','admin/staff',()=>nav(197,3));
   await login('auditor');await retry(231,'/auditor','auditor/dashboard');
   await login('officer');await retry(373,'/officer','auth/me');
   await retry(317,'/officer#queue','officer/queue');await retry(331,'/officer#queue','officer/grievances',()=>press(320));
 }
 if(roles.includes('conditional')){
  await login('officer');
  const refresh=async(i,endpoint)=>{
   stage='refresh-'+i;
   await check(i,async()=>{
    const loaded=p.waitForResponse(r=>r.url().includes('/api/'+endpoint)&&r.ok(),{timeout:8000});
    await Promise.all([press(i),loaded])
   })
  };
  await retry(356,'/officer#radar','officer/insights');
  await retry(383,'/officer#queue','officer/grievances',()=>press(320));
  await goto('/officer');await refresh(378,'officer/');
  await nav(375,11);await refresh(298,'officer/audit');
  const selectCase=async()=>{await get(387).selectOption(seed.disputedCase);await expect(get(387)).toHaveValue(seed.disputedCase);log(387,'selected disputed fixture');await wait()};
  await check('trail',async()=>{await selectCase();await refresh(402,'trust/cases');await click(401,()=>expect.poll(()=>new URL(p.url()).hash).toBe('#policy-certificate'));await attempt(394)});
  await nav(375,7);await check('memory',async()=>{await selectCase();await attempt(302);await refresh(303,'officer/case-memory')});
  await nav(375,8);await refresh(349,'officer/insights');await attempt(348);
  await nav(375,10);await refresh(353,'officer/insights');
  for(const [id,hash] of [[354,'case-detail'],[355,'policy-certificate']]){
   await nav(375,10);await click(id,()=>expect.poll(()=>new URL(p.url()).hash).toBe('#'+hash))
  }
  await nav(375,12);await attempt(359);await refresh(360,'notifications');
  await nav(375,13);await press(376);await click(385,()=>expect(p.getByRole('dialog')).toHaveCount(0));
 }
 if(roles.includes('more')){
  await login('citizen');
  await follow('/citizen/dashboard',[109,110]);
  await goto('/citizen');await press(246);await wait();await attempt(250);
  await goto('/account/security');await check(90,async()=>{const field=get(90).locator('input[name=password]');await get(90).locator('button[type=submit]').click();await expect(field).toBeFocused();expect(await field.evaluate(e=>e.validity.valueMissing)).toBe(true)});
  await goto('/citizen');await get(23).fill('Synthetic local tap leaking at the school outside the entrance.');await get(26).selectOption('C003');await get(27).fill('School');
  await get(28).setInputFiles({name:'sample.pdf',mimeType:'application/pdf',buffer:Buffer.from('%PDF-1.4\n%%EOF')});
  await press(280);await wait();await visible(42);log(280,'review rendered');
  await login('admin');await goto('/account/staff');await check(103,async()=>{const field=get(103).locator('input[name=user_id]');await field.fill('bad');await get(103).locator('button[type=submit]').click();await expect(field).toBeFocused();expect(await field.evaluate(e=>e.validity.patternMismatch)).toBe(true)});
 }
 if(roles.includes('deep')){
  await login('auditor');await retry(231,'/auditor','auditor/dashboard');await goto('/auditor');stage='audit-deep';
  await click(214,()=>visible(218));await nav(205,2);await press(232);await wait();await press(207);await visible(223);log(207,'register restored');
  await nav(205,3);await get(211).fill(seed.closedCase);await get(210).locator('button[type=submit]').click();await visible(212);log(210,'case views loaded');await attempt(213);
  const next=p.locator('[data-ui="UI-212"]:not([aria-current="page"])').first();
  const label=await next.innerText();await next.press('Enter');await expect(p.locator('[data-ui="UI-212"][aria-current="page"]')).toHaveText(label);log(212,'case view selected');
  await nav(205,1);await check('audit-paging',async()=>pages(234,233,'tbody tr'));
 }
 if(roles.includes('officer-deep')){
  await login('officer');await retry(373,'/officer','auth/me');await retry(317,'/officer#queue','officer/queue');await goto('/officer');stage='officer-deep';await nav(375,1);
  await check(321,async()=>{await press(323);await wait();await press(321);await expect(get(321)).toBeDisabled()});
  await click(318,()=>expect(get(318).locator('..')).toHaveAttribute('aria-sort','ascending'));
  await click(320,()=>visible(384));await shot('officer-preview');
  await click(319,()=>expect.poll(()=>new URL(p.url()).hash).toBe('#case-detail'));await shot('officer-detail');
  for(const n of [3,4,5,6,7,11,12]){
    await nav(375,n);await scan('selected-'+n);
    if(n===12){
     await check(360,async()=>{await Promise.all([p.waitForResponse(r=>r.url().includes('notification')&&r.ok()),press(360)])});
     await check(362,async()=>{await Promise.all([p.waitForResponse(r=>r.url().includes('acknowledge')&&r.ok()),press(362)])});
     await click(361,()=>expect.poll(()=>new URL(p.url()).hash).not.toBe('#notifications'))
    }
  }
  await nav(375,13);await press(376);await shot('logout');await click(385,()=>expect(p.getByRole('dialog')).toHaveCount(0));
 }

 for(const role of roles.filter(()=>process.env.SWEEP)){
  if(role==='guest'){
   for(const r of ['/','/login','/register','/account/recovery','/track','/help','/about','/how-it-works','/setu','/citizen','/officer']){
    await goto(r);await scan('guest-'+(r.slice(1).replace('/','-')||'home'));
   }continue;
  }
  await login(role);
  if(role==='citizen'){
   for(const r of ['/citizen/dashboard','/citizen','/citizen/profile','/citizen/notifications','/citizen/grievances','/citizen/setu','/account/security','/track?case='+seed.closedCase]){
    await goto(r);await scan(r.split('?')[0].slice(1).replace('/','-'))
   }continue
  }
  const nav=role==='officer'?375:role==='admin'?197:205;
  const items=p.locator('[data-ui="'+key(nav)+'"]:visible');
  const size=await items.count();
  for(let n=0;n<size;n++){
    const item=items.nth(n);await item.press('Enter');await expect(item).toHaveAttribute('aria-current','page');
    await scan(role+'-'+String(n).padStart(2,'0'))
  }
  if(role==='admin'){await goto('/account/staff');await scan('provision')}
 }
 }finally{await b.close()}
})().catch(e=>{console.error(e.name,e.stack.split('\n').filter(s=>s.includes('control-probe')).slice(-2));process.exitCode=1})
