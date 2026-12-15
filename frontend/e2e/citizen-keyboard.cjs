const {chromium,expect}=require('@playwright/test');
const account=JSON.parse(process.env.DEMO_ACCOUNTS).citizen;
delete process.env.DEMO_ACCOUNTS;
(async()=>{
 const b=await chromium.launch({args:['--disable-background-networking','--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE localhost, EXCLUDE 127.0.0.1']});
 try {
  const p=await b.newPage({baseURL:'http://127.0.0.1:3320',reducedMotion:'reduce'});
  p.setDefaultTimeout(90000);
  const errors=[];
  p.on('pageerror',e=>errors.push(e.name));
  p.on('console',m=>{if(m.type()==='error')errors.push('console')});
  p.on('response',r=>{if(r.status()>=400)errors.push(r.status())});
  const runKey=async target=>{
    for(let i=0;i<70;i++){
      await p.keyboard.press('Tab');
      if(await target.evaluate(e=>e===document.activeElement)){
        expect(await target.evaluate(e=>e.matches(':focus-visible'))).toBeTruthy();
        return;
      }
    }
    throw Error('Tab target unavailable');
  };
  const enter=async target=>{await runKey(target);await p.keyboard.press('Enter')};
  await p.goto('/');await p.waitForLoadState('networkidle');
  await enter(p.locator('.primary-action[href="/citizen"]').first());
  const guest=p.locator('.citizen-entry a[href*="login"]');
  const input=p.locator('textarea[name=description]');
  const login=async()=>{
    await guest.waitFor();await enter(guest);
    const choose=p.getByRole('button',{name:'Use demo username'});
    await choose.waitFor();await enter(choose);
    const pw=p.locator('input[name=password]');
    await expect(pw).toBeFocused();
    await p.keyboard.insertText(account.password);await p.keyboard.press('Enter');
    await input.waitFor();await p.waitForLoadState('networkidle');
    expect(new URL(p.url()).pathname).toBe('/citizen');
  };
  await login();
  await p.reload();await input.waitFor();
  await p.locator('.citizen-nav a[href="/citizen/dashboard"]').press('Enter');
  await p.locator('.citizen-heading').waitFor();
  await p.locator('.citizen-nav a[href="/citizen"]').press('Enter');await input.waitFor();
  await input.fill('Synthetic local road issue');
  for(const lang of ['hi','mr','en']){
    await p.locator('.citizen-tools select').selectOption(lang);
    await p.locator('.citizen-tools button').press('Space');
    await expect(input).toHaveValue('Synthetic local road issue');
  }
  console.log('Keyboard entry, focus, refresh, return from dashboard and edited description passed');
  await p.screenshot({path:'../reports/product-completion/enrich/key-entry.png'});
  const ended=await p.evaluate(async()=>{
    const response=await fetch('http://127.0.0.1:8320/api/auth/logout',{method:'POST',headers:{Authorization:'Bearer '+sessionStorage.getItem('nivaran_access_token')}});
    sessionStorage.setItem('nivaran_access_token_expiry',String(Date.now()-1000));return response.ok;
  });
  expect(ended).toBeTruthy();await guest.waitFor();await expect(input).toHaveCount(0);
  await p.screenshot({path:'../reports/product-completion/enrich/key-expired.png'});
  await login();
  await p.getByRole('button',{name:'Sign out'}).press('Enter');
  await p.waitForURL('/login');
  console.log('Expiry, reauthentication and logout passed. Errors',JSON.stringify(errors));
  expect(errors).toEqual([]);
 } finally {await b.close()}
})().catch(e=>{console.error(e.name,e.stack.split('\n').filter(l=>l.includes('citizen-keyboard.cjs')).join(' '));process.exitCode=1});
