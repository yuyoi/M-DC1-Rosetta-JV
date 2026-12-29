"""Half one of the one-byte wave ROM: ESP code, our code in the M-DC1's RAM and the PC tool, in the emulator.
  python tools/test_slot.py [folder with reads.exe]     with the folder: the chip writes since power-on go through the chip model, which counts the reads per wave ROM bank"""
import sys, os, tempfile, shutil, subprocess, io, contextlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, esp_sim as S, test_panel as T, ram_player as R, ram_stand, listen_slot as LS, h8emu
C = S.C; ok = fails = 0
def check(n, g, info=''):
    global ok, fails; ok += bool(g); fails += not g; print('%s  %s %s' % ('pass' if g else 'FAIL', n, info), flush=True)
def lows(period, spots, width, us):
    t = []
    for f in range(int(us * 1000 / period) + 1):
        for s in spots: t += [int(f * period + s), int(f * period + s + width)]
    return [x for x in t if x < us * 1000]
def main(folder=None):
    ev = []; base, rd = h8emu.H8.wr8, h8emu.H8.sound_r
    def wr(s, a, v):
        if a >> 16 == 0xA0: ev.append((s.cycles, a & 0x3F, v & 0xFF, s.cp == 0x88))
        return base(s, a, v)
    def sr(s, o):
        if o == 0: ev.append((s.cycles, -1, 0, s.cp == 0x88))
        return rd(s, o)
    h8emu.H8.wr8, h8emu.H8.sound_r = wr, sr
    dll = S.build(); d = tempfile.mkdtemp(); r = T.Rig('build/mdc1_backend_be.bin'); r.run(14_500_000); e = S.Esp(dll, r, d); e.run(3000); disp = r.disp(); n0 = len(ev)
    c, o = e.req('/slot', stand='A00000'); check('voice parked', (c, o) == (200, b'standing'), o); mine = [x for x in ev[n0:] if x[3]]; now = {g: v for _, g, v, _ in mine}
    check('  right voice, address, pitch 1.0, no volume', now[0x3E] == 27 and now[0x1E] == 0x0A and now[0x1F] == 27 and now[0x10] == 0x40 and not any(now[g] for g in (0x16, 0x17, 0x18, 0x19, 0x32, 0x33, 0x34, 0x35)))
    n1 = len(ev); t1 = r.e.cycles; e.run(1500); check('  Roland goes on: PEEK, display, its own stack, panel held', e.req('/peek', a='F80D', n=2)[1] == b'a502' and r.disp() == disp and r.e.ram[R.TCB] == 6 and r.e.ram[T.HOLD] > 0)
    r.new(); r.send(0xF0, 0x41, 0x10, 0x46, 0x11, 0, 0, 0x10, 0x0D, 0, 0, 0, 5, 0x5E, 0xF7); r.run(900_000); check('  Roland answers its own messages', any(q[:2] == [0xF0, 0x41] for q in T.split(r.new())[0]))
    t2 = r.e.cycles; cut = len(ev); c, o = e.req('/slot', stand='0'); check('voice stopped', (c, o) == (200, b'stopped'), o); now = {g: v for _, g, v, x in ev[cut:] if x}; check('  bank 0, pitch 0', now[0x1E] == now[0x1F] == now[0x10] == now[0x11] == 0)
    e.run(500); t3 = r.e.cycles
    if folder:                                                               # rest / parked / stopped: reads per bank and frame
        a = np.array([(int(c / 312.5), g, v) for c, g, v, _ in ev], '<i4'); p = os.path.join(folder, 'sl.bin'); a.tofile(p); w = [ev[n0][0] - 3_000_000, t1 + 1_000_000, t3 - 2_000_000]
        q = subprocess.run([os.path.join(folder, 'reads.exe'), p] + [str(int(x / 312.5)) for x in w], capture_output=True, text=True, check=True).stdout.split('\n'); q = [[float(x) for x in l.split()] for l in q if l]
        for n, l in zip(('rest', 'parked', 'stopped'), q): print('      chip model, %s: reads per frame and bank' % n, {i: x for i, x in enumerate(l) if x})
        check('chip model: slot A read every frame only while parked', q[0][10] == 0 and q[1][10] >= 1 and q[1][10] == int(q[1][10]) and q[2][10] == 0, '%g per frame' % q[1][10]); check('chip model: nobody else uses the empty slots', q[1][12] == q[0][12] == 0)
    def pulses(t, n=None, high=1): b = (C.c_uint32 * len(t))(*t); e.d.h_pulses(b, len(t), len(t) // 2 if n is None else n, high)
    pulses(lows(31250, (1000, 4000), 150, 2000)); c, o = e.req('/slot', us=2000); n, us, l, x = LS.parse(o.decode()); check('listener page', c == 200 and (n, us, len(l), x) == (128, 2000, 128, False) and LS.pattern(l)[:2] == (2, 31250), LS.pattern(l))
    pulses([], 448); check('counting while the CPU reads', e.req('/slot', wave='A00000', n=8) == (200, b'448')); check('nonsense refused', e.req('/slot', wave='1000000')[0] == e.req('/slot', stand='-1')[0] == e.req('/slot', wave='0', n=99)[0] == 400)
    e.mute = True; e.run(9000); check('Roland off: said so', e.req('/slot', stand='A00000') == (504, b'The M-DC1 does not answer'), ''); e.mute = False
    # the PC tool, against made-up slots
    fmt = lambda t, us, high='high', n=None: 'counted %d in %d us, starts %s, cut 0\n%s' % (len(t) // 2 if n is None else n, us, high, ' '.join(map(str, t)))
    def tool(parked, wave=(0, 448, 0), rest=()):
        def fake(u, timeout=0):
            a = {k: v[0] for k, v in LS.urllib.parse.parse_qs(u.split('?')[1]).items()}
            if 'test' in a: o = fmt(lows(1000, (100,), 125, 1000), 1000)
            elif 'wave' in a: o = str(wave[('000000', 'A00000', 'C00000').index(a['wave'])])
            elif 'stand' in a: st[0] = a['stand'] != '0'; o = 'standing' if st[0] else 'stopped'
            else: o = fmt(parked if st[0] else list(rest), int(a['us']))
            return io.BytesIO(o.encode())
        st = [False]; old = LS.urllib.request.urlopen; LS.urllib.request.urlopen = fake; b = io.StringIO()
        try:
            with contextlib.redirect_stdout(b): v = LS.main('x')
        finally: LS.urllib.request.urlopen = old
        return v, [l for l in b.getvalue().splitlines() if l.startswith('RESULT')][0], st[0]
    v, s, st = tool(lows(31250, (1000, 1700, 2400, 3100, 3800), 150, 3000)); check('tool: 5 reads close together = go', v == 0 and '5 time' in s and not st, s)
    v, s, _ = tool(lows(31250, range(0, 31250, 1000), 150, 3000)); check('tool: no pause = no go', v == 1 and 'too short' in s, s)
    v, s, _ = tool([], (0, 0, 0)); check('tool: dead wire', v == 1 and 'does not follow' in s); v, s, _ = tool([], (448, 448, 448)); check('tool: moves for every address', v == 1 and 'does not follow' in s)
    rng = np.random.default_rng(1); z = sorted(int(x) for x in rng.uniform(0, 3e6, 600)); v, s, _ = tool(z); check('tool: random pulses are not called a pattern', v == 1 and 'no steady' in s)
    v, s, _ = tool([int(x + rng.integers(-40, 41)) for x in lows(31250, (1000, 9000), 200, 3000)], (0, 0, 448)); check('tool: slot at C00000, times off by 40 ns', v == 0 and '2 time' in s, s)
    check('nothing sent at a wrong speed', e.clash == 0); shutil.rmtree(d, ignore_errors=True); print('\n%d passed, %d failed' % (ok, fails)); return fails
if __name__ == '__main__': sys.exit(1 if main(*sys.argv[1:2]) else 0)
