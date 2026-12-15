const {chromium,expect}=require('@playwright/test');
const accounts=JSON.parse(process.env.DEMO_ACCOUNTS);
delete process.env.DEMO_ACCOUNTS;
const baseURL='http://127.0.0.1:3320';
(async()=>{
 const b=await chromium.launch({args:['--disable-background-networking','--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE localhost, EXCLUDE 127.0.0.1']});
 const errors=[];
 let phase='startup';
 try{
  const p=await b.newPage({baseURL,reducedMotion:'reduce'});
  p.setDefaultTimeout(120000);
  p.on('pageerror',e=>errors.push(e.name));
  p.on('response',r=>{if(r.status()>=400) errors.push([phase,new URL(r.url()).pathname,r.status()])});
  for(const [role,routes] of Object.entries({
   guest:['/','/about','/help','/how-it-works','/setu','/track','/portals','/register','/login?portal=citizen','/account/recovery'],
   citizen:['/citizen','/citizen/dashboard','/citizen/grievances','/citizen/profile','/citizen/notifications','/citizen/setu','/account/security'],
   regional_admin:['/admin','/account/staff'],officer:['/officer'],auditor:['/auditor']
  })){
   if(process.env.REVIEW_STAFF_ONLY && ['guest','citizen'].includes(role))continue;
   phase=role+' login';
   if(role!=='guest'){
    await p.setViewportSize({width:1440,height:930});await p.goto('/login?portal='+(role==='regional_admin'?'admin':role));
    await p.getByRole('button',{name:'Use demo username'}).click();
    await p.getByLabel('Password',{exact:true}).fill(accounts[role].password);
    await p.getByRole('button',{name:'Sign in',exact:true}).click();
    await p.waitForURL(role==='citizen'?'/citizen/dashboard':routes[0]);
   }
   for(const route of routes){
    phase=route;
    if(role==='guest'||new URL(p.url()).pathname!==route)await p.goto(route);
    if(route==='/account/staff')await p.locator('#provision-staff').waitFor();else if(role!=='guest')await p.getByRole('button',{name:/^(Sign out|Logout)$/i}).first().waitFor();
    if(['/register','/login?portal=citizen','/portals'].includes(route))await p.locator('.demo-label,.demo-box').first().waitFor();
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
     for(const width of [390,768,1440]){
      await p.setViewportSize({width,height:930});
      const result=await title.evaluate(h=>[document.documentElement.scrollWidth-innerWidth,getComputedStyle(h).color,h.clientWidth,h.scrollWidth,h.innerText.length,/[०-ॿऀ-य़]/.test(h.innerText)]);
      if(result[0]>0||result[3]>result[2]+1||!result[4]||lang!=='en'&&!result[5]) findings.push([lang,width,...result]);
      if(width===768&&lang==='mr')await p.screenshot({path:'../reports/product-completion/enrich/tablet/'+(route.split('?')[0].slice(1).replace('/','-')||'home')+'.png'});
     }
    }
    console.log(route,focus,JSON.stringify(findings));
   }
   if(role!=='guest'){
    phase=role+' logout';
    if(role==='regional_admin')await p.goto('/admin');
    await p.getByRole('button',{name:/^(Sign out|Logout)$/i}).first().click();
    if(role==='officer')await p.getByRole('dialog').getByRole('button',{name:'Logout'}).click();
    await p.waitForURL(url=>url.pathname==='/login'||url.pathname==='/portals'||url.pathname==='/');
   }
  }
  console.log('errors',JSON.stringify(errors));expect(errors).toEqual([]);
 }finally{await b.close()}
})().catch(e=>{console.error(e.name,e.stack.split('\n').filter(l=>l.includes('route-sweep.cjs')).at(-1));process.exitCode=1});

