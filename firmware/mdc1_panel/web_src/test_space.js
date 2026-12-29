// Test of page_space.html without a browser: node test_space.js
// Loads the page's script with stubbed document / WebSocket / localStorage / fetch and a fake clock, then checks the numbers and the bytes it sends.
const fs = require('fs'), vm = require('vm'), path = require('path'), assert = require('assert');
const file = path.join(__dirname, 'page_space.html'), html = fs.readFileSync(file, 'utf8');
const scripts = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)].map(m => m[1]);
let passed = 0; const ok = (name, fn) => { fn(); passed++; console.log('ok   ' + name); };

function world(hostname, store) {
  const w = { sent: [], posts: [], store: { ...store }, clock: 1000, timers: [], els: {}, sockets: 0 };
  const ctx2d = new Proxy({}, { get: (t, k) => k in t ? t[k] : () => ctx2d, set: (t, k, v) => { t[k] = v; return true; } });
  const el = id => ({ id, children: [], style: {}, dataset: {}, attrs: {}, value: '', textContent: '', innerHTML: '', disabled: false,
    classList: { s: new Set(), toggle(c, v) { v ? this.s.add(c) : this.s.delete(c); }, contains(c) { return this.s.has(c); } },
    setAttribute(k, v) { this.attrs[k] = String(v); }, appendChild(c) { this.children.push(c); return c; }, add(o) { this.children.push(o); },
    getContext: () => ctx2d, getBoundingClientRect: () => ({ left: 0, top: 0, width: 600, height: 600 }), setPointerCapture() {} });
  let tid = 0;
  const sandbox = {
    console, location: { hostname, protocol: hostname ? 'http:' : 'file:' },
    document: { getElementById: id => w.els[id] || (w.els[id] = el(id)), createElement: () => el(''), querySelectorAll: () => [] },
    localStorage: w.store, performance: { now: () => w.clock }, requestAnimationFrame: () => 0,
    setTimeout: (fn, ms) => { w.timers.push({ id: ++tid, t: w.clock + (ms || 0), fn }); return tid; },
    clearTimeout: id => { w.timers = w.timers.filter(x => x.id !== id); },
    Option: function (text, value) { this.text = text; this.value = value; },
    AbortController: function () { this.signal = {}; this.abort = () => {}; },
    WebSocket: function (url) { if (!hostname) throw new Error('a socket was opened without a host'); w.sockets++; w.url = url; this.readyState = 1; this.send = b => w.sent.push(Array.from(b)); },
    fetch: (url, o) => { if (!hostname) throw new Error('fetch was called without a host'); w.posts.push({ url, o, t: w.clock }); return Promise.resolve({ ok: true, text: async () => '' }); },
  };
  w.ctx = vm.createContext(sandbox);
  vm.runInContext('var RND=.5;Math.random=()=>RND', w.ctx);            // no luck in the timing: every wait is its middle value (a test may set RND)
  vm.runInContext(scripts[0], w.ctx, { filename: 'page_space.html<script>' });
  w.run = code => { const v = vm.runInContext(code, w.ctx); return v && typeof v == 'object' ? JSON.parse(JSON.stringify(v)) : v; };   // a copy: arrays of the page's world are not this world's arrays
  w.$ = id => w.els[id];
  w.settle = () => new Promise(r => setImmediate(r));                  // lets the fetch promises run
  w.advance = async (ms, frame) => {                                   // fake time: timers in order; with frame, the page's tick() every 16 ms
    const end = w.clock + ms; let nextFrame = w.clock + 16;
    for (;;) {
      const due = w.timers.filter(x => x.t <= end).sort((a, b) => a.t - b.t || a.id - b.id)[0];
      const tf = frame && nextFrame <= end ? nextFrame : Infinity;
      if (!due && tf === Infinity) break;
      if (due && due.t <= tf) { w.timers = w.timers.filter(x => x !== due); w.clock = Math.max(w.clock, due.t); due.fn(); await w.settle(); }
      else { w.clock = tf; nextFrame += 16; w.run('tick()'); }
    }
    w.clock = end; await w.settle();
  };
  return w;
}

(async () => {
  // ---- the file itself
  ok('one script, under 40 KB, nothing from outside', () => {
    assert.strictEqual(scripts.length, 1);
    assert.ok(fs.statSync(file).size < 40000, 'size ' + fs.statSync(file).size);
    for (const bad of [/s2000/i, /akai/i, /animal/i, /\/fx/, /\/lite/, /https?:\/\//, /\bsrc=/, /<link/i, /@import/, /url\(/]) assert.ok(!bad.test(html), 'found ' + bad);
    assert.ok(html.includes('<title>Rosetta JV space</title>') && html.includes('name=theme-color content="#1b1d21"') && html.includes('href="/"'));
    new vm.Script(scripts[0]);                                          // throws on a syntax error
  });

  const w = world('jv.test');
  ok('socket: ws://<host>:81/', () => { assert.strictEqual(w.url, 'ws://jv.test:81/'); assert.strictEqual(w.sockets, 1); });

  // ---- pan, volume, velocity
  ok('pan: left 1, middle 64, right 127', () => {
    assert.deepStrictEqual([w.run('panOf(-1)'), w.run('panOf(0)'), w.run('panOf(1)'), w.run('panOf(-.5)'), w.run('panOf(.2)')], [1, 64, 127, 33, 77]);
  });
  ok('volume: near loud, far quiet, behind a bit quieter', () => {
    assert.strictEqual(w.run('volOf(0,0)'), 127);
    assert.strictEqual(w.run('volOf(.1,0)'), Math.round(127 * (1 - .055)));     // near: 120
    assert.strictEqual(w.run('volOf(1,0)'), 57);                                // far right
    assert.strictEqual(w.run('volOf(-1,0)'), 57);                               // far left
    assert.strictEqual(w.run('volOf(0,-1)'), 57);                               // far in front
    assert.strictEqual(w.run('volOf(0,1)'), Math.round(127 * .45 * .85));       // far behind: 49
    assert.ok(w.run('volOf(0,.5)') < w.run('volOf(0,-.5)'));
  });
  ok('velocity: VEL NEAR in the middle, VEL FAR at the edge', () => {
    const v = (x, y) => w.run(`velOf({lo:40,hi:100},${x},${y})`);
    assert.deepStrictEqual([v(0, 0), v(.5, 0), v(1, 0), v(-1, 0), v(0, 1)], [100, 70, 40, 40, 32]);
    assert.strictEqual(w.run('velOf({lo:100,hi:40},0,0)'), 100);                // the two the wrong way round
    assert.strictEqual(w.run('velOf({lo:1,hi:1},0,1)'), 1);                     // never 0: that would be a note off
  });
  ok('defaults: 8 parts on a C minor chord', () => {
    assert.deepStrictEqual(w.run('A.map(a=>a.n)'), [36, 48, 55, 60, 63, 67, 72, 75]);
    assert.strictEqual(w.run('A.length'), 8);
  });

  // ---- a call: CC 10, CC 7, note on, on the part's channel; note off after its length
  await (async () => {
    w.sent.length = 0; w.run('A[2].x=-1;A[2].y=0;A[2].path=null;fire(A[2])');
    ok('call of part 3 at the far left: B2 0A 01, B2 07 39, 92 37 2D', () => assert.deepStrictEqual(w.sent, [[0xB2, 10, 1], [0xB2, 7, 57], [0x92, 55, 45]]));
    await w.advance(3999); ok('the note still sounds before its length is over', () => assert.strictEqual(w.sent.length, 3));
    await w.advance(2); ok('note off after LENGTH (4 s)', () => assert.deepStrictEqual(w.sent[3], [0x82, 55, 0]));
    w.sent.length = 0; w.run('A[5].x=.2;A[5].y=0;fire(A[5])');
    ok('call of part 6 near, a bit right: B5 0A 4D, B5 07 71, 95 43 60', () => assert.deepStrictEqual(w.sent, [[0xB5, 10, 77], [0xB5, 7, 113], [0x95, 67, 96]]));
    w.run('A[5].x=.8'); w.clock += 60; w.run('tick()');
    ok('a sounding note follows its part: new pan and volume, no new note', () => assert.deepStrictEqual(w.sent.slice(3), [[0xB5, 10, 114], [0xB5, 7, 71]]));
    w.sent.length = 0; w.run('fire(A[5])');
    ok('a new call ends the old note of that part first', () => assert.deepStrictEqual(w.sent.map(m => m[0]), [0x85, 0xB5, 0xB5, 0x95]));
    await w.advance(5000);
  })();

  // ---- the room: DT1 through /sx
  ok('DT1 checksum', () => {
    assert.strictEqual(w.run('hex(dt1(13,3))'), 'f0 41 10 46 12 00 00 10 0d 03 60 f7');     // the example of the task
    for (const [a, v] of [[13, 7], [14, 100], [15, 127], [14, 0]]) {
      const m = w.run(`dt1(${a},${v})`), sum = m.slice(5, -2).reduce((p, q) => p + q, 0);
      assert.strictEqual((sum + m[m.length - 2]) % 128, 0); assert.strictEqual(m[m.length - 2], (128 - sum % 128) % 128);
      assert.deepStrictEqual(Array.from(m.slice(0, 9)), [0xF0, 0x41, 0x10, 0x46, 0x12, 0, 0, 0x10, a]); assert.strictEqual(m[m.length - 1], 0xF7);
    }
    assert.strictEqual(w.run('hex(dt1(14,100))'), 'f0 41 10 46 12 00 00 10 0e 64 7e f7');
  });
  await (async () => {
    ok('nothing was sent to the reverb before ROOM was touched', () => assert.strictEqual(w.posts.length, 0));
    for (let v = 1; v <= 30; v++) { w.$('rl').value = String(v); w.$('rl').oninput(); w.clock += 5; }      // a slider moving for 150 ms
    await w.settle(); await w.advance(500);
    ok('slider: at most one /sx per 60 ms, the last value always', () => {
      assert.ok(w.posts.length >= 3 && w.posts.length <= 6, 'posts ' + w.posts.length);
      for (let i = 1; i < w.posts.length; i++) assert.ok(w.posts[i].t - w.posts[i - 1].t >= 60, 'gap ' + (w.posts[i].t - w.posts[i - 1].t));
      const level = w.posts.filter(p => p.o.body.startsWith('f0 41 10 46 12 00 00 10 0e'));
      assert.strictEqual(level[level.length - 1].o.body, w.run('hex(dt1(14,30))'));
      for (const p of w.posts) { assert.ok(/^\/sx(\?|$)/.test(p.url)); assert.strictEqual(p.o.method, 'POST'); assert.strictEqual(p.o.headers['Content-Type'], 'text/plain');
        assert.ok(/^f0 41 10 46 12 00 00 10 0[def] [0-7][0-9a-f] [0-7][0-9a-f] f7$/.test(p.o.body), p.o.body); }
      assert.ok(w.posts.some(p => p.o.body.startsWith('f0 41 10 46 12 00 00 10 0d')) && w.posts.some(p => p.o.body.startsWith('f0 41 10 46 12 00 00 10 0f')), 'the first touch sends type and time too');
    });
    w.posts.length = 0; w.$('rt').value = '7'; w.$('rt').onchange(); await w.advance(200);
    ok('reverb type PAN-DELAY = one message, value 7', () => assert.deepStrictEqual(w.posts.map(p => p.o.body), ['f0 41 10 46 12 00 00 10 0d 07 5c f7']));
  })();

  // ---- PLAY for two minutes of fake time
  await (async () => {
    w.run('A[7].on=0'); w.sent.length = 0; w.posts.length = 0; w.$('go').onclick();
    await w.advance(120000, true);
    const ons = w.sent.filter(m => (m[0] & 0xF0) == 0x90);
    ok('PLAY: notes only on channels 1-7 here (part 8 is off), CC 10 then CC 7 right before each', () => {
      assert.ok(ons.length > 0);
      w.sent.forEach((m, i) => { assert.strictEqual(m.length, 3); assert.ok((m[0] & 15) < 7, 'channel ' + ((m[0] & 15) + 1));
        if ((m[0] & 0xF0) == 0x90) { assert.deepStrictEqual(w.sent[i - 2].slice(0, 2), [0xB0 | m[0] & 15, 10]); assert.deepStrictEqual(w.sent[i - 1].slice(0, 2), [0xB0 | m[0] & 15, 7]); assert.ok(m[2] >= 1); } });
    });
    ok('PLAY: slow music, ' + ons.length + ' notes in 2 minutes with 7 parts on', () => assert.ok(ons.length >= 30 && ons.length <= 120));
    ok('only note on/off, CC 7 and CC 10 while it plays', () => { for (const m of w.sent) assert.ok([0x80, 0x90].includes(m[0] & 0xF0) || ((m[0] & 0xF0) == 0xB0 && [7, 10].includes(m[1])), m.join(' ')); });
    ok('PLAY sent the room once it had been touched', () => assert.strictEqual(w.posts.length, 3));
    w.sent.length = 0; w.$('go').onclick(); const stop = w.sent.slice();
    ok('STOP: notes off, then B0 7B 00, B0 0A 40, B0 79 00, B0 07 7F, E0 00 40 on each channel it used', () => {
      const ch0 = stop.filter(m => (m[0] & 15) == 0 && (m[0] & 0xF0) != 0x80);
      assert.deepStrictEqual(ch0, [[0xB0, 123, 0], [0xB0, 10, 64], [0xB0, 121, 0], [0xB0, 7, 127], [0xE0, 0, 64]]);
      assert.ok(!stop.some(m => (m[0] & 15) == 7), 'part 8 was not touched');
    });
    await w.advance(20000, true);
    ok('nothing after STOP', () => assert.strictEqual(w.sent.length, stop.length));
    w.sent.length = 0; w.$('hush').onclick();
    ok('ALL QUIET: the same five messages on all 8 channels', () => { assert.strictEqual(w.sent.length, 40); assert.deepStrictEqual([...new Set(w.sent.map(m => m[0] & 15))], [0, 1, 2, 3, 4, 5, 6, 7]); });
  })();

  // ---- drag, REC path, scenes, storage
  await (async () => {
    const ev = (x, y) => ({ pointerId: 1, clientX: 300 + x * 280, clientY: 300 + y * 280 }), cv = w.$('sp');
    w.run('A[0].x=0;A[0].y=-.3;A[0].path=null');
    cv.onpointerdown(ev(0, -.3)); cv.onpointermove(ev(.5, .5)); cv.onpointerup(ev(.5, .5));
    ok('drag moves a part', () => { assert.strictEqual(w.run('sel'), 0); assert.ok(Math.abs(w.run('A[0].x') - .5) < 1e-9 && Math.abs(w.run('A[0].y') - .5) < 1e-9); });
    cv.onpointerdown(ev(.5, .5)); cv.onpointermove(ev(3, 0)); cv.onpointerup(ev(3, 0));
    ok('a part stays inside the circle', () => assert.ok(Math.abs(w.run('Math.hypot(A[0].x,A[0].y)') - 1) < 1e-9));
    w.$('rec').onclick(); cv.onpointerdown(ev(1, 0));
    for (let i = 1; i <= 20; i++) { w.clock += 50; cv.onpointermove(ev(1 - i * .1, 0)); }
    cv.onpointerup(ev(-1, 0)); w.$('rec').onclick();
    ok('REC + drag = a path that loops', () => {
      assert.ok(w.run('A[0].path.length') > 10);
      const L = w.run('A[0].path[A[0].path.length-1][0]'), t0 = w.run('A[0].t0');
      assert.ok(Math.abs(w.run(`at(A[0],${t0 + 500})[0]`)) < .05);                      // half way: the middle
      assert.ok(Math.abs(w.run(`at(A[0],${t0 + L + 500})[0]`)) < .05);                  // and again one round later
      assert.ok(w.run(`at(A[0],${t0 + 990})[0]`) < -.9);
    });
    w.run('A[6].w=1;A[6].path=null'); const was = w.run('[A[6].x,A[6].y]'); w.run('RND=.7'); w.$('go').onclick(); await w.advance(20000, true); w.$('go').onclick(); w.run('RND=.5');
    ok('WANDER: the part drifts while it plays, and stays in the circle', () => { const now = w.run('[A[6].x,A[6].y]'); assert.ok(now[0] !== was[0] || now[1] !== was[1]); assert.ok(Math.hypot(...now) <= 1 + 1e-9); });
    w.$('sv').onclick(); const kept = w.run('JSON.stringify(slim())');
    w.$('ec').onclick(); w.run('A[3].n=99;A[3].on=0'); w.sent.length = 0; w.posts.length = 0;
    w.els.sc.children[0].onclick(); await w.advance(400);
    ok('scene: SAVE TO SCENE, change things, SCENE 1 brings them back (and its room)', () => { assert.strictEqual(w.run('JSON.stringify(slim())'), kept); assert.strictEqual(w.posts.length, 3); });
    w.els.sc.children[2].onclick();
    ok('an empty scene changes nothing', () => { assert.strictEqual(w.run('JSON.stringify(slim())'), kept); assert.ok(/empty/.test(w.$('say').textContent)); });
    ok('localStorage keys: ' + Object.keys(w.store).sort().join(' '), () => {
      assert.ok(Object.keys(w.store).every(k => k.startsWith('jv_')));
      for (const k of ['jv_space', 'jv_scene', 'jv_scene0', 'jv_room']) assert.ok(k in w.store, k);
    });
    ok('no program change, no CC 74 / 102-106 in anything sent', () => assert.ok(!w.sent.some(m => (m[0] & 0xF0) == 0xC0 || ((m[0] & 0xF0) == 0xB0 && [74, 102, 103, 104, 105, 106].includes(m[1])))));
  })();

  // ---- a second load reads what the first one kept; broken storage does not stop the page
  await (async () => {
    const w3 = world('jv.test');
    ok('a fresh page starts with the defaults, all 8 parts on', () => assert.deepStrictEqual(w3.run('A.map(a=>a.on)'), [1, 1, 1, 1, 1, 1, 1, 1]));
    const w4 = world('jv.test', { ...w.store, jv_scene1: '{broken', jv_busy: 'x' });
    ok('reload: the parts come back from jv_space', () => assert.strictEqual(w4.run('JSON.stringify(slim())'), w.store.jv_space));
    ok('a broken busy value falls back to 100%', () => assert.strictEqual(w4.run('busy'), 100));
    w4.els.sc.children[1].onclick();
    ok('broken scene data counts as empty', () => assert.ok(/empty/.test(w4.$('say').textContent)));
  })();

  // ---- opened as a local file: no socket, no fetch, no throw
  await (async () => {
    const f = world('');
    ok('as a file: loads, says so, opens no socket', () => { assert.strictEqual(f.sockets, 0); assert.ok(/file/.test(f.$('say').textContent)); });
    f.$('go').onclick(); f.$('rl').value = '50'; f.$('rl').oninput(); await f.advance(30000, true); f.$('hush').onclick();
    ok('as a file: PLAY, ROOM and ALL QUIET do nothing and do not throw', () => { assert.strictEqual(f.sent.length, 0); assert.strictEqual(f.posts.length, 0); });
  })();

  console.log('\n' + passed + ' checks passed, page is ' + fs.statSync(file).size + ' bytes');
})().catch(e => { console.error('FAILED: ' + (e && e.stack || e)); process.exit(1); });
