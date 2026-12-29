// Checks page_tb.html with node alone:   node test_tb.js [page]
// No browser: a small pretend page (elements, canvas, sound, memory) and a pretend panel behind the socket. So it checks what the
// page DOES (the riff, the socket text, the MIDI bytes, what is kept), not how it LOOKS: nothing here measures the layout.
const fs = require('fs'), vm = require('vm'), path = require('path');
const file = process.argv[2] || path.join(__dirname, 'page_tb.html'), html = fs.readFileSync(file, 'utf8');
const R = [], ok = (n, c, x) => R.push((c ? 'ok   ' : 'FAIL ') + n + (x === undefined || x === '' ? '' : '  [' + x + ']'));

// ---- the file itself
const css = html.slice(html.indexOf('<style>') + 7, html.indexOf('</style>')), scripts = [...html.matchAll(/<script\b([^>]*)>([\s\S]*?)<\/script>/g)];
const js = scripts.length ? scripts[scripts.length - 1][2] : '', body = html.slice(html.indexOf('<body>') + 6, html.lastIndexOf('<script'));
ok('under 60 KB', fs.statSync(file).size < 60000, fs.statSync(file).size + ' bytes');
ok('one script, in the page', scripts.length == 1 && !/\bsrc\s*=/.test(scripts[0][1]));
let parses = true; try { new vm.Script(js) } catch (e) { parses = e.message } ok('the script parses', parses === true, parses === true ? '' : parses);
ok('title and panel colour', html.includes('<title>Rosetta JV bass line</title>') && /<meta name=theme-color content="#1b1d21">/.test(html));
ok('the name on the strip', /<b>ROSETTA JV<\/b><i>BASS LINE<\/i>/.test(html));
ok('a back link to /', /<a id=back href="\/"/.test(html));
const out = html.match(/https?:|\/\/[a-z0-9.-]+\.[a-z]{2,}|@import|<link|<img|<iframe|\bsrc\s*=|url\(/gi) || [];
ok('nothing is loaded from anywhere', !out.length, out.join(' '));
const akai = html.match(/S2000|akai|sysex|\/sx|\/fx|\/lite|rs\.js|RS SAW|RS SQUARE|theme |0xF0|0xC0|fetch\(|XMLHttpRequest/gi) || [];
ok('nothing of the Akai is left (SysEx, /sx, /fx, /lite, RS programs, program change, theme)', !akai.length, akai.join(' '));
const sizes = [...css.matchAll(/font(?:-size)?:[^;}]*?(\d+(?:\.\d+)?)px/g)].map(m => +m[1]);
ok('no print under 9 px', sizes.length > 5 && Math.min(...sizes) >= 9, 'smallest ' + Math.min(...sizes));
ok('charcoal panel, the blue of the unit', /--pan:#1b1d21/.test(css) && /--blue:#2A8CFF/.test(css));
const ls = [...js.matchAll(/localStorage(.{0,9})/g)].map(m => m[1]);
ok('memory only through jv_ keys', ls.length == 2 && ls.every(x => x == "['jv_'+k]"), ls.join(' | '));
ok('the socket: port 81, arraybuffer', js.includes("new WebSocket('ws://'+location.hostname+':81/')") && js.includes("ws.binaryType='arraybuffer'"));

// ---- a pretend page
const VOID = new Set(['br', 'meta', 'input', 'img', 'hr']);
class E {
  constructor(tag) { this.tagName = tag.toUpperCase(); this.nodes = []; this.parentNode = null; this.attrs = {}; this.style = {}; this.text = ''; this.L = {}; this.clientWidth = 0; this.clientHeight = 0; const me = this;
    this.classList = { toggle(c, v) { const s = new Set(me.cls()), on = v === undefined ? !s.has(c) : !!v; on ? s.add(c) : s.delete(c); me.attrs.class = [...s].join(' '); return on }, add(c) { this.toggle(c, true) }, remove(c) { this.toggle(c, false) }, contains(c) { return me.cls().includes(c) } } }
  cls() { return (this.attrs.class || '').split(/\s+/).filter(Boolean) }
  get className() { return this.attrs.class || '' } set className(v) { this.attrs.class = v }
  get id() { return this.attrs.id || '' } set id(v) { this.attrs.id = v }
  get hidden() { return 'hidden' in this.attrs } set hidden(v) { if (v) this.attrs.hidden = ''; else delete this.attrs.hidden }
  get disabled() { return 'disabled' in this.attrs } set disabled(v) { if (v) this.attrs.disabled = ''; else delete this.attrs.disabled }
  get children() { return this.nodes.filter(n => n.tagName != '#TEXT') } get firstChild() { return this.nodes[0] || null }
  setAttribute(k, v) { this.attrs[k] = String(v) } getAttribute(k) { return k in this.attrs ? this.attrs[k] : null }
  append(...xs) { for (let x of xs) { if (typeof x == 'string') { const t = new E('#text'); t.text = x; x = t } if (x.parentNode) x.parentNode.nodes.splice(x.parentNode.nodes.indexOf(x), 1); x.parentNode = this; this.nodes.push(x) } }
  appendChild(x) { this.append(x); return x }
  get textContent() { return this.tagName == '#TEXT' ? this.text : this.nodes.map(n => n.textContent).join('') }
  set textContent(v) { if (this.tagName == '#TEXT') { this.text = String(v); return } this.nodes = []; if (String(v) !== '') this.append(String(v)) }
  set innerHTML(h) { this.nodes = []; parse(h, this) }
  querySelectorAll(sel) { const got = [];
    for (const one of sel.split(',')) { const parts = one.trim().split(/\s+/).map(comp), last = parts[parts.length - 1];
      const walk = e => { for (const ch of e.children) { if (is(ch, last)) { let i = parts.length - 2, p = ch.parentNode; while (i >= 0 && p) { if (is(p, parts[i])) i--; p = p.parentNode } if (i < 0 && !got.includes(ch)) got.push(ch) } walk(ch) } }; walk(this) }
    return got }
  querySelector(sel) { return this.querySelectorAll(sel)[0] || null }
  addEventListener(t, f) { (this.L[t] = this.L[t] || []).push(f) }
  click() { if (!this.disabled && this.onclick) this.onclick({ target: this, preventDefault() {} }) }
  setPointerCapture() {}
  getContext() { return this.g = this.g || { used: new Set(), fillStyle: '', globalAlpha: 1, fillRect() { this.used.add(String(this.fillStyle)) } } }
}
const comp = s => { const m = s.match(/^([a-zA-Z0-9]*)((?:[#.][\w-]+)*)$/); if (!m) throw Error('selector ' + s); return { tag: m[1].toUpperCase(), ids: [...m[2].matchAll(/#([\w-]+)/g)].map(x => x[1]), cls: [...m[2].matchAll(/\.([\w-]+)/g)].map(x => x[1]) } };
const is = (e, c) => (!c.tag || e.tagName == c.tag) && c.ids.every(i => e.id == i) && c.cls.every(k => e.cls().includes(k));
function parse(h, root) { const re = /<\/([a-zA-Z0-9]+)\s*>|<([a-zA-Z0-9]+)((?:\s+[^\s=>\/]+(?:=(?:"[^"]*"|'[^']*'|[^\s>]+))?)*)\s*(\/?)>|([^<]+)/g; let cur = root, m;
  while (m = re.exec(h)) {
    if (m[1]) { let p = cur; while (p !== root && p.tagName != m[1].toUpperCase()) p = p.parentNode; if (p !== root) cur = p.parentNode }
    else if (m[2]) { const e = new E(m[2]); for (const a of m[3].matchAll(/([^\s=]+)(?:=(?:"([^"]*)"|'([^']*)'|([^\s>]+)))?/g)) e.attrs[a[1]] = a[2] ?? a[3] ?? a[4] ?? ''; cur.append(e); if (!m[4] && !VOID.has(m[2].toLowerCase())) cur = e }
    else if (m[5].trim()) cur.append(m[5].replace(/&minus;/g, '\u2212')) } }

// one visit: a window of w x h, the page as http or as a file. Gives back the place the page's script ran in.
function visit(w, h, protocol) {
  const doc = new E('#document'), bodyEl = new E('body'), head = new E('head'); doc.append(head, bodyEl); parse(body, bodyEl);
  const byId = (e, id) => { for (const c of e.children) { if (c.id == id) return c; const d = byId(c, id); if (d) return d } return null };
  const t0 = performance.now(), LOG = [], SOCKETS = [], AUDIO = [], win = {};
  const par = rec => ({ value: 0, setTargetAtTime(v, t) { if (rec) AUDIO.push([v, t]) }, setValueAtTime() {}, cancelScheduledValues() {} }), node = () => ({ frequency: par(), detune: par(), Q: par(), gain: par(1), connect() {}, start() {} });   // AUDIO = what the gains are told
  Object.assign(win, { innerWidth: w, innerHeight: h, console, performance, setTimeout, clearTimeout, setInterval, clearInterval, LOG, SOCKETS, AUDIO, FETCHED: [], RAF: null, E,
    location: { protocol, hostname: 'jv.test', search: '' }, localStorage: {},
    document: { head, body: bodyEl, hidden: false, L: {}, getElementById: id => byId(doc, id), querySelector: s => doc.querySelector(s), querySelectorAll: s => doc.querySelectorAll(s),
      createElement: t => { const e = new E(t); if (t == 'canvas') { e.clientWidth = 0; e.clientHeight = 0 } return e }, addEventListener(t, f) { (this.L[t] = this.L[t] || []).push(f) } },
    WINL: {}, addEventListener(t, f) { (win.WINL[t] = win.WINL[t] || []).push(f) }, requestAnimationFrame: f => { win.RAF = f },
    fetch: async u => { win.FETCHED.push(u); return { ok: false, text: async () => '' } },
    WebSocket: class { constructor(url) { this.url = url; this.readyState = 1; SOCKETS.push(this); win.WS = this; setTimeout(() => this.onopen && this.onopen(), 20) } send(b) { LOG.push(typeof b == 'string' ? b : [...b]) } },
    AudioContext: class { get currentTime() { return (performance.now() - t0) / 1000 } async resume() {} get destination() { return {} } createOscillator() { return node() } createBiquadFilter() { return node() } createGain() { return node() } createWaveShaper() { return node() } } });
  win.window = win;
  // the two LCDs have a size as soon as they are asked for: the little one 104 x 72, the long one 600 x 80
  const ctx = vm.createContext(win), sized = { scope: [104, 72], lcd: [600, 80] }, get = win.document.getElementById;
  win.document.getElementById = id => { const e = get(id); if (e && sized[id] && !e.clientWidth) [e.clientWidth, e.clientHeight] = sized[id]; return e };
  vm.runInContext(js, ctx, { filename: 'page_tb.html' }); return ctx;
}

// ---- runs inside the page, like the 303 page's own test: clicks, drags, plays, and checks what comes out
async function inPage(ok) {
  const zz = ms => new Promise(r => setTimeout(r, ms)); let T = 5000;
  const P = (x, y) => ({ preventDefault() {}, stopPropagation() {}, pointerId: 1, clientX: x, clientY: y, timeStamp: T += 400 });
  const drag = (e, up) => { const q = rot ? [100 + up, 200] : [100, 200 - up]; e.onpointerdown(P(100, 200)); e.onpointermove(P(...q)); e.onpointerup(P(...q)) };
  const said = () => LOG.filter(m => typeof m == 'string'), bin = () => LOG.filter(m => typeof m != 'string'), raw = () => bin().map(m => (m[0] >> 4).toString(16) + ' ' + m[1] + ' ' + m[2]);
  const never65 = [], watch = () => never65.push(...bin().filter(m => (m[0] & 0xF0) == 0xB0 && m[1] == 65));   // CC 65 while the panel keeps time: every such stretch ends with watch()
  delete localStorage.jv_tb; S = load(); steps();
  ok('16 lamps, 16 note lanes, 3 rows of 16 keys, 16 pattern keys', document.querySelectorAll('#lamps .led').length == 16 && document.querySelectorAll('.lane').length == 16 && document.querySelectorAll('.r .key').length == 48 && $('pats').children.length == 16);
  ok('8 knobs + 2 in the drawer', document.querySelectorAll('.k').length == 10, [...document.querySelectorAll('.k')].map(k => k.getAttribute('aria-label')).join());
  ok('the LCDs are blue on dark', $('lcd').getContext().used.has('#07101d') && $('lcd').getContext().used.has(hue(0)) && hue(0) == 'rgb(42,140,255)', hue(0));
  drag(cell[0].lane, 36); ok('drag up 36 px = 4 notes', pat().n[0].p == 4, pat().n[0].p); drag(cell[0].lane, -400); ok('stops at low C', pat().n[0].p == 0); drag(cell[4].lane, 27); ok('drag wakes a rest', pat().n[4].on && pat().n[4].p == 3);
  const taps = [0, 0, 0].map(() => { drag(cell[0].lane, 0); return pat().n[0].on }); ok('tap = tie, rest, note', taps + '' == '2,0,1', taps);
  cell[1].o.click(); const o1 = pat().n[1].o; cell[1].o.click(); const o2 = pat().n[1].o; cell[1].o.click(); ok('octave goes up, down, normal', [o1, o2, pat().n[1].o] + '' == '1,-1,0');
  cell[1].a.click(); cell[1].s.click(); ok('accent and slide, their lamps are on', pat().n[1].a && pat().n[1].s && cell[1].a.querySelector('.led.on') && cell[1].s.querySelector('.led.on'));
  const k = document.querySelectorAll('.k')[1], c0 = S.k.cut; drag(k, 40); ok('knob turns up', S.k.cut > c0 + .2, c0 + ' > ' + S.k.cut.toFixed(2));
  const was = JSON.stringify(pat()); $('clr').click(); ok('CLEAR', pat().n.every(s => !s.on)); $('clr').click(); ok('UNDO', JSON.stringify(pat()) == was); $('new').click(); ok('NEW RIFF', JSON.stringify(pat()) != was); $('new').click(); ok('UNDO', JSON.stringify(pat()) == was && $('new').textContent.trim() == 'NEW RIFF');
  for (let i = 0; i < 20; i++)$('less').click(); ok('never under 1 step', pat().len == 1 && $('len').textContent == '1'); for (let i = 0; i < 20; i++)$('more').click(); ok('never over 16', pat().len == 16);
  // the channel: the M-DC1's 8 parts
  ok('channel 1 to begin with', S.ch == 0 && $('chn').textContent == '1' && riff().split(' ')[2] == '0'); for (let i = 0; i < 20; i++)$('chu').click(); ok('never over channel 8', S.ch == 7 && $('chn').textContent == '8' && riff().split(' ')[2] == '7');
  $('wave').click(); ok('WAVE to square', S.w == 1 && $('wave').getAttribute('aria-checked') == 'true');
  await zz(400); ok('it is kept on the phone: the riff, the knobs, the channel, the wave', load().p[0].n[1].a == 1 && load().k.cut == S.k.cut && load().ch == 7 && load().w == 1); ok('only under jv_ names', Object.keys(localStorage) + '' == 'jv_tb', Object.keys(localStorage));
  for (let i = 0; i < 20; i++)$('chd').click(); ok('never under channel 1', S.ch == 0 && $('chn').textContent == '1'); $('wave').click();
  localStorage.jv_tb = '{"k":{"cut":9},"ch":12,"p":[1]}'; ok('damaged memory = fresh start', load().k.cut == .38 && load().p.length == 16 && load().ch == 0); localStorage.jv_tb = 'junk'; ok('junk memory too', load().p.length == 16);
  { S = fresh(); steps(); const b = $('pats').children; b[15].click(); drag(cell[2].lane, 0); ok('pattern 16 can be picked and written', S.pat == 15 && S.p[15].n[2].on == 1 && b[15].querySelector('.led.on')); S = fresh(); steps() }
  // the panel
  await zz(100); ok('one socket, to port 81 of this host', SOCKETS.length == 1 && WS.url == 'ws://jv.test:81/' && WS.binaryType == 'arraybuffer', WS.url); ok('the page says it is a 303 page', LOG[0] === '303' && LOG.length == 1, LOG.join());
  ok('the panel answers, so JV OUT can be picked', up == 1 && !$('out').disabled); S = fresh(); LOG.length = 0; $('out').click(); ok('JV OUT, its lamp is on, and the JV is told the wave (CC 70 = 0, saw)', S.out == 1 && $('out').querySelector('.led.on') && raw() + '' == 'b 70 0', raw());
  // JV OUT: the panel keeps time. The page sends the knobs, the riff, PLAY
  LOG.length = 0; S = fresh(); S.out = 1; S.k.bpm = 1; S.p[0] = read('0 5s 5s 7 - - - - - - - - - - - -'); steps(); await start(); await start(); await zz(60);
  const seq = LOG.map(m => typeof m == 'string' ? m : 'cc' + m[1]).join(); ok('the 6 knobs first, then the riff, then PLAY (once)', seq == 'cc74,cc71,cc12,cc75,cc70,cc5,bass 1900 0 16 36,84,0 41,84,1 41,84,1 43,84,0 r r r r r r r r r r r r,bplay', seq);
  ok('cutoff 74, resonance 71, env mod 12, decay 75, wave 70 (saw), slide 5 (CLASSIC)', raw() + '' == 'b 74 48,b 71 89,b 12 70,b 75 51,b 70 0,b 5 79', raw());
  LOG.length = 0; S.k.cut = 1; await zz(120); ok('a turned knob goes out once', raw() + '' == 'b 74 127', raw());
  LOG.length = 0; S.p[0].n[4] = read('5').n[0]; save(); await zz(40); ok('a change while it plays: the new riff goes over at once', said() + '' == 'bass 1900 0 16 36,84,0 41,84,1 41,84,1 43,84,0 41,84,0 r r r r r r r r r r r', said()); save(); await zz(40); ok('... and only once', said().length == 1);
  LOG.length = 0; $('wave').click(); await zz(80); ok('WAVE while it plays: CC 70 = 127 (square), once', raw() + '' == 'b 70 127' && !said().length, raw()); LOG.length = 0; $('wave').click(); await zz(80); ok('and back: CC 70 = 0 (saw)', raw() + '' == 'b 70 0', raw());
  LOG.length = 0; $('chu').click(); await zz(80); const on2 = bin().every(m => (m[0] & 15) == 1), ccs2 = bin().map(m => m[1]).sort((a, b) => a - b) + '';
  ok('channel 2 while it plays: the riff says so, the 6 knobs go out again on channel 2', said().length == 1 && said()[0].startsWith('bass 1900 1 16 ') && on2 && ccs2 == '5,12,70,71,74,75', said()[0].slice(0, 16) + ' | ' + raw()); $('chd').click(); await zz(60);
  WS.onmessage({ data: 'bstep 3' }); ok('the lights follow the panel', document.querySelectorAll('#lamps .led')[3].classList.contains('on')); WS.onmessage({ data: 'bstep 20' }); ok('... round the loop', document.querySelectorAll('#lamps .led')[4].classList.contains('on'));
  WS.onmessage({ data: 'theme 4' }); WS.onmessage({ data: '{"d":"i","h":"f0417f"}' }); WS.onmessage({ data: new ArrayBuffer(3) }); ok('other things on the socket are left alone', !!timer);
  watch(); LOG.length = 0; stop(); await zz(30); ok('STOP: the panel stops, nothing else is sent', said() + '' == 'bstop' && !bin().length, said() + ' | ' + raw()); ok('the lights go out', !document.querySelector('#lamps .led.on'));
  // what the page works out for the panel: ties, slides, accent, TUNE, the length
  S = fresh(); S.out = 1; S.k.bpm = 1; S.p[0] = read('0 ~ ~ - 5 ~s 7 - - - - - - - - -'); ok('ties: held into a tie, a tie that slides on', riff() == 'bass 1900 0 16 36,84,1 t1 t0 r 41,84,1 t1 43,84,0 r r r r r r r r r', riff());
  S = fresh(); ok('accent = 112 with its knob at 60, the rest 84; octaves', / 36,112,/.test(riff()) && /,84,/.test(riff()) && / 48,84,1 /.test(riff()), riff());
  S = fresh(); S.k.tune = 1; S.p[0] = read('0 ~'); S.p[0].len = 2; ok('TUNE moves the notes, a 2-step riff ties round its loop', riff().endsWith(' 2 48,84,1 t0'), riff());
  S = fresh(); S.k.bpm = 0; const lo = riff().split(' ')[1]; S.k.bpm = 1; ok('tempo 60 to 190, as BPM x 10', lo == '600' && riff().split(' ')[1] == '1900', lo + ' ' + riff().split(' ')[1]); S = fresh(); steps();
  const shape = /^bass \d+ [0-7] ([1-9]|1[0-6])( (r|t[01]|\d+,\d+,[01](,\d+)?))+$/; ok('every first pattern is a line the panel can read', S.p.every((_, i) => { S.pat = i; return shape.test(riff()) && riff().split(' ').length == 4 + pat().len })); S.pat = 0;
  LOG.length = 0; WS.onmessage({ data: 'brun 1' }); ok('the panel already plays (another visit): the page shows it', !!timer && S.out == 1 && $('play').getAttribute('aria-pressed') == 'true'); await zz(60); watch(); WS.onmessage({ data: 'brun 0' }); ok('... and when it stops', !timer && $('play').getAttribute('aria-pressed') == 'false'); S = fresh(); outs(); steps();
  // WAVE with the clock at rest
  S.out = 1; S.w = 0; outs(); LOG.length = 0; $('wave').click(); await zz(40); ok('WAVE at rest, JV OUT on: CC 70 = 127 at once', LOG.length == 1 && raw() + '' == 'b 70 127', raw()); S.out = 0; LOG.length = 0; $('wave').click(); await zz(40); ok('JV OUT off: WAVE sends nothing', !LOG.length); S = fresh(); outs(); steps();
  // DEVILFISH: the drawer, its 2 knobs, a decay per note in the riff, CC 75 no longer from the knob, SLIDE as CC 5; CLASSIC puts it back
  { lampDF(); $('df').click(); ok('DEVILFISH opens its drawer over the knobs', !$('k3').hidden && $('top').classList.contains('dfo') && $('df').getAttribute('aria-expanded') == 'true');
    const note = /^\d+,\d+,[01]$/; ok('closed is still CLASSIC: no decay per note', !S.df && riff().split(' ').filter(x => x.includes(',')).every(x => note.test(x)));
    const kk = $('k3').querySelectorAll('.k'); ok('2 knobs: ACC DECAY and SLIDE', kk.length == 2 && [...kk].map(k => k.querySelector('span').textContent) + '' == 'ACC DECAY,SLIDE'); drag(kk[0], 60); ok('turning one switches DEVILFISH on', S.df == 1 && !!$('df').querySelector('.led.on') && $('dfon').getAttribute('aria-pressed') == 'true');
    const st = riff().split(' ').slice(4), a0 = Math.round(S.k.adc * 127), d0 = Math.round(S.k.dec * 127); ok('the riff: accents carry ACC DECAY, the others DECAY', st[0].endsWith(',' + a0) && st[3].endsWith(',' + d0) && a0 != d0 && st.filter(x => x.includes(',')).every(x => /^\d+,\d+,[01],\d+$/.test(x)), st.slice(0, 4).join(' ') + ' / ' + a0 + ' ' + d0);
    S.out = 1; outs(); S.k.sld = 1; LOG.length = 0; await start(); await zz(60); const ccs = bin().map(m => m[1]) + ''; ok('playing: no CC 75 from the DECAY knob (the notes carry it), SLIDE = CC 5 = 127', ccs == '74,71,12,70,5' && raw().includes('b 5 127'), raw());
    LOG.length = 0; S.k.sld = 0; await zz(80); ok('SLIDE turned down: CC 5 = 0, once', raw() + '' == 'b 5 0', raw());
    ok('phone: accent decay and glide follow the knobs', Math.abs(decOf(1) - (.05 + S.k.adc * .55)) < 1e-9 && glide() < .01); S.k.sld = 1; ok('... slow slide', glide() > .05);
    LOG.length = 0; $('dfoff').click(); await zz(80); const cl = raw().slice().sort() + ''; ok('CLASSIC: off, CC 75 from the DECAY knob again, CC 5 back to 79, the riff without decays', !S.df && cl == 'b 5 79,b 75 51' && said().length == 1 && said()[0].split(' ').filter(x => x.includes(',')).every(x => note.test(x)) && !!$('dfoff').querySelector('.led.on'), raw() + ' | ' + said());
    ok('and the phone sound is the 303 again', decOf(1) == .07 && glide() == .022);
    watch(); stop(); $('dfx').click(); ok('CLOSE: the knobs are back', $('k3').hidden && !$('top').classList.contains('dfo')); LOG.length = 0; $('out').click(); await zz(40); ok('JV OUT off after the panel played: nothing is sent', S.out == 0 && !LOG.length, LOG.join(' ')); S = fresh(); outs(); steps(); lampDF() }
  ok('while the panel keeps time: not one CC 65 from the page', !never65.length, never65.join(' '));
  // on the phone: is there sound, does it stop, does the JV hear nothing
  S.out = 0; outs(); LOG.length = 0; AUDIO.length = 0; start(); let lit = 0; for (let i = 0; i < 30; i++) { await zz(30); RAF && RAF(); lit += !!document.querySelector('#lamps .led.on') } ok('the phone plays (notes are set going on its own sound)', !!timer && AUDIO.some(a => a[0] > .4), AUDIO.length); ok('a light is on while it plays', lit > 0, lit); ok('and the JV hears nothing', !LOG.length, LOG.join(' '));
  stop(); await zz(60); ok('STOP on the phone: nothing to the panel', !LOG.length && !timer);
  // the phone's own clock with JV OUT on (the page never gets there by itself): notes and CC 65 as the 303 page sent them
  { S = fresh(); S.out = 1; S.ch = 2; S.p[0] = read('0 5s 7 - - - - - - - - - - - - -'); S.p[0].len = 4; S.k.bpm = 1; steps(); up = 0; LOG.length = 0; await start(); await zz(420); const m = bin().filter(x => x[1] != 74 && x[1] != 71 && x[1] != 12 && x[1] != 75 && x[1] != 70 && x[1] != 5 || (x[0] & 0xF0) != 0xB0).slice(0, 7).map(x => x.map(v => v.toString(16)).join(' ')) + '';
    ok('the fallback clock: CC 65 0 + note, note off, CC 65 0 + note, CC 65 127 + the slide note + old note off (channel 3)', m == 'b2 41 0,92 24 54,82 24 0,b2 41 0,92 29 54,b2 41 7f,92 2b 54', m);
    stop(); LOG.length = 0; $('out').click(); await zz(20); up = 1; S = fresh(); outs(); steps() }
  ok('no program change, no SysEx, no fetch, ever', !FETCHED.length);
}

(async () => {
  let bad = 0;
  for (const [w, h] of [[844, 390], [667, 320], [390, 760], [1280, 640]]) {
    const n0 = R.length; let ctx;
    try { ctx = visit(w, h, 'http:'); const wantCls = (h > w ? 'rot' : '') + (Math.max(w, h) < 800 ? ' sm' : '') + (Math.max(w, h) < 1000 ? ' nb' : '');
      ok('the page starts', true); ok('turned / small as the window asks', vm.runInContext("$('rig').className", ctx) == wantCls, vm.runInContext("$('rig').className", ctx));
      ctx.OK = ok; await vm.runInContext('(' + inPage.toString() + ')(OK)', ctx); vm.runInContext('if(timer)stop()', ctx) }
    catch (e) { ok('no error', false, e.stack) }
    const mine = R.slice(n0), f = mine.filter(x => !x.startsWith('ok')); bad += f.length;
    console.log(`== ${w} x ${h}: ${mine.length - f.length} ok, ${f.length} failed`); console.log((w == 844 ? mine : f).join('\n'))
  }
  // opened as a file: no socket at all, no back link, and it still plays on the phone
  { const n0 = R.length; try { const c = visit(844, 390, 'file:'); await new Promise(r => setTimeout(r, 60));
      ok('as a file: no socket, no back link, JV OUT cannot be picked', !c.SOCKETS.length && vm.runInContext("$('back').hidden&&$('out').disabled", c));
      vm.runInContext("$('out').click();$('wave').click();$('chu').click();start()", c); await new Promise(r => setTimeout(r, 300));
      ok('as a file: it plays on the phone, channel and wave still work', vm.runInContext("!!timer&&S.out==0&&S.ch==1&&S.w==1&&AUDIO.some(a=>a[0]>.4)", c) && !c.LOG.length); vm.runInContext('stop()', c) }
    catch (e) { ok('as a file: no error', false, e.stack) }
    const mine = R.slice(n0), f = mine.filter(x => !x.startsWith('ok')); bad += f.length; console.log(`== as a file: ${mine.length - f.length} ok, ${f.length} failed`); console.log(mine.join('\n')) }
  const head = R.slice(0, R.findIndex(x => x.includes('the page starts'))), hf = head.filter(x => !x.startsWith('ok')); bad += hf.length;
  console.log(`== the file: ${head.length - hf.length} ok, ${hf.length} failed`); console.log(head.join('\n'));
  console.log(bad ? `\n${bad} FAILED` : '\nall ok'); process.exit(bad ? 1 : 0)
})();
