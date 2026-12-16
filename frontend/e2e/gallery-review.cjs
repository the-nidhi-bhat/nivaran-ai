const {chromium,expect}=require('@playwright/test');
(async()=>{
 const b=await chromium.launch({executablePath:'C:/Program Files/BraveSoftware/Brave-Browser/Application/brave.exe'});
 try{
 const p=await b.newPage({baseURL:'http://127.0.0.1:3320',hasTouch:true});
 const cdp=await p.context().newCDPSession(p);
 for(const route of ['/','/login','/register']){
   await p.goto(route,{waitUntil:'networkidle',timeout:90000});
   const tools=p.locator('.gallery-tools'), dots=tools.locator('.gallery-dot');
   const index=()=>dots.evaluateAll(ds=>ds.findIndex(d=>d.getAttribute('aria-current')==='true'));
   const first=await index();
   await expect.poll(index,{timeout:16000}).toBe((first+1)%5);
   await tools.getByLabel('Pause photos').click();
   const paused=await index();await p.waitForTimeout(7600);expect(await index()).toBe(paused);
   await dots.first().press('Enter');await tools.getByLabel('Previous photo').click();expect(await index()).toBe(4);
   await tools.getByLabel('Next photo').click();expect(await index()).toBe(0);
   for(const viewport of [1440,390]){
     await p.setViewportSize({width:viewport,height:844});
     for(let i=0;i<5;i++){
       await dots.nth(i).click();expect(await index()).toBe(i);
       await p.waitForTimeout(1100);
       await p.locator('.civic-gallery').screenshot({path:'../reports/product-completion/closure/slides/'+(route.slice(1)||'home')+'-'+viewport+'-'+i+'.png'});
     }
   }
   await dots.first().click();
   const gallery=p.locator('.civic-gallery');await gallery.scrollIntoViewIfNeeded();
   const {x,y,width}=await gallery.boundingBox();
   for(const [type,f] of [['touchStart',.85],['touchMove',.4],['touchEnd',0]])
     await cdp.send('Input.dispatchTouchEvent',{type,touchPoints:f?[{x:x+width*f,y:y+15}]:[]});
   await expect.poll(index).toBe(1);
   await tools.getByLabel('Play photos').click();await expect(tools.getByLabel('Pause photos')).toBeVisible();
   console.log(route,'autoplay pause keyboard dot wrap both arrows swipe resume passed');
   await p.setViewportSize({width:1440,height:930});
 }
 }finally{await b.close()}
})().catch(e=>{console.error(e.message.slice(0,400));process.exitCode=1});
