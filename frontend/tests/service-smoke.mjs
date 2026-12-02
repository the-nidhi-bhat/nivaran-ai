// Run against a local preview: node tests/service-smoke.mjs [url] [browser executable]
import assert from 'node:assert/strict';
import {spawn} from 'node:child_process';
import {mkdtemp, readFile, writeFile} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {setTimeout as delay} from 'node:timers/promises';

const base = new URL(process.argv[2] ?? 'http://127.0.0.1:3000');
assert.ok(['localhost','127.0.0.1'].includes(base.hostname));
const output = await mkdtemp(join(tmpdir(), 'nivaran-review-'));
const profile = join(output,'browser');
const browser = spawn(process.argv[3] ?? 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe', [
  '--headless=new','--disable-gpu','--no-first-run','--remote-debugging-port=0',
  '--user-data-dir='+profile,'about:blank'
], {windowsHide:true,stdio:'ignore'});
async function waitFor(test, description) {
  for (let i=0;i<120;i++) {
    if (await test()) return;
    await delay(100);
  }
  throw Error('Timed out waiting for '+description);
}
let socket;
let sequence=0;
const pending=new Map();
const exceptions=[];
function command(method,params={}) {
  const id=++sequence;
  return new Promise((resolve,reject)=>{
    const timeout=setTimeout(()=>{pending.delete(id);reject(Error('Browser command timed out: '+method));},15000);
    pending.set(id,{resolve,reject,timeout});
    socket.send(JSON.stringify({id,method,params}));
  });
}
async function evaluate(expression) {
  const result=await command('Runtime.evaluate',{expression,returnByValue:true});
  if(result.exceptionDetails) throw Error(result.exceptionDetails.text);
  return result.result.value;
}
async function screenshot(name) {
  const {data}=await command('Page.captureScreenshot',{format:'png'});
  await writeFile(join(output,name+'.png'),Buffer.from(data,'base64'));
}
try {
  console.log('Review images: '+output);
  let port;
  await waitFor(async()=>{
    try { port=(await readFile(join(profile,'DevToolsActivePort'),'utf8')).split('\n')[0];return port; } catch {return false;}
  },'browser');
  const tabs=await (await fetch('http://127.0.0.1:'+port+'/json/list')).json();
  socket=new WebSocket(tabs.find(tab=>tab.type==='page' && tab.url==='about:blank').webSocketDebuggerUrl);
  await new Promise((resolve,reject)=>{socket.onopen=resolve;socket.onerror=reject;});
  socket.onmessage=({data})=>{
    const msg=JSON.parse(data);
    if(msg.method==='Runtime.exceptionThrown') exceptions.push(msg.params.exceptionDetails.text);
    const job=pending.get(msg.id);
    if(!job) return;
    clearTimeout(job.timeout);
    pending.delete(msg.id);
    if(msg.error) job.reject(Error(msg.error.message)); else job.resolve(msg.result);
  };
  await command('Page.navigate',{url:base.href});
  await command('Runtime.enable');
  await command('Accessibility.enable');
  await command('Emulation.setEmulatedMedia',{features:[{name:'prefers-reduced-motion',value:'reduce'}]});
  const routes=['/','/citizen','/track','/help','/about','/how-it-works','/setu','/officer'];
  for(const path of routes) {
    const url=new URL(path,base).href;
    assert.equal((await fetch(url)).status,200,path);
    await command('Page.navigate',{url});
    await waitFor(()=>evaluate('location.pathname === '+JSON.stringify(path)+' && document.readyState==="complete" && !!document.querySelector("main h1")'),path);
    const headings=new Set();
    for(const lang of ['hi','mr','en']) {
      // Retry until hydration has installed the control's change handler.
      await waitFor(async()=>{
        await evaluate('(()=>{const s=document.querySelector(".service-tools select");s.value='+JSON.stringify(lang)+';s.dispatchEvent(new Event("change",{bubbles:true}));})()');
        return evaluate('document.documentElement.lang === '+JSON.stringify(lang));
      },path+' language '+lang);
      headings.add(await evaluate('document.querySelector("main h1").textContent'));
      for(const width of [360,390,768,1024,1280,1440]) {
        await command('Emulation.setDeviceMetricsOverride',{width,height:900,deviceScaleFactor:1,mobile:false});
        assert.ok(await evaluate('document.documentElement.scrollWidth<=document.documentElement.clientWidth'),path+' overflows at '+width+' in '+lang);
        if(path==='/' && (width===390 || width===1440 && lang==='en')) await screenshot('landing-'+lang+'-'+width);
      }
    }
    // Hindi and Marathi legitimately share some headings, e.g. the officer workspace.
    assert.ok(headings.size>=2,path+' translated headings');
    const {nodes}=await command('Accessibility.getFullAXTree');
    assert.ok(nodes.some(n=>n.role.value==='main'),path+' main landmark');
    assert.ok(nodes.some(n=>n.role.value==='heading' && n.name.value),path+' heading');
    console.log(path+' passed three languages, six widths and accessibility-tree checks');
  }
  await command('Page.navigate',{url:base.href});
  await waitFor(()=>evaluate('location.pathname==="/" && document.readyState==="complete" && !!document.querySelector("main h1")'),'home');
  await command('Input.dispatchKeyEvent',{type:'keyDown',key:'Tab',code:'Tab',windowsVirtualKeyCode:9});
  await command('Input.dispatchKeyEvent',{type:'keyUp',key:'Tab',code:'Tab',windowsVirtualKeyCode:9});
  assert.ok(await evaluate('document.activeElement.matches(".skip-content:focus-visible")'));
  await evaluate('document.querySelector(".service-tools button[aria-pressed]").click()');
  await waitFor(()=>evaluate('document.documentElement.dataset.easy==="true"'),'Easy Mode');
  await screenshot('easy-mode');
  assert.deepEqual(exceptions,[]);
} finally {
  socket?.close();
  browser.kill();
}
