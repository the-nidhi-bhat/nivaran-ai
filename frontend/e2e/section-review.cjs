const {chromium,expect}=require('@playwright/test');
const fs=require('node:fs');
(async()=>{
 const b=await chromium.launch({executablePath:'C:/Program Files/BraveSoftware/Brave-Browser/Application/brave.exe'});
 const dir='../reports/product-completion/closure';
 const results=[];
 try{
 const p=await b.newPage({baseURL:'http://127.0.0.1:3320',viewport:{width:1366,height:900},reducedMotion:'reduce'});
 p.setDefaultTimeout(90000);
 for(const role of ['admin','auditor','officer']){
  if(process.env.OFFICER_ONLY && role!=='officer')continue;
  if(process.env.ADMIN_ONLY && role!=='admin')continue;
  await p.goto('/portals');await p.locator('[data-demo='+role+']').press('Enter');
  await p.waitForURL('/'+role);await p.waitForLoadState('networkidle');
  const nav=p.locator(role==='officer'?'.command-sidebar .v4-nav-items a':'.admin-sidebar .v4-nav-items button');
  await nav.first().waitFor();
  const n=await nav.count();
  for(let i=0;i<n;i++){
   const item=nav.nth(i),name=await item.innerText();
   await item.press('Enter');
   await expect(item).toHaveAttribute('aria-current','page',{timeout:10000});
   await p.waitForLoadState('networkidle');
   if(role==='admin' && i===5)await expect(p.getByText('Geographic reference data is unavailable.')).toHaveCount(0);
   const h=p.locator('main h1:visible').first();await h.waitFor();
   const title=await h.innerText();const screens=[];
   for(const [lang,width] of [['hi',390],['mr',768],['en',1366]]){
     await p.locator('.language-select select:visible').first().selectOption(lang);
     await expect(p.locator('html')).toHaveAttribute('lang',lang);
     await p.setViewportSize({width,height:900});
     await p.evaluate(()=>document.fonts.ready);
     if(process.env.REVIEW_SYNTHETIC_COPY==='1') await require('./locale-review.cjs').audit(p,role+i,lang);
     if(lang!=='en'){
       await expect(p.locator('main')).not.toContainText('NO_METADATA_MATCHING_PAIRS');
       await expect(p.locator('main')).not.toContainText('Water Supply Department');
     }
     const metrics=await h.evaluate(el=>({title:el.innerText,overflow:document.documentElement.scrollWidth-innerWidth,controls:document.querySelectorAll('main button,main select,main input,main textarea').length}));
     if(role!=='officer' && width<=780){
       const gap=await p.locator('.admin-sidebar').evaluate(e=>e.clientHeight-e.querySelector('.v4-navigation').clientHeight);
       expect(gap).toBeLessThan(56);
     }
     screens.push({lang,width,...metrics});
     await p.screenshot({path:dir+'/sections-'+lang+'/'+role+'-'+String(i).padStart(2,'0')+'.png'});
   }
   console.log(role,i,name,title,screens.map(x=>x.overflow));
   results.push({role,i,name,title,screens});fs.writeFileSync(dir+(process.env.ADMIN_ONLY?'/admin.json':'/sections.json'),JSON.stringify(results,null,2));
  }
  await p.getByRole('button',{name:/^(Sign out|Logout)$/i}).first().click();
  if(role==='officer')await p.getByRole('dialog').getByRole('button',{name:'Logout'}).click();
  await p.waitForURL(u=>['/login','/portals','/'].includes(u.pathname));
 }
 }finally{await b.close()}
})().catch(e=>{console.error(e.message.slice(0,350));process.exitCode=1})