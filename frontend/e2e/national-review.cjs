const {chromium,expect}=require('@playwright/test');
(async()=>{
 const b=await chromium.launch({executablePath:'C:/Program Files/BraveSoftware/Brave-Browser/Application/brave.exe',args:['--disable-background-networking','--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE localhost, EXCLUDE 127.0.0.1']});
 try{
 const p=await b.newPage({viewport:{width:1366,height:940}});
 p.setDefaultTimeout(90000);await p.goto('http://127.0.0.1:3320/register');
 let form=p.locator('.geo-selector').first();
 await form.locator('summary').first().click();
 async function choose(name,match){
  const field=form.getByRole('combobox',{name,exact:true});
  await expect(field.locator('option').nth(1)).toBeAttached({timeout:90000});
  const option=match?field.locator('option').filter({hasText:match}).first():field.locator('option').nth(1);
  const value=await option.getAttribute('value',{timeout:5000});
  await field.selectOption(value);await expect(field).toHaveValue(value);
  console.log(name,await option.innerText());
 }
 for(const region of ['Andhra Pradesh','Goa','Chandigarh']){
  await choose('State or union territory',new RegExp(region,'i'));
  await choose('District');
  if(region!=='Chandigarh')await choose('Subdistrict');
  await choose('Locality');
  await expect(form.locator('.geo-selected')).toContainText(new RegExp(region,'i'));
  await p.screenshot({path:'../reports/product-completion/closure/geo-'+region.replace(' ','-')+'.png',fullPage:true});
 }
 await p.getByRole('button',{name:'Fill sample details'}).click();
 const pass=require('node:crypto').randomBytes(24).toString('hex');
 for(const field of ['new_password','confirmation'])await p.locator('input[name='+field+']').fill(pass);
 const created=p.waitForResponse(r=>r.url().endsWith('/auth/register')&&r.request().method()==='POST');
 await p.locator('form button[type=submit]').click();
 const result=await created;console.log('national registration',result.status());expect(result.status()).toBe(201);
 await p.waitForURL('**/citizen/dashboard');
 const profile=await p.evaluate(async()=>{
   const res=await fetch('http://127.0.0.1:8320/api/auth/me',{headers:{Authorization:'Bearer '+sessionStorage.getItem('nivaran_access_token')}});
   const user=await res.json();
   const {district_code,locality_code}=(user.user||user).profile;
   return {district_code,locality_code};
 });
 expect(profile.district_code).toBeTruthy();expect(profile.locality_code).toBeTruthy();
 await p.waitForURL('**/citizen/dashboard');
 await p.goto('http://127.0.0.1:3320/citizen');form=p.locator('.geo-selector').first();
 await form.locator('summary').first().click();
 await choose('State or union territory',/Goa/i);await choose('District');await choose('Subdistrict');await choose('Locality');
 await p.locator('#complaint-description').fill('Synthetic test only. The road surface has potholes near the bus stop.');
 await p.locator('#complaint-category').selectOption('C001');
 for(const lang of ['mr','hi','en']){
  await p.locator('.citizen-tools select').selectOption(lang);await expect(p.locator('#complaint-category')).toHaveValue('C001');
  await expect(p.locator('#complaint-description')).toHaveValue(/Synthetic test/);
  await expect(form.locator('.geo-selected')).toBeVisible();
 }
 await p.getByRole('button',{name:'Continue',exact:true}).click();
 await p.getByRole('button',{name:'Save draft and continue'}).waitFor();
 await p.screenshot({path:'../reports/product-completion/closure/geo-review.png'});
 console.log('incident review and language retention passed, no submission');
 await p.getByRole('button',{name:'Sign out'}).click();
 }finally{await b.close()}
})().catch(e=>{console.error(e.message.slice(0,350));process.exitCode=1});
