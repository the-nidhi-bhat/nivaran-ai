const {chromium,expect}=require('@playwright/test');
const files=process.argv.slice(2);if(!files.length)throw Error('Supply synthetic WAV paths in en, hi, mr order');
(async()=>{
 const browser=await chromium.launch({args:['--use-fake-device-for-media-stream']});
 try{
 const context=await browser.newContext({baseURL:'http://127.0.0.1:3320',reducedMotion:'reduce'});
 const p=await context.newPage();
 p.setDefaultTimeout(120000);
 await p.goto('/portals');await p.locator('[data-demo=citizen]').click();await p.waitForURL('/citizen/dashboard');
 await p.goto('/citizen');await p.locator('#voice-reporting summary').click();
 const box=p.locator('.voice-box'),record=box.getByRole('button',{name:'Record',exact:true});
 await context.grantPermissions([]);await record.click();await box.getByRole('alert').waitFor({timeout:12000});
 await expect(p.locator('#complaint-description')).toBeEditable();console.log('denied and typing available');
 // Supply a known synthetic waveform after denial. Keep MediaRecorder and ASR real.
 for(const [i,file] of files.entries()){
 const lang=['en','hi','mr'][i];
 const duration=await p.evaluate(async wav=>{
   const ctx=new AudioContext();
   const buffer=await ctx.decodeAudioData(Uint8Array.from(atob(wav),c=>c.charCodeAt(0)).buffer);
   navigator.mediaDevices.getUserMedia=async constraints=>{
     window.captureOptions=constraints.audio;
     await ctx.resume();
     const dest=ctx.createMediaStreamDestination();
     const source=ctx.createBufferSource();
     source.buffer=buffer;source.connect(dest);source.start(ctx.currentTime+0.2);
     return dest.stream;
   };
   return buffer.duration;
 },require('node:fs').readFileSync(file,'base64'));
 await record.click();
 await box.getByRole('button',{name:'Cancel recording'}).click();await expect(box.locator('audio')).toHaveCount(0);
 console.log('cancel discarded');
 await box.locator('select').selectOption(lang);
 await record.click();await expect(box.locator('select')).toBeDisabled();const stop=box.locator('button').first();await stop.waitFor();
 await expect.poll(()=>p.evaluate(()=>window.captureOptions)).toMatchObject({
   channelCount:{ideal:1},noiseSuppression:{ideal:lang==='en'},echoCancellation:{ideal:lang==='en'}
 });
 await p.waitForTimeout(Math.ceil(duration*1000)+600);await stop.click();await box.locator('audio').waitFor();
 const player=box.locator('audio');
 await player.evaluate(a=>a.play());
 await expect.poll(()=>player.evaluate(a=>a.currentTime)).toBeGreaterThan(0);
 await player.evaluate(a=>a.pause());

 await expect(box.locator('select')).toHaveValue(lang);
 await box.getByRole('checkbox').check();
 const response=p.waitForResponse(r=>r.url().endsWith('/voice/transcribe'),{timeout:180000});
 await box.getByRole('button',{name:/Transcribe/i}).click();
 const res=await response;const data=await res.json();console.log('speech',res.status(),data.status,data.real_call,data.source,data.detected_language,data.transcript);
 expect(data.real_call).toBe(true);expect(data.language_hint).toBe(lang);expect(data.submitted).toBe(false);
 if(process.env.NIVARAN_INDIC_MODEL_DIR){
   expect(data.source).toMatch(lang==='en'?/^faster-whisper:/:/^indicconformer:/);
 }
 await expect(box.locator('textarea')).toHaveValue(data.transcript.normalize('NFC'));
 await expect(box.locator('textarea')).toHaveAttribute('lang',lang);
 await box.locator('textarea').fill('');
 await expect(box.locator('textarea')).toBeEditable();
 await box.locator('textarea').fill(data.transcript);
 await box.screenshot({path:'../reports/acceptance-run/probe27/views/voice-'+lang+'.png'});
 if(i===0){
   await box.locator('textarea').fill('Preserve my review');
   await p.route('**/voice/transcribe',r=>r.abort(),{times:1});
   await box.getByRole('button',{name:/Transcribe/i}).click();
   await box.getByRole('alert').waitFor();
   await expect(box.locator('textarea')).toHaveValue('Preserve my review');
   console.log('failed retry retained edited transcript');
   await p.evaluate(()=>{navigator.mediaDevices.getUserMedia=async()=>{throw new DOMException('Denied','NotAllowedError')}});
   await record.click();
   await box.getByRole('alert').waitFor();
   await expect(box.locator('textarea')).toHaveValue('Preserve my review');
   await expect(player).toBeVisible();
   console.log('replacement permission denial preserved recording and edit');
 }
 const description=p.locator('#complaint-description');
 const prior=await description.inputValue();
 const edited='Reviewed synthetic speech sample '+lang;
 await box.locator('textarea').fill(edited);
 await box.locator('button').last().click();await expect(description).toHaveValue([prior,edited].filter(Boolean).join('\n'));
 console.log('editable transfer passed');
 if(await player.count())await box.getByRole('button',{name:'Clear recording'}).click();
 await expect(player).toHaveCount(0);
 console.log(lang,'preview playback and reset passed');
 }
 await p.getByRole('button',{name:'Sign out'}).click();
 }finally{await browser.close()}
})().catch(e=>{console.error(e.message.slice(0,400));process.exitCode=1})
