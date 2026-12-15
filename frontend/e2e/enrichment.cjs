const {chromium,expect}=require('@playwright/test');
(async()=>{
const b=await chromium.launch({args:['--disable-background-networking','--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE localhost, EXCLUDE 127.0.0.1']});
try{
const p=await b.newPage({baseURL:'http://127.0.0.1:3320',reducedMotion:'reduce'});
p.setDefaultTimeout(90000);
p.on('pageerror',e=>console.log(e.name));
for(const [url,sel,name] of [['/citizen','.citizen-entry','gate'],['/','#resources','resources'],['/','#about','about-home'],['/','#help','inclusion'],['/register','.demo-box','join']]){
 await p.goto(url);await p.locator(sel).first().waitFor();
 if(name==='join'){await p.locator('.demo-box button').first().click();console.log('synthetic',await p.locator('input').evaluateAll(a=>a.some(i=>i.value.endsWith('@example.test'))))}
 if(name==='resources'){const links=p.locator('#resources article>a');await expect(links).toHaveCount(9);console.log('secure',await links.evaluateAll(a=>a.every(x=>x.target==='_blank'&&x.rel.includes('noreferrer')&&x.protocol==='https:')))}
 for(const width of [1280,390]){
 await p.setViewportSize({width,height:900});await p.locator(sel).first().scrollIntoViewIfNeeded();
 await p.locator(sel+' img').evaluateAll(a=>Promise.all(a.map(i=>{i.loading='eager';return i.decode()})));
 console.log(name,width,await p.evaluate(()=>document.documentElement.scrollWidth-innerWidth));
 await p.locator(sel).first().screenshot({path:'../reports/product-completion/enrich/'+name+width+'.png'});
 }
}
}finally{await b.close()}
})()
