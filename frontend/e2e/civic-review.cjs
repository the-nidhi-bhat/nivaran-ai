const {chromium,expect}=require('@playwright/test');
const AxeBuilder=require('@axe-core/playwright').default;
(async()=>{
 const b=await chromium.launch({args:['--disable-background-networking','--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE localhost, EXCLUDE 127.0.0.1']});
 try{
 const context=await b.newContext({baseURL:'http://127.0.0.1:3320',colorScheme:'dark',reducedMotion:'reduce',viewport:{width:1440,height:900}});
 const p=await context.newPage(),errors=[];
 p.on('pageerror',e=>errors.push(e.name));
 p.on('console',m=>{if(m.type()==='error')errors.push('console error')});
 p.on('response',r=>{if(r.status()>=400)errors.push(r.status())});
 const shot=name=>p.screenshot({path:'../reports/product-completion/enrich/'+name+'.png'});
 await p.goto('/');
 const heading=p.locator('.public-hero h1');
 await expect(heading).toHaveCSS('color','rgb(255, 255, 255)');
 for(const link of await p.locator('#public-navigation a').all()){
   const href=await link.getAttribute('href');
   await link.press('Enter');
   if(href.includes('#'))await expect(p.locator(href.slice(1))).toBeInViewport();
 }
 console.log('keyboard anchors passed');
 await p.locator('#about summary').press('Enter');
 await expect(p.locator('#about details p')).toHaveCount(4);
 await expect(p.locator('#about details p').last()).toBeVisible();
 await p.locator('#learn summary').first().press('Enter');
 await shot('learning');
 await p.locator('#about a[href="/about"]').click();
 await expect(p.locator('.info-row').last()).toContainText('VOX4RA');
 await p.goBack();await expect(heading).toHaveCSS('color','rgb(255, 255, 255)');
 await p.goForward();await expect(p.locator('.info-cta')).toBeVisible();
 await p.goto('/how-it-works');await p.locator('main summary').first().click();
 await expect(p.locator('main details p').first()).toContainText('FastAPI');
 await p.locator('.info-cta').click();await p.waitForURL('/citizen');
 await p.goto('/help#privacy');await expect(p.locator('#privacy')).toBeInViewport();
 await p.locator('main .info-cta').click();await p.waitForURL('/citizen');
 console.log('guides, disclosure, history and help routes passed');
 for(const [name,path] of Object.entries({landing:'/',roles:'/portals',signup:'/register',signin:'/login?portal=officer'})){
   await p.goto(path,{waitUntil:'networkidle'});
   await expect(p.locator('main h1').first()).toBeVisible();
   console.log(name,'navigation ms',await p.evaluate(()=>Math.round(performance.getEntriesByType('navigation')[0].duration)));
   for(const width of [1440,768,390,320]){
     await p.setViewportSize({width,height:900});
     if(width===390||width===1440)await shot(name+'-'+width);
     expect(await p.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
   }
   const results=await new AxeBuilder({page:p}).withTags(['wcag2a','wcag2aa','wcag21a','wcag21aa']).analyze();
   for(const v of results.violations)console.log(name,v.impact,v.id,JSON.stringify(v.nodes.map(n=>n.target)).slice(0,240));
   await p.setViewportSize({width:1440,height:900});
 }
 console.log('browser errors',JSON.stringify(errors));
 expect(errors).toEqual([]);
 }finally{await b.close()}
})().catch(e=>{console.error(e.message.slice(0,400),e.stack.split('\n').at(-1));process.exitCode=1});
