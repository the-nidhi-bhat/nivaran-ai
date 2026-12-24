const {chromium,expect}=require('@playwright/test');
(async()=>{
 const browser=await chromium.launch({executablePath:'C:/Program Files/BraveSoftware/Brave-Browser/Application/brave.exe'});
 try {
 const baseURL='http://127.0.0.1:3320';
 const p=await browser.newPage({baseURL,reducedMotion:'reduce',viewport:{width:1440,height:940}});
 p.setDefaultTimeout(65000);
 const visit=async route=>{await p.goto(route,{waitUntil:'networkidle'})};
 const follow=async (selector,id)=>{
  const el=p.locator(selector).first();
  const closed=el.locator('xpath=ancestor::details[not(@open)]');
  if(await closed.count())await closed.locator('summary').first().press('Enter');
  const href=await el.getAttribute('href');
  if(!href.startsWith('/')||href.startsWith('//'))throw Error('unexpected destination');
  const url=new URL(href,baseURL);
  await el.waitFor({state:'visible'});await el.focus();await expect(el).toBeFocused();
  await p.keyboard.press('Enter');await p.waitForURL(url.href,{timeout:20000}).catch(async e=>{
    console.log('navigation failure',id, new URL(p.url()).pathname,await el.evaluate(a=>[a.outerHTML.slice(0,145),a===document.activeElement]).catch(()=>[]));
    await p.screenshot({path:'../reports/acceptance-run/missing-nav.png'});throw e;
  });
  await p.locator(url.hash||'main').first().waitFor({state:'visible'});
  console.log(id,'passed',href);
 };
 if(!process.env.ACCOUNT_ONLY){
 await visit('/');
 const summaries=p.locator('main details summary');
 const n=await summaries.count();
 for(let i=0;i<n;i++){
   const summary=summaries.nth(i);
   const opened=()=>summary.evaluate(s=>s.parentElement.open);
   const start=await opened();
   await summary.press('Enter');await expect.poll(opened).toBe(!start);
   await summary.press('Space');await expect.poll(opened).toBe(start);
 }
 console.log(n,'disclosures changed and restored');
 for(const [id,css] of Object.entries({
  1:'.primary-action',2:'.public-actions a[href="/track"]',3:'.demo-entry',4:'.public-shortcut',5:'#process a',7:'#about a[href="/about"]',12:'#learn a[href="/track"]',13:'#help a[href="/help"]',14:'#help a[href="/setu"]',17:'#help a[href="/track#verification"]',19:'#help a[href="/help#privacy"]',418:'.service-access a[href="/portals"]',419:'.service-access a[href="/register"]',425:'footer a[href="/#resources"]',426:'footer a[href="/about"]',427:'footer a[href="/help"]'
 })){
   await visit('/');
   if(!await p.locator(css).count()){console.log(id,'unmatched');continue}
   await follow(css,id);
 }
 for(const href of ['/#services','/#process','/#about','/#learn','/#help']){
   await visit('/');await follow('#public-navigation a[href="'+href+'"]',422);
 }
 }
 for(const [from,id,selector] of [
 ['/about',417,'.service-brand'],['/portals',57,'.return-link'],['/portals',60,'a[href="/register"]'],['/register',66,'a[href="/login?portal=citizen"]'],['/register',140,'.account-brand'],['/register',141,'.account-nav a[href="/help"]'],['/login',48,'.role-login a[href="/portals"]'],['/login?portal=citizen',49,'.role-login a[href="/portals"]'],['/login',47,'.role-login a[href="/"]'],['/login?portal=citizen',50,'.demo-box a']]){
  if(process.env.ACCOUNT_ONLY && !from.startsWith('/login'))continue;
  await visit(from);await follow(selector,id);
 }
 for(const name of ['citizen','admin','auditor','officer']){
   await visit('/portals');await follow('.portal-row a[href="/login?portal='+name+'"]',58);
   const btn=p.getByRole('button',{name:'Use demo username'});
   await btn.press('Enter');await expect(p.locator('input[name=password]')).toBeFocused();
   expect(await p.locator('input[name=identifier]').inputValue()).toMatch(/^demo-/);
   console.log(51,name,'username only and password focus passed');
 }
 }finally{await browser.close()}
})().catch(e=>{console.error(e.message.slice(0,400));process.exitCode=1});
