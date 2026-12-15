const {chromium,expect}=require('@playwright/test');
const accounts=JSON.parse(process.env.DEMO_ACCOUNTS);
delete process.env.DEMO_ACCOUNTS;
const baseURL='http://127.0.0.1:3100';
const api='http://127.0.0.1:8124';
(async()=>{
 const browser=await chromium.launch();
 try{
 const p=await browser.newPage({baseURL,viewport:{width:1440,height:940},reducedMotion:'reduce'});
 const shot=name=>p.screenshot({path:'../reports/product-completion/'+name+'.png'});
 p.on('pageerror',e=>console.log('browser error',e.name));
 p.on('response',r=>{if(r.status()>=400)console.log('HTTP',r.status(),r.request().resourceType())});
 await p.goto('/');
 await expect(p.locator('.public-hero h1')).toHaveCSS('color','rgb(255, 255, 255)');
 for(const region of ['learn','help']){
   for(const entry of await p.locator('#'+region+' details').all()){
     await entry.locator('summary').press('Enter');
     await expect(entry.locator('p').first()).toBeVisible();
     await entry.locator('summary').press('Enter');
   }
   console.log(region,'keyboard disclosure passed');
 }
 for(const width of [320,390,768,1280,1920]){
   await p.setViewportSize({width,height:900});
   for(const locale of ['hi','mr','en']){
    await p.locator('.service-tools select').selectOption(locale);
    await expect(p.locator('html')).toHaveAttribute('lang',locale);
    await expect(p.locator('.public-hero h1')).toHaveCSS('color','rgb(255, 255, 255)');
    if(await p.evaluate(()=>document.documentElement.scrollWidth>innerWidth))console.log('overflow',width,locale);
    if([390,1280].includes(width))await shot('home-'+width+'-'+locale);
   }
 }
 const easy=p.locator('.service-tools button[aria-pressed]');
 await easy.click();await p.reload();await expect(easy).toHaveAttribute('aria-pressed','true');
 await shot('easy');await easy.click();
 await p.setViewportSize({width:1440,height:940});
 for(const route of ['about','how-it-works','help','register','portals']){
   await p.goto('/'+route);await expect(p.locator('h1').first()).toBeVisible();
   await shot(route);
 }
 for(const [role,dest] of Object.entries({citizen:'/citizen/dashboard',officer:'/officer',regional_admin:'/admin',auditor:'/auditor'})){
   await p.goto('/portals');
   const key=dest.split('/')[1];
   await p.locator('a[href="/login?portal='+key+'"]').click();
   await p.getByRole('button',{name:'Use demo username'}).click();
   if(await p.getByLabel('Username or email').inputValue()!==accounts[role].username)throw Error('prefill');
   await shot(role+'-login');
   await p.getByLabel('Password',{exact:true}).fill(accounts[role].password);
   const dashboard=()=>p.waitForResponse(r=>r.url()===api+'/api/'+key+'/dashboard'&&r.request().method()==='GET');
   const loaded=dashboard();
   await p.getByRole('button',{name:'Sign in',exact:true}).click();
   await p.waitForURL(dest);
   expect((await loaded).status()).toBe(200);
   const refresh=dashboard();await p.reload();expect((await refresh).status()).toBe(200);
   console.log(role,'dashboard and refresh 200');
   const logout=p.getByRole('button',{name:/^(Sign out|Logout)$/i}).first();
   await logout.waitFor();await shot(role);
   if(key==='citizen')await expect(p.locator('.citizen-heading h1')).toHaveCSS('color','rgb(255, 255, 255)');
   const ended=p.waitForResponse(r=>r.url()===api+'/api/auth/logout'&&r.request().method()==='POST');
   await logout.click();
   if(key==='officer')await p.getByRole('dialog').getByRole('button',{name:'Logout'}).click();
   expect((await ended).ok()).toBeTruthy();
   await expect(logout).toBeHidden();
   console.log(role,'logout passed');
 }
 await p.goto('/login?portal=officer');
 await p.getByLabel('Username or email').fill(accounts.citizen.username);
 await p.getByLabel('Password',{exact:true}).fill(accounts.citizen.password);
 await p.getByRole('button',{name:'Sign in',exact:true}).click();
 await expect(p.getByText('Choose the portal assigned to this account.')).toBeVisible();
 console.log('role mismatch rejected');
 } finally {await browser.close()}
})().catch(e=>{console.error(e.name,e.stack.split('\n').filter(x=>x.includes('demo-review.cjs')).join(' '));process.exitCode=1});
