const {chromium,expect}=require('@playwright/test');
(async()=>{
 const browser=await chromium.launch({executablePath:'C:/Program Files/BraveSoftware/Brave-Browser/Application/brave.exe'});
 try{
 const p=await browser.newPage();
 await p.goto('http://127.0.0.1:3320/',{waitUntil:'networkidle'});
 const links=p.locator('#resources article a[target="_blank"]:not([href^="/"])');
 await expect(links).toHaveCount(9);
 for(const link of await links.all()){
  const url=new URL(await link.getAttribute('href'));
  expect(url.protocol).toBe('https:');expect(url.search).toBe('');
  expect(await link.getAttribute('rel')).toContain('noreferrer');
  const [tab]=await Promise.all([p.waitForEvent('popup'),link.press('Enter')]);
  try{
    await tab.waitForLoadState('domcontentloaded',{timeout:18000});
    expect(await tab.evaluate(()=>document.referrer===''&&window.opener===null)).toBe(true);
    const status=await tab.evaluate(()=>performance.getEntriesByType('navigation')[0]?.responseStatus);
    console.log(url.hostname,new URL(tab.url()).hostname,status, (await tab.title()).slice(0,65));
  }catch(e){console.log(url.hostname,e.name)}
  finally{await tab.close()}
 }
 }finally{await browser.close()}
})().catch(e=>{console.error(e.message.slice(0,250));process.exitCode=1})