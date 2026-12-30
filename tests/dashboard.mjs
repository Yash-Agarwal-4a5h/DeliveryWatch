// Optional end-to-end checks for the bundled synthetic report. Node 22+, Chrome.
import assert from 'node:assert/strict';
import {spawn} from 'node:child_process';
import {mkdtempSync, writeFileSync, rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {once} from 'node:events';
import {setTimeout as wait} from 'node:timers/promises';

const dir=mkdtempSync(join(tmpdir(),'dw-chrome-'));
const chrome=process.env.CHROME || (process.platform==='win32'
  ? 'C:/Program Files (x86)/Google/Chrome/Application/chrome.exe' : 'google-chrome');
const browser=spawn(chrome,['--headless','--disable-background-networking','--disable-extensions',
  '--no-first-run','--disable-gpu','--user-data-dir='+dir,'--remote-debugging-port=0','about:blank'],
  {windowsHide:true});
let log='',id=0,ws;
const pending=new Map(), errors=[];
browser.stderr.on('data',chunk=>{log+=chunk});
try{
 for(let i=0;i<120&&!log.includes('DevTools listening');i++)await wait(100);
 const port=log.match(/DevTools listening on ws:\/\/127.0.0.1:(\d+)/)?.[1];
 assert.ok(port,log);
 const pages=await fetch('http://127.0.0.1:'+port+'/json/list').then(r=>r.json());
 ws=new WebSocket(pages.find(p=>p.type==='page').webSocketDebuggerUrl);
 await once(ws,'open');
 ws.onmessage=event=>{
  const msg=JSON.parse(event.data);
  if(msg.method==='Runtime.exceptionThrown')errors.push(msg.params.exceptionDetails.exception?.description);
  if(msg.id)pending.get(msg.id)(msg);
 };
 function send(method,params={}){
  const call=++id;
  return new Promise(resolve=>{
   pending.set(call,resolve);ws.send(JSON.stringify({method,params,id:call}));
  }).then(msg=>{pending.delete(call);assert.ok(!msg.error,JSON.stringify(msg.error));return msg.result});
 }
 async function run(expression){
  const r=await send('Runtime.evaluate',{expression,awaitPromise:true,returnByValue:true});
  assert.ok(!r.exceptionDetails,r.exceptionDetails?.exception?.description);
  return r.result.value;
 }
 async function size(width,height){
  await send('Emulation.setDeviceMetricsOverride',{width,height,deviceScaleFactor:1,mobile:false});
  await wait(200);
 }
 async function screenshot(name){
  if(process.env.DW_SHOTS)writeFileSync(join(process.env.DW_SHOTS,name+'.png'),
    Buffer.from((await send('Page.captureScreenshot')).data,'base64'));
 }
 await send('Runtime.enable');
 await size(1440,990);
 await send('Page.navigate',{url:new URL('../report/dashboard.html',import.meta.url).href});
 for(let i=0;i<100&&!await run('document.querySelectorAll(".hit").length');i++)await wait(100);
 assert.deepEqual(errors,[]);
 await screenshot('desktop');
 assert.equal(await run('current.length'),3471);
 assert.equal(await run('previous.length>0 && comparison'),true);
 assert.equal(await run('document.querySelectorAll(".hit").length'),30);
 await run("document.querySelector('[data-grain=Week]').click()");
 await wait(100);
 assert.equal(await run('document.querySelectorAll(".hit").length'),5);
 await run("$('dates').click();$('from').value='2026-11-11';$('through').value='2026-11-10';$('range').requestSubmit()");
 assert.equal(await run("$('warning').textContent.length>0"),true);
 await run("$('through').value='2026-11-11';$('range').requestSubmit()");
 assert.equal(await run("current.every(r=>r.delivered==='2026-11-11')&&current.length>0"),true);
 await run("$('reset').click();document.querySelector('[data-orders=late]').click()");
 assert.equal(await run('matches.every(r=>r.days>0)&&matches.length>20'),true);
 await run("$('next').click();$('orders').querySelector('button').click()");
 assert.equal(await run("$('detailTitle').textContent==='Order '+matches[20].order_id"),true);
 await run("$('detail').close();$('search').value='no_matches_xyz';renderOrders()");
 assert.equal(await run("$('export').disabled"),true);
 await run("navigate('reviews');document.querySelector('[data-orders=mentions]').click()");
 assert.equal(await run("matches.length>20&&matches.every(r=>r.days>0&&r.score<3&&['Both','Delay'].includes(r.topic))"),true);
 await run("HTMLAnchorElement.prototype.click=function(){window.downloadText=fetch(this.href).then(r=>r.text())};$('export').click()");
 assert.equal(await run("downloadText.then(t=>t.split('\\n').length===matches.length+1)"),true);
 await run("navigate('regions');document.querySelector('[data-region=SP]').click()");
 assert.equal(await run("matches.every(r=>r.region==='SP')&&matches.length>0"),true);
 await run("navigate('pipeline');$('revisions').click();$('orders').querySelector('button').click()");
 assert.equal(await run("$('detailBody').querySelectorAll('tbody tr').length"),2);
 await run("$('detail').close();navigate('overview');start=last-29;grain='Day';update()");
 await size(390,844);
 await screenshot('mobile');
 for(const key of ['overview','regions','reviews','orders','pipeline']){
   await run("navigate('"+key+"')");
   assert.ok(await run('document.documentElement.scrollWidth<=innerWidth'),key);
 }
 assert.deepEqual(errors,[]);
 console.log('Desktop and mobile dashboard checks passed.');
}finally{
 if(ws?.readyState===1){ws.send(JSON.stringify({method:'Browser.close',id:++id}));ws.close()}
 if(browser.exitCode===null){
  await Promise.race([once(browser,'exit'),wait(1500)]);
  if(browser.exitCode===null)browser.kill();
 }
 try{rmSync(dir,{recursive:true,force:true,maxRetries:5,retryDelay:200})}
 catch(err){console.warn('Temporary profile still in use:', dir)}
}
