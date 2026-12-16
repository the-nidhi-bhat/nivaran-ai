const {chromium,expect}=require('@playwright/test');
const baseURL='http://127.0.0.1:3320';
const executablePath='C:/Program Files/BraveSoftware/Brave-Browser/Application/brave.exe';
(async()=>{
 const b=await chromium.launch({executablePath,args:['--disable-background-networking']});
 try{
 const context=await b.newContext({baseURL,viewport:{width:1440,height:930},reducedMotion:'reduce'});
 const p=await context.newPage();
 p.setDefaultTimeout(120000);p.setDefaultNavigationTimeout(140000);
 const shot=name=>p.screenshot({path:'../reports/product-completion/closure/after/'+name+'.png'});
 p.on('pageerror',e=>console.log('browser error',e.name));
 p.on('response',r=>{if(r.status()>=400)console.log('HTTP',r.status(),new URL(r.url()).pathname)});
 await p.addInitScript(()=>{
  const original=window.fetch;
  window.fetch=async(...args)=>{
    const r=await original(...args);
    if(['admin','citizen','officer','auditor'].includes(args[1]?.headers?.['X-Review-Action'])&&r.ok)
      sessionStorage.setItem('review-keys',Object.keys(await r.clone().json()).join(','));
    return r;
  };
 });
 await p.goto('/portals');
 const probe=async(action,path,csrf=true)=>p.evaluate(async({action,path,csrf})=>{
 const r=await fetch('/api/local-review',{method:'POST',headers:{'X-Review-Tab':sessionStorage.getItem('review-tab')||crypto.randomUUID(),...(csrf?{'X-Nivaran-Review':'1'}:{}),'X-Review-Action':action,'X-Review-Method':'GET','X-Review-Path':path}});return r.status
 },{action,path,csrf});
 console.log('check',await probe('check',''));
 expect(await probe('check','',false)).toBe(404);
 expect(await probe('request','/api/auth/me')).toBe(401);
 for(const role of ['citizen','admin','auditor','officer']){
  const dest=role==='citizen'?'/citizen/dashboard':'/'+role;
  await p.goto('/portals');const btn=p.locator('[data-demo='+role+']');
  await btn.waitFor({timeout:60000});if(role==='citizen')await shot('portals');
  const click=async()=>{
   const auth=p.waitForResponse(r=>r.url().endsWith('/api/local-review')&&r.request().headers()['x-review-action']===role);
   await btn.click();const res=await auth;console.log(role,'launch',res.status());
   expect(res.status()).toBe(200);

   await p.waitForURL(dest);expect(await p.evaluate(()=>sessionStorage.getItem('review-keys'))).toBe('expires');
  };
  await click();
  const logout=p.getByRole('button',{name:/^(Sign out|Logout)$/i}).first();
  await logout.waitFor();await p.reload();await logout.waitFor();await p.waitForLoadState('networkidle');
  expect(await probe('request','/api/auth/me')).toBe(200);
  expect(await probe('request','/api/auth/recovery-code')).toBe(403);
  expect(await probe('request',role==='citizen'?'/api/admin/dashboard':'/api/citizen/dashboard')).toBe(403);
  expect(await p.evaluate(()=>document.cookie.includes('nivaran_review_'))).toBe(false);
  const other=await p.context().newPage();
  await other.goto(baseURL+'/portals');
  expect(await other.evaluate(async()=> (await fetch('/api/local-review',{method:'POST',headers:{
   'X-Nivaran-Review':'1','X-Review-Tab':crypto.randomUUID(),'X-Review-Action':'request',
   'X-Review-Path':'/api/auth/me','X-Review-Method':'GET'}})).status)).toBe(401);
  await other.close();
  console.log(role,'cross-role rejection and independent tab isolation passed');
  await shot(dest.slice(1).replace('/','-'));
  await logout.click();
  if(role==='officer')await p.getByRole('dialog').getByRole('button',{name:'Logout'}).click();
  await p.waitForURL(u=>['/login','/portals','/'].includes(u.pathname));
  expect(await probe('request','/api/auth/me')).toBe(401);
  console.log(role,'refresh logout unauthorized passed');
  await p.goto('/portals');await click();await logout.waitFor();
  await p.evaluate(()=>sessionStorage.setItem('nivaran_access_token_expiry','1'));
  await p.reload();
  await expect.poll(()=>p.evaluate(()=>sessionStorage.getItem('nivaran_access_token')),{timeout:30000}).toBeNull();
  await expect(logout).toHaveCount(0);
  console.log(role,'client expiry passed');
 }
 }finally{await b.close()}
})().catch(e=>{console.error(e.message.slice(0,340));process.exitCode=1})
