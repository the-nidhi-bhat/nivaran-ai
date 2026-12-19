const {chromium,expect}=require('@playwright/test');
(async()=>{
 const browser=await chromium.launch({executablePath:'C:/Program Files/BraveSoftware/Brave-Browser/Application/brave.exe'});
 try{
  const page=await browser.newPage({baseURL:'http://127.0.0.1:3320',viewport:{width:1920,height:1080}});
  page.setDefaultTimeout(90000);
  for(const [role,dest] of Object.entries({guest:'/',citizen:'/citizen/dashboard',officer:'/officer',admin:'/admin',auditor:'/auditor'})){
    await page.goto(role==='guest'?'/':'/portals');
    if(role!=='guest'){
      await page.locator('[data-demo='+role+']').press('Enter');await page.waitForURL(dest);
    }
    await page.locator('h1:visible').first().waitFor();await page.waitForLoadState('networkidle');
    if(role==='admin')await page.locator('#admin-recent').waitFor();
    if(role==='auditor')await page.locator('#audit-checks').waitFor();
    if(role==='officer')await page.locator('.command-priorities').waitFor();
    await expect(page.locator('.v4-skeleton:visible')).toHaveCount(0,{timeout:30000});
    if(role==='officer'){
      const access=page.locator('.command-accessibility summary');
      await access.press('Enter');await page.keyboard.press('Tab');await page.keyboard.press('Escape');await expect(access).toBeFocused();
      const menus=page.locator('.command-top-nav summary');
      expect(await menus.count()).toBeGreaterThan(1);
      for(const summary of await menus.all()){
        await summary.press('Enter');await expect(page.locator('.command-top-nav details[open]')).toHaveCount(1);
        await page.keyboard.press('Tab');await page.keyboard.press('Escape');await expect(summary).toBeFocused();
        await expect(page.locator('.command-top-nav details[open]')).toHaveCount(0);
      }
      await menus.first().click();await menus.last().click();
      await expect(page.locator('.command-top-nav details[open]')).toHaveCount(1);
      await page.locator('h1').first().click();await expect(page.locator('.command-top-nav details[open]')).toHaveCount(0);
      console.log('officer shortcuts Escape, focus, pointer and menu exclusion passed');
    }
    for(const width of [1920,320]){
      await page.setViewportSize({width,height:width===320?740:1080});
      await page.evaluate(()=>document.fonts.ready);
      const result=await page.evaluate(()=>{
        const visible=[...document.querySelectorAll('button,select,input:not([type=hidden]),a[href],textarea,summary')].filter(e=>e.getClientRects().length);
        const hasMotion=e=>getComputedStyle(e).transitionDuration.split(',').some(t=>parseFloat(t)>0);
        return {overflow:document.documentElement.scrollWidth-innerWidth,visible:visible.length,motion:visible.filter(hasMotion).length}
      });
      console.log(role,width,result);
      await page.screenshot({path:'../reports/product-completion/closure/extremes/'+role+'-'+width+'.png'});
      expect(result.overflow).toBeLessThanOrEqual(0);
      await page.emulateMedia({reducedMotion:'reduce'});
      await expect.poll(()=>page.evaluate(()=>document.getAnimations().filter(a=>a.playState==='running').length)).toBe(0);
      await page.emulateMedia({reducedMotion:'no-preference'});
    }
    await page.setViewportSize({width:1920,height:1080});
    if(role!=='guest'){
      await page.getByRole('button',{name:/^(Sign out|Logout)$/i}).first().click();
      if(role==='officer')await page.getByRole('dialog').getByRole('button',{name:'Logout'}).click();
      await page.waitForURL(u=>['/login','/portals','/'].includes(u.pathname));
    }
  }
 }finally{await browser.close()}
})().catch(e=>{console.error(e.name,e.stack.split('\n').filter(l=>l.includes('boundary-review')).at(-1));process.exitCode=1})
