const {chromium,expect}=require('@playwright/test');
(async()=>{
 const b=await chromium.launch({executablePath:'C:/Program Files/BraveSoftware/Brave-Browser/Application/brave.exe'});
 try{
 const p=await b.newPage({baseURL:'http://127.0.0.1:3320',reducedMotion:'reduce'});
 p.setDefaultTimeout(45000);
 for(const [width,lang] of [[1440,'en'],[390,'hi'],[320,'mr']]){
 await p.setViewportSize({width,height:940});await p.goto('/portals');
 await p.locator('[data-demo=citizen]').waitFor();
 await p.locator('.language-select select:visible').first().selectOption(lang);
 await expect(p.locator('html')).toHaveAttribute('lang',lang);
 await p.screenshot({path:'../reports/acceptance-run/lang29/portal'+width+'.png',fullPage:true});
 console.log(width,await p.locator('.portal-row').count(),await p.evaluate(()=>document.documentElement.scrollWidth-innerWidth));
 const easy=p.locator('.service-tools [aria-pressed]');
 for(const on of ['true','false']){await easy.click();await expect(easy).toHaveAttribute('aria-pressed',on)}
 const menu=p.locator('.service-menu');
 for(const i of [1,2,3,4,5,0]){
 if(await menu.isVisible())await menu.click();
 const a=p.locator('#public-navigation a').nth(i);
 const destination=await a.getAttribute('href');
 await a.click();
 await expect(p).toHaveURL(new URL(destination,p.url()).href,{timeout:30000});
 await expect(a).toHaveAttribute('aria-current',i?'location':'page',{timeout:10000});
 await p.waitForTimeout(400);
 console.log(width,i,await p.locator('#public-navigation a[aria-current]').getAttribute('href'),await p.evaluate(()=>[location.hash,Math.round(scrollY),Math.round(document.querySelector(location.hash||'main').getBoundingClientRect().top)]));
 }
 }
 }finally{await b.close()}
})().catch(e=>{console.error(e.message.slice(0,350));process.exitCode=1})