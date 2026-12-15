const {chromium,expect}=require('@playwright/test');
(async()=>{
 const b=await chromium.launch({args:['--disable-background-networking','--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE localhost, EXCLUDE 127.0.0.1']});
 try{
 const p=await b.newPage({viewport:{width:1366,height:940}});
 p.setDefaultTimeout(90000);await p.goto('http://127.0.0.1:3321/register');
 const form=p.locator('.geo-selector').first();
 await form.locator('summary').first().click();
 async function choose(name,match){
  const field=form.getByRole('combobox',{name,exact:true});
  await expect(field.locator('option').nth(1)).toBeAttached({timeout:15000});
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
  await p.screenshot({path:'../reports/product-completion/enrich/geo-'+region.replace(' ','-')+'.png',fullPage:true});
 }
 }finally{await b.close()}
})().catch(e=>{console.error(e.message.slice(0,350));process.exitCode=1});
