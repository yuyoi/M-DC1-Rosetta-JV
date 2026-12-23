"""The colour screen and its buttons: real ESP code, our ROM, buttons pressed on the emulated front panel.
  python tools/test_screen.py [picture.png]      runs the two halves side by side; writes every screen they went through into one picture"""
import sys, os, io, json, tempfile, subprocess, shutil
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from PIL import Image, ImageDraw, ImageFont
NEXT, PREV, OK, BACK, PART, PLAY = 3, 11, 0, 8, 5, 1
NAMES = ['Fat Saw', 'Acid Squelch', 'Hoover', 'Rave Stab', 'Juno Pad', 'Glass Bell', 'WWWWWWWWWWWW', 'Bass Reese', 'Sub Sine', 'PWM Strings', 'Detune Lead', 'Organ Stab']
class Unit:
    def __init__(s, T, S, L, dll):
        s.rig = T.Rig('build/mdc1_backend_be.bin'); s.rig.run(14_500_000); s.e = S.Esp(dll, s.rig, tempfile.mkdtemp()); s.shots = []; s.T, s.L = T, L
        s.st = lambda: json.loads(s.e.req('/lib/state')[1]); s.post = lambda u, **k: s.e.req(u, 1, **k)
    def acts(s): p = json.loads(s.e.req('/panel')[1]); return {k['k']: p['acts'][k['act']] for k in p['keys']}
    def snap(s, t=None):
        i = Image.open(io.BytesIO(s.e.req('/screen.bmp')[1])).convert('RGB')
        if t: s.shots.append((t, i))
        return i
    def hold(s, k, ms): key = (k >> 3, k & 7); s.rig.e.keys.add(key); s.e.run(ms); s.rig.e.keys.discard(key); s.e.run(60)
    def tap(s, *ks):
        for k in ks: s.hold(k, 60)
    def ask(s, *a, n=1):
        """what the unit itself holds, asked past the ESP"""
        e, r = s.e, s.rig; e.mute = True; r.new(); b = [*a, 0, 0, 0, n]; r.send(0xF0, 0x41, 0x10, 0x46, 0x11, *b, s.L.ck(b), 0xF7); got, m = [], []
        for _ in range(40):                                                   # only as long as it takes: without the ESP the unit takes its buttons back after 5 s
            r.run(20_000); got += r.new(); m = [x for x in s.T.split(got)[0] if x[1] == 0x41 and x[-1] == 0xF7]
            if m: break
       
        e.pos = len(r.e.sci[0].txlog); e.mute = False; return m[0][9:-2] if m else None
def library(u, check):
    e, tap, snap, st, post, L = u.e, u.tap, u.snap, u.st, u.post, u.L; ps = [L.patch(n) for n in NAMES]; e.run(60); c0 = snap('Start picture').tobytes()
    e.req('/lib/import', 1, file=('JV Dance', L.bank(ps)), b='JV Dance'); e.req('/lib/import', 1, file=('Pads', L.bank(ps[4:7])), b='Pads'); e.run(2300); check('start picture stays until a button is pressed', snap().tobytes() == c0); tap(PLAY); e.run(100); check('  and that press does nothing else', st()['slot'] == -1 and not any(bytes([0x90 | c, 60, 100]) in e.sent for c in range(16)))
    a = snap('First start: it asks for the buttons'); check('asks for the buttons by itself on a new unit', u.acts()[NEXT] == 'nothing')
    tap(NEXT); tap(NEXT); snap('Same button twice'); tap(PREV); b = snap(); check('goes on to the next question', a.tobytes() != b.tobytes()); tap(OK, BACK, PART); snap('Sixth button plays a note'); tap(PLAY)
    m = u.acts(); check('six buttons taught, the rest left alone', [m[k] for k in (NEXT, PREV, OK, BACK, PART, PLAY)] == ['screen: next', 'screen: previous', 'screen: OK', 'screen: back', 'screen: part', 'preview note'] and sum(v != 'nothing' for v in m.values()) == 6, str(m)); e.run(2300); snap('Patch list')
    check('nothing sent to the unit by looking', st()['slot'] == -1)
    tap(NEXT); e.run(700); check('NEXT loads patch 2', st()['slot'] == 1 and st()['bank'] == 'JV Dance'); snap('Next patch')
    head = b'\xF0\x41\x10\x46\x12'; sent = e.sent.count(head); tap(NEXT, NEXT, NEXT); e.run(800); n = e.sent.count(head) - sent; check('three quick presses: one load, the last one', st()['slot'] == 4 and n == 5, '%d messages' % n)
    tap(PREV, PREV, PREV, PREV, PREV); e.run(800); check('goes round', st()['slot'] == 11); u.hold(NEXT, 1050); e.run(800); s = st()['slot']; check('holding it scrolls', 4 <= s <= 9, 'stopped at %d' % (s + 1)); e.run(1500); check('and stops when let go', st()['slot'] == s)
    post('/lib/load', b='JV Dance', i=6); e.run(100); snap('Widest name there is'); p0 = snap().crop((0, 110, 428, 142)).tobytes(); tap(PART); check('messages show', snap('Part button').crop((0, 110, 428, 142)).tobytes() != p0); check('PART button', st()['part'] == 1); e.run(2300)
    tap(OK); snap('Menu'); tap(NEXT, NEXT); snap('Further down'); tap(NEXT, OK); snap('Changing the part'); tap(PREV); check('part set from the menu', st()['part'] == 0); tap(OK)
    n = lambda: json.loads(e.req('/lib/list')[1])[0]['n']; c0 = n(); tap(NEXT); tap(OK); e.run(300); check('save adds what the part plays', n() == c0 + 1 and json.loads(e.req('/lib/bank', b='JV Dance')[1])[-1] == NAMES[6]); snap('Saved'); e.run(2300)
    e.sent.clear(); k = (PLAY >> 3, PLAY & 7); u.rig.e.keys.add(k); e.run(150); ns = lambda v: any(bytes([0x90 | c, 60, v]) in e.sent for c in range(16)); on, off = ns(100), ns(0); u.rig.e.keys.discard(k); e.run(150); check('play button: on while held, off after', on and not off and ns(0))
    tap(BACK, OK, PREV); snap('Address for the phone'); tap(PREV, PREV, OK); g = []
    for t in ('Colours: Ocean', 'Midnight', 'Glacier', 'S2000 purple'): snap(t); g.append(snap().tobytes()); tap(NEXT)
    check('four sets of colours, then the first again', len(set(g)) == 4 and snap().tobytes() == g[0]); tap(OK, BACK, OK, NEXT, NEXT, OK, NEXT); snap('Banks'); tap(OK); e.run(700); check('bank chosen, its first patch loaded', st()['bank'] == 'Pads' and st()['slot'] == 0, str(st()))
    tap(OK); post('/lib/load', b='JV Dance', i=2); e.run(100); tap(BACK); e.run(100); snap('Loaded from the phone'); tap(NEXT); e.run(700); check('follows the phone', st()['slot'] == 3 and st()['bank'] == 'JV Dance')
    y = snap().tobytes(); e.run(500); check('still picture when nothing happens', y == snap().tobytes())
def editing(u, check):
    e, tap, snap, st, post, L = u.e, u.tap, u.snap, u.st, u.post, u.L; ps = [L.patch(n) for n in NAMES[:5]]
    for t, (on, cut) in enumerate(((1, 60), (1, 90), (0, 30), (1, 125))): x = ps[1][1 + t]; x[3], x[0x4A], x[0x4B], x[0x49], x[0x54:0x5C] = on, cut, 70, 1, [10, 127, 40, 80, 60, 50, 45, 0]; x[0x69:0x70] = [4, 127, 30, 90, 50, 70, 60]; x[0x5E], x[0x5F] = 3, 15
    e.req('/lib/import', 1, file=('JV Dance', L.bank(ps)), b='JV Dance'); acts = {NEXT: 14, PREV: 15, OK: 16, BACK: 17, PART: 18, PLAY: 5}
    for k, a in acts.items(): r = e.req('/panel', k=k, act=a)
    e.run(2300); m = u.acts(); assert m[NEXT] == 'screen: next', (r, m)
    post('/lib/load', b='JV Dance', i=1); e.run(100); tone = lambda t, at, n=1: u.ask(0, st()['part'], 0x27 + t, at, n=n); com = lambda at, n=1: u.ask(0, st()['part'], 0x20, at, n=n); four = lambda at: [tone(t, at)[0] for t in (1, 2, 3, 4)]
    tap(OK, OK); e.run(300); snap('Edit sound'); tap(OK); snap('Filter, all tones'); tap(OK); u.tap(NEXT); snap('Turning the cutoff'); check('all tones: the ones that are on move together', four(0x4A) == [61, 91, 30, 126], str(four(0x4A)))
    u.hold(NEXT, 900); e.run(100); v = four(0x4A); check('held: moves on, stops at the end of the range', v[0] > 64 and v[1] - v[0] == 30 and v[2] == 30 and v[3] == 127, str(v)); a = v[0]; u.hold(NEXT, 2300); w = four(0x4A); check('and speeds up', w[0] - a > 30, str(w))
    tap(OK, PART, PART, PART); snap('One tone, switched off'); tap(NEXT, OK, NEXT, OK); check('one tone alone', four(0x4B) == [70, 70, 71, 70], str(four(0x4B)))
    tap(PART, PART); tap(NEXT, OK, NEXT); snap('Filter type'); check('words: every tone the same', [x for i, x in enumerate(four(0x49)) if i != 2] == [2, 2, 2], str(four(0x49))); tap(OK, BACK, NEXT, OK); snap('Filter envelope'); tap(BACK, NEXT, OK); snap('Volume envelope'); tap(OK, NEXT, OK); check('attack', four(0x69)[0] == 5)
    tap(BACK, NEXT, OK, NEXT, NEXT, OK, NEXT); check('pan: both halves of the number', tone(1, 0x5E, 2) == [4, 0] and tone(4, 0x5E, 2) == [4, 0], str(tone(1, 0x5E, 2))); snap('Tone mix'); tap(OK, NEXT, OK, NEXT); w0 = ps[1][1][1] * 16 + ps[1][1][2]; g = tone(1, 1, 2); check('wave number', g[0] * 16 + g[1] == min(255, w0 + 1), '%s from %d' % (g, w0)); tap(OK)
    tap(BACK, NEXT, OK); snap('Pitch envelope'); tap(BACK, NEXT, OK); snap('LFO 1'); tap(BACK, NEXT, NEXT, OK); snap('Whole sound'); tap(OK); u.tap(NEXT); snap('Changing the name'); tap(OK, OK, PREV, BACK); e.run(100); nm = bytes(com(0, 12)).decode(); check('new name is in the unit', nm != 'Acid Squelch'.ljust(12) and nm[1] == 'c' and nm[3:].rstrip() == 'd Squelch', nm)
    tap(BACK, BACK, BACK); snap('Edited, not saved'); s0 = st()['slot']; tap(NEXT); e.run(500); snap('Leaving it asks first'); check('an edited sound is not lost by one press', st()['slot'] == s0); e.run(3200)
    raw0 = e.req('/lib/export', b='JV Dance')[1]; tap(OK, NEXT, NEXT, NEXT, NEXT, NEXT, OK); snap('Save over asks first'); check('save over: nothing yet after one OK', e.req('/lib/export', b='JV Dance')[1] == raw0); tap(BACK); e.run(100); check('BACK calls it off', e.req('/lib/export', b='JV Dance')[1] == raw0); tap(OK, OK); e.run(300)
    nn = json.loads(e.req('/lib/bank', b='JV Dance')[1]); check('save over: this place, no other', nn[1] == nm.strip() and len(nn) == 5 and nn[0] == NAMES[0] and nn[2] == NAMES[2], str(nn))
    e.run(2300); tap(BACK, OK, OK); e.run(200); tap(OK, NEXT, OK); r1 = four(0x4B); tap(NEXT); r2 = four(0x4B); tap(OK, BACK, BACK); tap(NEXT, NEXT, NEXT, NEXT, NEXT, NEXT); snap('Undo'); tap(OK); e.run(400); check('undo brings the saved sound back', r2 != r1 and four(0x4B) == r1, '%s %s %s' % (r1, r2, four(0x4B)))
    tap(BACK, OK, NEXT, OK); e.run(200); f0 = u.ask(0, 0, 0x10, 0x0D, n=10); snap('Effects'); tap(OK, NEXT, OK, NEXT, OK, NEXT, OK); f1 = u.ask(0, 0, 0x10, 0x0D, n=10); check('effects change in the unit', f1[0] == (f0[0] + 1) and f1[1] == f0[1] + 1 and f1[2:] == f0[2:], '%s %s' % (f0, f1)); snap('Reverb level')
    tap(BACK, PREV, OK); e.run(200); tap(OK); post('/lib/load', b='JV Dance', i=0); e.run(500); tap(BACK); snap('Another patch came in while editing'); tap(OK, OK, NEXT, OK); x = ps[0][1][0x4A]; y = four(0x4A)[0]; check('the editor follows a patch from the phone', y == (min(127, x + 1) if ps[0][1][3] else x), '%d %d' % (x, y))
    u.rig.e.inject_midi = lambda *_: None; tap(OK, BACK, BACK); e.run(9000); g = snap('Unit gone').crop((300, 0, 428, 24)); check('says when the unit is gone', any(r > 200 and b < 160 for _, (r, _, b) in g.getcolors(9999)))
def start(u, check):                                               # nothing saved yet: picture, a button, the empty list, picture again
    e, tap, snap = u.e, u.tap, u.snap; a = snap().tobytes()
    for k, x in {NEXT: 14, PREV: 15, OK: 16, BACK: 17}.items(): e.req('/panel', k=k, act=x)
    e.run(2300); check('start picture stays', snap().tobytes() == a); tap(NEXT); e.run(100); b = snap('Empty library').tobytes(); check('a button leads to the list', b != a); e.run(19000); check('the list stays 20 s', snap().tobytes() == b); e.run(1500); check('then the start picture again', snap().tobytes() == a)
HALVES = ('library', 'editing', 'start')
def main(half=None, out=None):
    here = os.path.abspath(__file__)
    if half not in HALVES:
        import test_panel as T, esp_sim as S
        out, dll, tmp = half, S.build(), tempfile.mkdtemp(); jobs = [subprocess.Popen([sys.executable, here, h, os.path.join(tmp, h), dll], stdout=subprocess.PIPE, text=True) for h in HALVES]; bad = 0; shots = []
        for h, j in zip(HALVES, jobs):
            print(j.communicate()[0]); bad += j.returncode; d = os.path.join(tmp, h)
            if os.path.exists(d): shots += [(t, Image.open(os.path.join(d, '%02d.png' % i))) for i, t in enumerate(json.load(open(os.path.join(d, 'names.json'))))]
        if out:
            W = 4; im = Image.new('RGB', (W * 448 + 20, -(-len(shots) // W) * 190 + 20), (245, 245, 242)); d = ImageDraw.Draw(im); f = ImageFont.truetype('C:/Windows/Fonts/bahnschrift.ttf', 21)
            for i, (t, p) in enumerate(shots): x, y = 20 + i % W * 448, 14 + i // W * 190; d.text((x, y), t, font=f, fill=(30, 30, 34)); im.paste(p, (x, y + 28))
            im.save(out)
        shutil.rmtree(tmp, ignore_errors=True); return bad
    import esp_sim as S, test_panel as T, test_library as L
    u = Unit(T, S, L, sys.argv[3])
    try: globals()[half](u, T.check)
    finally:
        os.makedirs(out); json.dump([t for t, _ in u.shots], open(os.path.join(out, 'names.json'), 'w')); [p.save(os.path.join(out, '%02d.png' % i)) for i, (_, p) in enumerate(u.shots)]
    print('%s: %d passed, %d failed' % (half, T.ok, T.fails)); return T.fails
if __name__ == '__main__': sys.exit(1 if main(*sys.argv[1:3]) else 0)
