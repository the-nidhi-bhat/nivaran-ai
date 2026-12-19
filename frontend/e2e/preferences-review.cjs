const {chromium,expect}=require('@playwright/test');
(async()=>{
 const browser=await chromium.launch({executablePath:'C:/Program Files/BraveSoftware/Brave-Browser/Application/brave.exe'});
 try{
  for(const [role,url,region] of [['guest','/','.service-tools'],['citizen','/citizen/dashboard','.citizen-tools'],['admin','/admin','.admin-utility'],['auditor','/auditor','.admin-utility'],['officer','/officer','.command-utility']]){
   const page=await browser.newPage({baseURL:'http://127.0.0.1:3320',viewport:{width:1440,height:960}});
   page.setDefaultTimeout(90000);
   try{
    await page.goto(role==='guest'?'/':'/portals');
    if(role!=='guest'){await page.locator('[data-demo='+role+']').press('Enter');await page.waitForURL(url)}
    const h=page.locator('h1:visible').first(),tools=page.locator(region).first();
    const ready=async()=>{
      await h.waitFor();await page.waitForLoadState('networkidle');
      if(role==='officer')await page.locator('.command-priorities').waitFor();
      if(role==='admin')await page.locator('#admin-recent').waitFor();
      if(role==='auditor')await page.locator('#audit-checks').waitFor();
      await page.evaluate(()=>document.fonts.ready);
    };
    await ready();
    const heading=()=>h.evaluate(el=>{
      const style=getComputedStyle(el);return [el.innerText,style.fontFamily,style.fontWeight,style.fontSize,style.lineHeight,style.color]
    });
    const initial=await heading();
    // Verify real keyboard traversal, excluding hidden controls and disabled elements.
    const skipped=await page.evaluate(()=>{
      const controls=Array.from(document.querySelectorAll('a[href],button,input,select,summary,textarea')).filter(el=>
        el.getClientRects().length && !el.matches(':disabled') && getComputedStyle(el).visibility==='visible' && !el.closest('[inert]'));
      return controls.filter(el=>el.tabIndex<0 && el.getAttribute('role')!=='tab').map(el=>el.tagName);
    });
    console.log(role,'visible non-tab stops',skipped);
    for(let step=0;step<10;step++){
      await page.keyboard.press('Tab');
      const focus=await page.evaluate(()=>{
        const el=document.activeElement;
        if(!el || el===document.body)return 'document';
        const style=getComputedStyle(el);
        return el.matches(':focus-visible')&&(style.outlineStyle!=='none'||style.boxShadow!=='none')?'visible':'check-'+el.tagName;
      });
      console.log(role,'tab',step,focus);
    }
    await page.keyboard.press('Shift+Tab');
    const language=tools.locator('select').first();
    const mode=tools.locator('button[aria-pressed]').first();
    const toggle=async state=>{
      if(role==='officer')await tools.locator('summary').press('Enter');
      await mode.press('Space');await expect(mode).toHaveAttribute('aria-pressed',String(state));
      await expect(page.locator('html')).toHaveAttribute('data-easy',String(state));
      if(role==='officer')await page.keyboard.press('Escape');
    };
    await toggle(true);
    for(const lang of ['hi','mr','en']){
      await language.selectOption(lang);
      await expect(page.locator('html')).toHaveAttribute('lang',lang);
      await page.evaluate(()=>document.fonts.ready);
      if(lang!=='en')await expect(h).toContainText(/[\u0900-\u097F]/);
      await expect(mode).toHaveAttribute('aria-pressed','true');
      expect(await h.evaluate(el=>el.scrollWidth<=el.clientWidth+1&&document.documentElement.scrollWidth<=innerWidth)).toBe(true);
      await page.screenshot({path:'../reports/product-completion/closure/easy/'+role+'-'+lang+'.png'});
    }
    await toggle(false);
    await page.reload();await ready();
    await expect(mode).toHaveAttribute('aria-pressed','false');
    expect(await heading()).toEqual(initial);
    console.log(role,'Easy Mode, keyboard, three languages and heading after refresh passed');
    if(role!=='guest'){
      await page.getByRole('button',{name:/^(Sign out|Logout)$/i}).first().click();
      if(role==='officer')await page.getByRole('dialog').getByRole('button',{name:'Logout'}).click();
      await page.waitForURL(u=>['/login','/portals','/'].includes(u.pathname));
    }
   }catch(e){console.log(role,e.name,e.stack.split('\n').filter(l=>l.includes('preferences-review')).at(-1));process.exitCode=1}
   finally{await page.close()}
  }
 }finally{await browser.close()}
})().catch(e=>{console.error(e.name);process.exitCode=1})
