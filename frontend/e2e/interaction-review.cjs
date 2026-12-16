const {chromium,expect}=require('@playwright/test');
(async()=>{
 const b=await chromium.launch({args:['--disable-background-networking','--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE localhost, EXCLUDE 127.0.0.1']});
 try{
 const p=await b.newPage({baseURL:'http://127.0.0.1:3320',viewport:{width:390,height:844},reducedMotion:'reduce'});
 const capture=name=>p.screenshot({path:'../reports/product-completion/closure/interaction/'+name+'.png'});
 p.setDefaultTimeout(90000);await p.goto('/');await p.waitForLoadState('networkidle');
 const menu=p.locator('.service-menu');
 await menu.press('Enter');await expect(menu).toHaveAttribute('aria-expanded','true');
 await menu.press('Escape');await expect(menu).toBeFocused();
 await expect(menu).toHaveAttribute('aria-expanded','false');
 await expect(p.locator('.gallery-strip')).toHaveCSS('transition-duration','0s');
 await p.emulateMedia({reducedMotion:'no-preference'});
 await expect(p.locator('.gallery-strip')).toHaveCSS('transition-duration','0.95s');
 await p.emulateMedia({reducedMotion:'reduce'});
 await expect(p.locator('.gallery-strip')).toHaveCSS('transition-duration','0s');
 console.log('menu, Escape, focus return and motion preference passed');
 await p.goto('/register');
 let release;
 const wait=new Promise(r=>release=r);
 await p.route('**/geography/regions?*',async route=>{await wait;await route.continue()});
 await p.locator('.geo-selector summary').first().press('Enter');
 await expect(p.locator('.geo-selector .v4-skeleton')).toBeVisible({timeout:130000});
 await capture('reference-loading');release();
 const states=p.getByRole('combobox',{name:'State or union territory'});
 await expect(states).toBeEnabled();
 await states.selectOption({index:1});
 const districts=p.getByRole('combobox',{name:'District',exact:true});
 await expect(districts).toBeEnabled();await districts.selectOption({index:1});
 const before=await districts.inputValue();
 const user=p.locator('input[name="username"]');
 await user.fill('sample-owner-review');
 const easy=p.locator('.account-utility button');
 await easy.click();
 for(const locale of ['hi','mr','en']){
    await p.locator('.account-utility select').selectOption(locale);
    await expect(p.locator('html')).toHaveAttribute('lang',locale);
    await expect(user).toHaveValue('sample-owner-review');
    await expect(p.locator('.geo-level select').nth(1)).toHaveValue(before);
    await expect(p.locator('.account-heading h1')).toBeVisible({timeout:130000});
    await capture('onboard-'+locale);
 }
 console.log('real reference loading, district and username persistence passed');
 await p.getByText('Find a location across India',{exact:true}).press('Enter');
 const search=p.getByRole('searchbox');
 p.on('response',r=>{if(r.url().includes('/geography/search'))console.log('search status',r.status())});
 await search.fill('zzzznomatchinglocality');
 await expect(p.locator('.geo-search').locator('.v4-empty')).toBeVisible({timeout:130000});
 await capture('reference-empty');
 const code=(await districts.locator('option:checked').innerText()).split('·')[1].trim();await search.fill(code);
 const match=p.locator('.geo-results button').filter({hasText:new RegExp('· '+code+'$')}).first();
 await expect(match).toBeVisible({timeout:130000});
 await match.click();
 await expect(search).toHaveValue('');
 await expect(formSelection()).toBeVisible();
 function formSelection(){return p.locator('.geo-selected').first()}
 console.log('no results and successful retry passed');
 }finally{await b.close()}
})().catch(e=>{console.error(e.message.slice(0,400),e.stack.split('\n').at(-1));process.exitCode=1});
