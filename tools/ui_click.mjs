// Clicks through the library page in a headless Edge: node tools/ui_click.mjs <syx file> <picture folder>   (needs tools/esp_sim.py running on 8099)
import { spawn } from 'node:child_process'; import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path';
const [syx, out] = process.argv.slice(2), prof = fs.mkdtempSync(path.join(os.tmpdir(), 'edge_')), U = 'http://127.0.0.1:8099';
const p = spawn('C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe', ['--headless=new', '--remote-debugging-port=9333', '--user-data-dir=' + prof, '--no-first-run', '--window-size=390,844', 'about:blank']);
const sleep = t => new Promise(r => setTimeout(r, t)); let tab; for (let i = 0; i < 40 && !tab; i++) { await sleep(250); try { tab = (await (await fetch('http://127.0.0.1:9333/json')).json()).find(t => t.type == 'page'); } catch {} }
const ws = new WebSocket(tab.webSocketDebuggerUrl); await new Promise(r => ws.onopen = r); let id = 0; const w = {}, errs = []; let reply = [];
ws.onmessage = e => { const m = JSON.parse(e.data); if (m.id) { w[m.id]?.(m.result ?? m.error); delete w[m.id]; } else if (m.method == 'Runtime.exceptionThrown') errs.push(m.params.exceptionDetails.exception?.description);
  else if (m.method == 'Page.javascriptDialogOpening') { const a = reply.shift() ?? { accept: false }; console.log('   dialog:', m.params.message); send('Page.handleJavaScriptDialog', a); } };
const send = (method, params = {}) => new Promise(r => { w[++id] = r; ws.send(JSON.stringify({ id, method, params })); });
const ev = async x => { const r = await send('Runtime.evaluate', { expression: x, awaitPromise: true, returnByValue: true }); if (r.exceptionDetails) throw Error(r.exceptionDetails.exception?.description); return r.result?.value; };
const shot = async n => fs.writeFileSync(path.join(out, n + '.png'), Buffer.from((await send('Page.captureScreenshot')).data, 'base64'));
const until = async (x, t = 15000) => { for (const s = Date.now(); Date.now() - s < t; await sleep(100)) if (await ev(x)) return true; return false; };
const click = async sel => { const b = await ev(`(()=>{const e=${sel};if(!e)return null;e.scrollIntoView({block:'center'});const r=e.getBoundingClientRect();return [r.x+r.width/2,r.y+r.height/2]})()`); if (!b) throw Error('nothing to click: ' + sel);
  for (const type of ['mousePressed', 'mouseReleased']) await send('Input.dispatchMouseEvent', { type, x: b[0], y: b[1], button: 'left', clickCount: 1 }); };
const item = t => `[...document.querySelectorAll('dialog button')].find(b=>b.textContent==${JSON.stringify(t)})`, row = i => `document.querySelectorAll('.p')[${i}].children`;
let bad = 0; const ok = (n, g, x = '') => { if (!g) bad++; console.log(g ? 'pass ' : 'FAIL ', n, x); }; const now = () => ev(`document.getElementById('now').textContent`);
try {
  await send('Page.enable'); await send('Runtime.enable'); await send('Emulation.setDeviceMetricsOverride', { width: 390, height: 844, deviceScaleFactor: 2, mobile: true }); await send('Page.navigate', { url: U });
  ok('empty library explains itself', await until(`document.getElementById('none').textContent.includes('No patches yet')`)); await shot('1_empty');
  await click(`document.getElementById('bm')`); await sleep(200); await shot('2_bank_menu'); await click(item('Close')); await sleep(300); ok('menu closes', !(await ev(`document.getElementById('dg').open`)));
  const doc = await send('DOM.getDocument'), n = await send('DOM.querySelector', { nodeId: doc.root.nodeId, selector: '#fi' }); await send('DOM.setFileInputFiles', { nodeId: n.nodeId, files: [syx] });
  ok('import shows 64 patches', await until(`document.querySelectorAll('.p').length==64`), await now());
  await click(row(4) + '[0]'); ok('tap loads the patch', await until(`document.querySelector('.p.on')?.dataset.i=='4'`)); await until(`document.getElementById('now').textContent.startsWith('Loaded')`); ok('status line', (await now()).startsWith('Loaded: Juno Pad'), await now()); await shot('3_loaded');
  await ev(`document.getElementById('q').focus()`); await send('Input.insertText', { text: 'bass' }); ok('search', await until(`document.querySelectorAll('.p').length==4`)); await click(row(1) + '[0]'); ok('search hit loads the right number', await until(`S.slot==23`)); await shot('4_search');
  await ev(`(()=>{const q=document.getElementById('q');q.value='';q.oninput()})()`);
  await click(row(1) + '[1]'); await sleep(150); await shot('5_patch_menu'); reply = [{ accept: true, promptText: 'Acid <b>"1"' }]; await click(item('Rename')); ok('rename, odd characters shown as text', await until(`N[1]=='Acid <b>"1"'`));
  await click(row(2) + '[1]'); await sleep(150); reply = [{ accept: false }]; await click(item('Delete')); await sleep(1500); ok('delete asks first', await ev(`N.length==64`));
  await click(row(2) + '[1]'); await sleep(150); reply = [{ accept: true }]; await click(item('Delete')); ok('delete', await until(`N.length==63&&N[2]=='Rave Stab'`));
  reply = [{ accept: true, promptText: 'My sound' }]; await click(`document.getElementById('sv')`); ok("save what's playing", await until(`N.length==64&&N[63]=='My sound'`), await now()); ok('saved one is marked', await until(`document.querySelector('.p.on')?.dataset.i=='63'`));
  await click(`document.getElementById('bm')`); await sleep(150); reply = [{ accept: true, promptText: 'Empty one' }]; await click(item('New empty bank')); ok('new bank is chosen', await until(`bank=='Empty one'&&!document.getElementById('none').hidden`));
  await click(`document.getElementById('bm')`); await sleep(150); reply = [{ accept: true }]; await click(item('Delete bank')); ok('delete bank goes back to the other', await until(`B.length==1&&bank=='JV Dance'&&N.length==64`));
  await fetch(U + '/lib/step?d=1', { method: 'POST', headers: { 'X-Rosetta': '1' } }); ok('a step from a button shows up by itself', await until(`S.slot==0&&document.querySelector('.p.on')?.dataset.i=='0'`));
  ok('nothing wider than the phone', await ev(`document.documentElement.scrollWidth<=390`), await ev('document.documentElement.scrollWidth')); ok('no script errors', !errs.length, errs.join('\n'));
  await send('Page.navigate', { url: U + '/lab' }); ok('lab page still works', await until(`document.getElementById('keys')?.children.length==11`));
} catch (e) { bad++; console.log('FAIL ', e.message, errs.join('\n')); }
await send('Browser.close').catch(() => {}); p.kill(); await sleep(500); try { fs.rmSync(prof, { recursive: true, force: true }); } catch {} console.log(bad ? bad + ' failed' : 'all passed'); process.exit(bad ? 1 : 0);
