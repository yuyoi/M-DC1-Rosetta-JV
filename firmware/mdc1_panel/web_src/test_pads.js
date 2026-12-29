// node test_pads.js : runs page_pads.html's script against a small stand-in for the browser and checks the MIDI bytes it sends.
const fs = require('fs'), src = fs.readFileSync(__dirname + '/page_pads.html', 'utf8'), js = src.slice(src.indexOf('<script>') + 8, src.lastIndexOf('</script>'));
const els = {}, sent = [], txt = []; let n = 0, bad = 0; const ok = (c, t) => { n++; if (!c) { bad++; console.log('FAIL', t) } };
function El(id) { const cl = new Set(); return { id, kids: [], style: {}, attrs: {}, textContent: '', value: '', className: '', classList: { toggle: (c, f) => { f ? cl.add(c) : cl.delete(c) }, has: c => cl.has(c) },
  setAttribute(k, v) { this.attrs[k] = v }, appendChild(k) { this.kids.push(k); return k }, getBoundingClientRect: () => ({ top: 0, height: 100 }), setPointerCapture() {},
  set innerHTML(h) { this.lastChild = El() }, get innerHTML() { return '' } } }
const store = {};
global.document = { getElementById: id => els[id] || (els[id] = El(id)), createElement: () => El(), addEventListener() {}, hidden: false };
global.localStorage = { getItem: k => store[k] || null, setItem: (k, v) => { store[k] = v } }; global.location = { hostname: 'unit' }; global.addEventListener = () => {}; global.setTimeout = () => 0;
global.WebSocket = function () { this.readyState = 1; this.send = d => typeof d == 'string' ? txt.push(d) : sent.push([...d]); global.sock = this };
eval(js); sock.onopen();
const pads = els.pads.kids, padOf = i => pads.find(p => p.attrs['aria-label'] == 'Pad ' + (i + 1)), ev = (y, id) => ({ preventDefault() {}, clientY: y, pointerId: id || 1 }), hex = a => a.map(x => x.toString(16).padStart(2, '0')).join('');
ok(pads.length == 16 && pads[12].attrs['aria-label'] == 'Pad 1' && pads[0].attrs['aria-label'] == 'Pad 13', 'pad 1 is bottom left, pad 13 top left');
padOf(0).onpointerdown(ev(0)); ok(hex(sent[0]) == '92306e', 'pad 1, top of the pad: note 48 on part 3 at the HARD value (110): ' + hex(sent[0]));
padOf(0).onpointerup(ev(0)); ok(hex(sent[1]) == '823000', 'letting go sends its note off');
padOf(15).onpointerdown(ev(100, 2)); ok(sent[2][1] == 63 && sent[2][2] == 33, 'pad 16 = note 63, bottom of the pad = soft (33): ' + sent[2]); padOf(15).onpointercancel(ev(0, 2));
padOf(3).onpointerdown(ev(50, 3)); padOf(4).onpointerdown(ev(50, 4)); ok(sent.length == 6 && sent[4][1] == 51 && sent[5][1] == 52, 'two fingers = two notes');
els.sc.kids.find(b => b.textContent == 'MINOR').onclick(); ok(sent.length == 8 && sent[6][0] == 0x82 && sent[7][0] == 0x82, 'changing the scale lets the held pads go first');
sent.length = 0; padOf(7).onpointerdown(ev(0)); ok(sent[0][1] == 48 + 12, 'MINOR: pad 8 is the octave'); padOf(7).onpointerup(ev(0));
els.pb.kids[1].onclick(); sent.length = 0; padOf(0).onpointerdown(ev(0)); ok(sent[0][0] == 0x91, 'PART 2 -> status 91'); els.pb.kids[4].onclick();
ok(hex(sent[1]) == '813000' && hex(sent[2]) == 'b17b00', 'changing the part: note off and all-notes-off go to the OLD part');
els.hold.onclick(); sent.length = 0; padOf(2).onpointerdown(ev(0)); padOf(2).onpointerup(ev(0)); ok(sent.length == 1, 'HOLD: lifting the finger sends nothing');
padOf(2).onpointerdown(ev(0)); ok(sent.length == 2 && sent[1][0] == 0x84, 'HOLD: the second hit lets it go');
els.touch.onclick(); sent.length = 0; padOf(1).onpointerdown(ev(100)); ok(sent[0][2] == 110, 'TOUCH off: always the HARD value');
els.hush.onclick(); ok(sent.some(m => hex(m) == 'b47b00'), 'ALL QUIET sends all-notes-off on the part');
ok(JSON.parse(store.jv_pads).scale == 'MINOR' && JSON.parse(store.jv_pads).part == 4, 'settings are kept on the phone');
els.hold.onclick(); els.chops.onclick(); sent.length = 0; padOf(0).onpointerdown(ev(0)); padOf(0).onpointerup(ev(0)); padOf(15).onpointerdown(ev(0)); padOf(15).onpointerup(ev(0)); ok(sent[0][0] == 0x92 && sent[0][1] == 36 && sent[2][1] == 51 && els.chops.classList.has('l') && !els.pitch.classList.has('l'), 'CHOPS: part 3, pads 1-16 = keys 36-51: ' + sent.map(hex));
els.pitch.onclick(); sent.length = 0; padOf(8).onpointerdown(ev(0)); padOf(8).onpointerup(ev(0)); ok(sent[0][1] == 60 && els.pitch.classList.has('l') && !els.chops.classList.has('l'), 'PITCH: pad 9 = key 60, the sample at its own pitch');
els.s2.onclick(); ok(!els.pitch.classList.has('l'), 'moving the notes by hand puts both lamps out');
ok(txt[0] == 'grain off', 'opening the page puts the grains in order');
sock.onmessage({ data: 'grain 0 off 2' }); els.g1.onpointerdown(ev(0)); ok(txt.length == 1 && els.g1.disabled, 'no grains: the buttons are off'); sock.onmessage({ data: 'grain 45 off 2' }); ok(!els.g1.disabled, 'grains loaded: the buttons work');
els.g1.onpointerdown(ev(0)); els.g1.onpointerup(ev(0)); ok(txt.slice(1).join() == 'grain stutter 2,grain off', 'STUTTER while held: ' + txt); els.hold.onclick(); txt.length = 0; els.g5.onpointerdown(ev(0)); els.g5.onpointerup(ev(0)); els.g4.onpointerdown(ev(0)); els.g4.onpointerup(ev(0)); els.g4.onpointerdown(ev(0)); ok(txt.join() == 'grain mix,grain back,grain off', 'HOLD: a button stays, another takes over, the same again lets go: ' + txt);
console.log(bad ? bad + ' FAILED' : n + ' checks passed, page is ' + Buffer.byteLength(src) + ' bytes');
