const {chromium,expect}=require('@playwright/test');


const baseURL='http://127.0.0.1:3320';
(async()=>{
 const b=await chromium.launch({executablePath:'C:/Program Files/BraveSoftware/Brave-Browser/Application/brave.exe',args:['--disable-background-networking','--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE localhost, EXCLUDE 127.0.0.1']});
 const errors=[];
 let phase='startup';
 try{
  const p=await b.newPage({baseURL,reducedMotion:'reduce'});
  p.setDefaultTimeout(120000);
  p.on('pageerror',e=>errors.push(e.name));
  p.on('response',r=>{
    if(phase==='regional_admin logout' && new URL(r.url()).pathname==='/api/local-review'){
      const endpoint=r.request().headers()['x-review-path']?.split('?')[0];
      console.log(phase, r.status(),['/api/auth/logout','/api/auth/me','/api/admin/dashboard','/api/notifications'].includes(endpoint)?endpoint:'other');
    }
    if(r.status()>=400) errors.push([phase,new URL(r.url()).pathname,r.status()])});
  for(const [role,routes] of Object.entries({
   guest:['/','/about','/help','/how-it-works','/setu','/track','/portals','/register','/login?portal=citizen','/account/recovery'],
   citizen:['/citizen','/citizen/dashboard','/citizen/grievances','/citizen/profile','/citizen/notifications','/citizen/setu','/account/security'],
   regional_admin:['/admin','/account/staff'],officer:['/officer'],auditor:['/auditor']
  })){
   if(process.env.REVIEW_ADMIN_ONLY && role!=='regional_admin')continue;
   if(process.env.REVIEW_STAFF_ONLY && ['guest','citizen'].includes(role))continue;
   if(process.env.REFRESH_CHANGED && role!=='guest')continue;
   phase=role+' login';
   if(role!=='guest'){
    await p.setViewportSize({width:1440,height:930});await p.goto('/portals');
    await p.locator('[data-demo='+(role==='regional_admin'?'admin':role)+']').click();
    await p.waitForURL(role==='citizen'?'/citizen/dashboard':routes[0]);
   }
   for(const route of routes){
    if(process.env.REFRESH_CHANGED && !['/portals','/track','/register'].includes(route))continue;
    phase=route;
    if(role==='guest'||new URL(p.url()).pathname!==route)await p.goto(route);
    if(route==='/account/staff')await p.locator('#provision-staff').waitFor();else if(role!=='guest')await p.getByRole('button',{name:/^(Sign out|Logout)$/i}).first().waitFor();
    if(route==='/portals')await p.locator('[data-demo=citizen]').waitFor();
    if(['/register','/login?portal=citizen'].includes(route))await p.locator('.demo-label,.demo-box').first().waitFor();
    if(route==='/citizen')await p.locator('textarea[name=description]').waitFor();
    const title=p.locator('h1:visible').first();await title.waitFor();await p.waitForLoadState('networkidle');
    const picker=p.locator('.language-select select:visible').first();
    await p.keyboard.press('Tab');
    const focus=await p.evaluate(()=>document.activeElement?.tagName);
    const findings=[];
    for(const lang of ['hi','mr','en']){
     await picker.selectOption(lang);
     await expect(p.locator('html')).toHaveAttribute('lang',lang,{timeout:15000});
     await p.evaluate(()=>document.fonts.ready);
     if(process.env.REVIEW_SYNTHETIC_COPY==='1') await require('./locale-review.cjs').audit(p,route,lang);
     for(const width of [390,768,1440]){
      await p.setViewportSize({width,height:930});
      const result=await title.evaluate(h=>[document.documentElement.scrollWidth-innerWidth,getComputedStyle(h).color,h.clientWidth,h.scrollWidth,h.innerText.length,/[०-ॿऀ-य़]/.test(h.innerText)]);
      if(result[0]>0||result[3]>result[2]+1||!result[4]||lang!=='en'&&!result[5]) findings.push([lang,width,...result]);
      if((width===1440&&lang==='en')||(width===390&&lang==='hi')||(width===768&&lang==='mr'))await p.screenshot({path:'../reports/product-completion/closure/'+(lang==='en'?'after':lang)+'/'+(route.split('?')[0].slice(1).replace('/','-')||'home')+'.png'});
     }
    }
    console.log(route,focus,JSON.stringify(findings));
   }
   if(role!=='guest'){
    phase=role+' logout';
    if(role==='regional_admin'){
      // The dashboard starts dependent requests after the summary resolves.
      // Wait for each real response before ending the session under review.
      const endpoints=['/api/admin/dashboard','/api/officer/dashboard','/api/officer/insights','/api/admin/departments','/api/officer/audit'];
      const loaded=endpoints.map(path=>p.waitForResponse(r=>
        r.request().headers()['x-review-path']?.split('?')[0]===path&&r.ok()));
      await p.goto('/admin',{waitUntil:'networkidle'});
      await Promise.all(loaded);
      await p.locator('#admin-recent').waitFor();
    }
    await p.waitForLoadState('networkidle');
    await p.getByRole('button',{name:/^(Sign out|Logout)$/i}).first().click();
    if(role==='officer')await p.getByRole('dialog').getByRole('button',{name:'Logout'}).click();
    await p.waitForURL(url=>url.pathname==='/login'||url.pathname==='/portals'||url.pathname==='/');
   }
  }
  console.log('errors',JSON.stringify(errors));expect(errors).toEqual([]);
 }finally{await b.close()}
})().catch(e=>{console.error(e.name,e.stack.split('\n').filter(l=>l.includes('final-review.cjs')).at(-1));process.exitCode=1});
