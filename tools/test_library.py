"""The patch library, end to end: real ESP code + our ROM in the emulated M-DC1.  python tools/test_library.py  (two halves side by side)"""
import sys, os, random, tempfile, json, shutil, time, subprocess
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import esp_sim as S, test_panel as T
check = T.check; R = random.Random(5); rom = open(os.path.join(S.ROOT, 'dumps/mdc1_ic10_be.bin'), 'rb').read()
def lims(p, n):
    o = []
    for i in range(n):
        d, a, b = rom[0xC904 + 3 * (p + i):0xC904 + 3 * (p + i) + 3]; o.append(tuple((x + 64) & 127 for x in (d, a, b)) if a & 0x80 else (d, a, b))
    return o
LC, LT = lims(0xEE, 34), lims(0x110, 117)
ck = lambda b: -sum(b) & 127
dt1 = lambda addr, data, model=0x46: bytes([0xF0, 0x41, 0x10, model, 0x12, *addr, *data, ck([*addr, *data]), 0xF7])
def patch(name, tl=116, wild=False):
    c = [R.randint(a, b) for _, a, b in LC]; c[:12] = name.ljust(12).encode()
    t = [[R.randint(a, b) for _, a, b in LT][:tl] for _ in range(4)]
    for x in t: x[0] = R.randint(0, 2); x[6], x[7] = sorted(x[6:8])            # INT / EXP / PCM, as in real JV files; the unit itself makes velocity low <= high
    if wild: t[2][0x4C - 0x0] = 127; t[1][0x22] = 9
    return [c] + t
def syx(p, a0, a1): return b''.join(dt1((a0, a1, 0x20 if i == 0 else 0x27 + i, 0), b) for i, b in enumerate(p))
def bank(ps): return b''.join(syx(p, 1 + i // 64, 0x40 + i % 64) for i, p in enumerate(ps))
def fitted(p):
    o = []
    for i, b in enumerate(p):
        L = LC if i == 0 else LT; b = list(b) + [L[k][0] for k in range(len(b), len(L))]; o.append([x if lo <= x <= hi else d for x, (d, lo, hi) in zip(b, L)])
    return o
def half(which, dll):
    top = tempfile.mkdtemp(); new = lambda n: (os.makedirs(os.path.join(top, n)), os.path.join(top, n))[1]
    rig = T.Rig('build/mdc1_backend_be.bin'); rig.run(14_500_000); D = new('a'); e = S.Esp(dll, rig, D)
    st = lambda: json.loads(e.req('/lib/state')[1]); post = lambda u, **k: e.req(u, 1, **k); up = lambda n, b, **k: e.req('/lib/import', 1, file=(n, b), b=n, **k)
    names = lambda b: json.loads(e.req('/lib/bank', b=b)[1]); lst = lambda: {x['name']: x['n'] for x in json.loads(e.req('/lib/list')[1])}
    def unit(part):                                                           # what the unit itself says it holds
        e.mute = True; out = []
        for i in range(5):
            n = 34 if i == 0 else 117; rig.new(); b = [0, part, 0x20 if i == 0 else 0x27 + i, 0, 0, 0, 0, n]; rig.send(0xF0, 0x41, 0x10, 0x46, 0x11, *b, ck(b), 0xF7); got, m = [], []
            for _ in range(60):
                rig.run(20_000); got += rig.new(); m = [x for x in T.split(got)[0] if x[1] == 0x41 and x[-1] == 0xF7]
                if m: break
            out.append(m[0][9:-2] if m else None)
        e.pos = len(rig.e.sci[0].txlog); e.mute = False; return out
    if which == 'files':
        check('blank disk is set up by itself', st()['disk'])
        ps = [patch('Pat "%d" \\' % i) for i in range(64)]; raw = bank(ps)
        c, o = up('Factory A', raw); j = json.loads(o); check('import: JV-880 bank of 64', c == 200 and j['patches'] == 64 and j['banks'] == ['Factory A'] and not j['damaged'], o)
        check('names come out right', names('Factory A') == [('Pat "%d" \\' % i)[:12] for i in range(64)]); check('export is the same file', e.req('/lib/export', b='Factory A')[1] == raw)
        for tl in (115, 117):
            q = bank([patch('T%d' % i, tl) for i in range(3)]); up('len %d' % tl, q); check('tones of %d bytes: in and out unchanged' % tl, e.req('/lib/export', b='len %d' % tl)[1] == q)
        mid = b'MThd\0\0\0\6\0\0\0\1\0\x60MTrk\0\0\0\0' + b''.join(b'\x00\xF0' + (bytes([0x80 | len(m) - 1 >> 7, len(m) - 1 & 127]) if len(m) > 128 else bytes([len(m) - 1])) + m[1:] for m in [b'\xF0' + x for x in raw.split(b'\xF0')[1:]]) + b'\0\xFF\x2F\0'
        c, o = up('mid', mid); check('import: .mid with SysEx', c == 200 and e.req('/lib/export', b='mid')[1] == raw, o)
        big = b''.join(syx(patch('Big %d' % i), 0, 8) for i in range(200)); c, o = up('Big', big); check('200 patches become two banks', json.loads(o)['banks'] == ['Big', 'Big 2'] and lst()['Big'] == 128 and lst()['Big 2'] == 72, o)
        c, o = up('Big', raw); check('an import never replaces a bank', json.loads(o)['banks'] == ['Big 3'] and lst()['Big'] == 128, o)
        n0 = lst(); hurt = bytearray(raw); hurt[700] ^= 1; c, o = up('hurt', bytes(hurt)); j = json.loads(o); check('one damaged message: that patch skipped, the rest in', j['patches'] == 63 and j['damaged'] == 1 and j['partial'] == 1, o)
        for n, b, w in (('other synth', raw.replace(b'\x41\x10\x46', b'\x41\x10\x6A'), b'another synth'), ('not a patch file', b'hello' * 500, b'No JV patches'), ('empty', b'', b'No JV patches'), ('half a patch', raw[:200], b'pieces')):
            c, o = up(n, b); check('refused: ' + n, c == 400 and w in o, o)
        c, _ = up('cut', big, cut=9000 * 8); check('upload cut off leaves nothing behind', set(lst()) == set(n0) | {'hurt'})
        check('a page without our header can change nothing', e.req('/lib/dropbank', 1, head=False, b='hurt')[0] == 403 and e.req('/lib/import', 1, head=False, file=('x', raw), b='x')[0] == 403 and 'hurt' in lst() and 'x' not in lst())

        # into the unit and back
        other = unit(3); t0 = C0 = S.C.c_uint32.in_dll(e.d, 'h_ms').value; c, o = post('/lib/load', b='Factory A', i=7); ms = S.C.c_uint32.in_dll(e.d, 'h_ms').value - t0; e.run(100)
        check('load: the unit holds the patch, all 502 bytes', c == 200 and unit(0) == fitted(ps[7]), '%s in %d ms' % (o, ms)); check('load: another part is untouched', unit(3) == other)
        post('/lib/part', p=6); post('/lib/load', b='Factory A', i=9); e.run(100); check('load into part 7', unit(6) == fitted(ps[9]) and unit(0) == fitted(ps[7]))
        w = [patch('Wild', wild=True)]; up('wild', bank(w)); post('/lib/load', b='wild', i=0); e.run(100); check('values out of range become defaults, nothing left of the old patch', unit(6) == fitted(w[0]))
        post('/lib/part', p=0); post('/lib/new', b='Mine'); c, o = post('/lib/save', b='Mine', i=-1, name='Hello'); u = unit(0); u[0][:12] = b'Hello       '
        got = e.req('/lib/export', b='Mine')[1]; check('save: what the part plays, under a new name', c == 200 and got == b''.join(dt1((1, 0x40, 0x20 if i == 0 else 0x27 + i, 0), x) for i, x in enumerate(u)), o)
        post('/lib/save', b='Mine', i=-1); check('save without a name keeps its own', names('Mine') == ['Hello', 'Pat "7" \\']); post('/lib/rename', b='Mine', i=1, name='Bye'); post('/lib/part', p=6); post('/lib/save', b='Mine', i=0)
        check('rename and replace', names('Mine') == ['Wild', 'Bye'] and lst()['Mine'] == 2); post('/lib/drop', b='Mine', i=0); check('delete one patch', names('Mine') == ['Bye'] and st()['slot'] == -1)
        c, o = post('/lib/save', b='Big', i=-1); check('a full bank says so', c == 400 and b'full' in o, o); post('/lib/part', p=0)
        c, o = post('/lib/bankname', b='Mine', to='Big'); check('rename onto another bank refused', c == 400 and lst()['Big'] == 128); post('/lib/bankname', b='Mine', to='../Mine/2'); check('odd characters are left out of a bank name', 'Mine2' in lst() and 'Mine' not in lst(), str(sorted(lst())))
        e.mute = True; c, o = post('/lib/save', b='Mine2', i=-1); e.mute = False; check('unplugged unit: save says so, bank unchanged', c == 400 and b'did not answer' in o and lst()['Mine2'] == 1, o); rig.new(); e.pos = len(rig.e.sci[0].txlog)

    else:
        ps = [patch('Pat %d' % i) for i in range(64)]; up('Factory A', bank(ps)); up('Big', bank([patch('Big %d' % i) for i in range(128)])); up('hurt', bank(ps[:3])); up('Mine2', bank([patch('Bye')]))
        # the buttons: ESP and our ROM together
        e.run(4500); pj = json.loads(e.req('/panel')[1]); check('ESP finds our ROM and takes the panel', pj['alive'] and pj['rom'] == 2 and pj['on'], str(pj)[:60])
        a = pj['acts']; [e.req('/panel', k=k, act=a.index(x)) for k, x in ((2, 'library patch +'), (9, 'library patch -'), (10, 'library bank +'))]
        def press(k):
            key = (k >> 3, k & 7); rig.e.keys.add(key); e.run(120); rig.e.keys.discard(key); e.run(700)
        # unit() stands the ESP still for about 6 s, long enough for the takeover to run out as designed: e.run(2500) takes it back
        post('/lib/load', b='Factory A', i=62); e.run(200); d0 = rig.disp(); press(2); s1 = st(); u1 = unit(0); e.run(2500); press(2); s2 = st(); press(9); s3 = st()
        check('real button -> next patch lands in the unit', s1['slot'] == 63 and u1 == fitted(ps[63])); check('goes round at the end, and back', s2['slot'] == 0 and s3['slot'] == 63, str((s2['slot'], s3['slot']))); d1 = rig.disp(); check('the Roland side ignored all of it', d1 == d0, d0.hex(' ') + ' | ' + d1.hex(' '))
        press(10); check('bank button', st()['bank'] == 'hurt' and st()['slot'] == 0, st()['bank'])
        e.run(9000); check('still ours after 9 s (refresh works)', rig.e.ram[T.HOLD] > 0)
        c, o = e.req('/peek', a='F80D', n=2); check('peek through the ESP', o == b'a502', o); a0 = 0x12FFD0; c, o = e.req('/wave', a='%X' % a0, n=20); check('wave ROM blocks through the ESP', o == bytes(T.wave(a0 + i) for i in range(1120)), '%d bytes' % len(o))

        # power cuts and disk trouble
        e.run(6000); e2 = S.Esp(dll, rig, D); e = e2; check('remembers its place after a restart', st()['bank'] == 'hurt' and st()['slot'] == 0)
        p = os.path.join(D, 'lib', 'Mine2.jvb'); good = open(p, 'rb').read(); shutil.copy(p, p[:-3] + 'new'); os.remove(p); open(os.path.join(D, 'lib', 'Big.new'), 'wb').write(b'RJVBxx'); e = S.Esp(dll, rig, D)
        check('power cut between delete and rename: bank is back', open(p, 'rb').read() == good and lst()['Big'] == 128 and not [x for x in os.listdir(D + '/lib') if x.endswith('.new')])
        e.d.h_disk(300); c, o = post('/lib/save', b='Mine2', i=-1); e.d.h_disk(-1); check('disk stops mid-save: old bank still whole', c == 400 and open(p, 'rb').read() == good and names('Mine2') == ['Bye'], o)
        z = bytearray(good); z[16 + 100] ^= 4; open(p, 'wb').write(z); e = S.Esp(dll, rig, D); c, o = post('/lib/load', b='Mine2', i=0); check('a rotten patch is not sent to the unit', c == 400 and names('Mine2') == ['(damaged)'], o)
        open(p, 'wb').write(good[:-7]); c, o = e.req('/lib/bank', b='Mine2'); e = S.Esp(dll, rig, D); c, o = e.req('/lib/bank', b='Mine2'); check('a cut-off bank file is reported', c == 400 and lst()['Mine2'] == -1, o); check('and can be deleted', post('/lib/dropbank', b='Mine2')[0] == 200 and 'Mine2' not in lst())
        e = S.Esp(dll, rig, new('b'), used=1); s = st(); check('a disk with something else on it is NOT wiped by itself', not s['disk'] and s['why'], s['why']); check('format button works, once', post('/lib/format')[0] == 200 and st()['disk'] and post('/lib/format')[0] == 400)
    print('%s: %d passed, %d failed' % (which, T.ok, T.fails)); return T.fails
def main():
    if sys.argv[1:]: return half(*sys.argv[1:3])
    dll = S.build(); jobs = [subprocess.Popen([sys.executable, os.path.abspath(__file__), h, dll], stdout=subprocess.PIPE, text=True) for h in ('files', 'unit')]; bad = 0
    for j in jobs: print(j.communicate()[0]); bad += j.returncode
    return bad
if __name__ == '__main__': sys.exit(1 if main() else 0)
