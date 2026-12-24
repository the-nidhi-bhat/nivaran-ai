const {chromium,expect}=require('@playwright/test');
(async()=>{
 const b=await chromium.launch({executablePath:'C:/Program Files/BraveSoftware/Brave-Browser/Application/brave.exe'});
 try{
 const page=await b.newPage({baseURL:'http://127.0.0.1:3320',viewport:{width:390,height:844},reducedMotion:'reduce'});
 page.setDefaultTimeout(90000);
 await page.goto('/register',{waitUntil:'networkidle'});
 await page.keyboard.press('Tab');
 await expect(page.locator('.account-shell .skip-content')).toBeFocused();
 await page.keyboard.press('Enter');await expect(page.locator('#account-main')).toBeFocused();
 console.log(138,'account keyboard skip passed');
 let section=page.locator('.geo-selector').first();
 await section.getByText('Select a location',{exact:true}).press('Enter');
 const state=section.getByRole('combobox',{name:'State or union territory'});
 await expect(state).toBeEnabled({timeout:40000});
 await state.selectOption({index:1});
 await expect(section.locator('.geo-selected')).toBeVisible();
 await section.getByRole('button',{name:'Clear location'}).press('Enter');
 await expect(state).toHaveValue('');
 await expect(section.locator('.geo-selected')).toHaveCount(0);
 console.log(293,'clear selection passed');
 await page.setViewportSize({width:1366,height:900});
 await page.goto('/portals');await page.locator('[data-demo=admin]').press('Enter');await page.waitForURL('/admin');
 await page.getByRole('button',{name:'Geographic Jurisdictions',exact:true}).press('Enter');
 section=page.locator('.geo-selector').first();
 await section.getByText('Location details',{exact:true}).press('Enter');
 for(const [label,val,key,action,ids] of [['PIN code','431601','pin-mappings','PIN lookup','289 290'],['Village code','584320','village-mappings','Village mapping lookup','291 292']]){
   const button=section.getByRole('button',{name:action,exact:true});
   const input=section.getByLabel(label,{exact:true});
   await expect(button).toBeDisabled();
   await input.fill(val);
   await expect(button).toBeEnabled();
   const response=page.waitForResponse(r=>r.url().includes('/geography/'+key));
   await button.press('Enter');
   const res=await response;expect(res.status()).toBe(200);
   const region=section.locator('section').filter({hasText:action}).last();
   await expect(region.locator('li,.v4-empty').first()).toBeVisible({timeout:30000});
   console.log(ids,'lookup rendered',await region.locator('li').count());
 }
 await section.getByText('Location details',{exact:true}).press('Space');
 await expect(section.getByLabel('PIN code',{exact:true})).toHaveCount(0);
 console.log(288,'details toggled');
 await page.getByRole('button',{name:'Sign out'}).click();
 await page.waitForURL(url=>['/login','/portals','/'].includes(url.pathname));
 await page.setViewportSize({width:390,height:844});
 await page.goto('/',{waitUntil:'networkidle'});
 await page.locator('.service-tools button[aria-pressed]').press('Enter');
 for(const link of ['/citizen','/track','/track#verification','/help']){
  await page.locator('.easy-tile[href="'+link+'"]').press('Enter');
  await page.waitForURL('http://127.0.0.1:3320'+link);
  await page.locator('main').first().waitFor();console.log('Easy Mode',link,'passed');
  await page.goto('/',{waitUntil:'networkidle'});
 }
 }finally{await b.close()}
})().catch(e=>{console.error(e.message.slice(0,410));process.exitCode=1});
