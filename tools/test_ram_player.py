"""The RAM player (ram_player.py) in the emulator: loaded with POKEs only, a sound streamed in at 31250 bytes a second, then everything normal again.
  python tools/test_ram_player.py [folder with replay.exe]     with the folder: the chip writes also run through the chip model and are compared with the sound"""
import sys, os, subprocess
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, test_panel as T, ram_player as R, wave_decode as W, h8emu
ROOT = T.ROOT; REG = 0x25 if 'cutoff' in os.environ.get('SET', '') else 0x29; ok = fails = 0; AMP = float(os.environ.get('AMP', '.8'))
def check(n, g, info=''):
    global ok, fails; ok += bool(g); fails += not g; print('%s  %s %s' % ('pass' if g else 'FAIL', n, info), flush=True)
def load(r, **k):
    _, parts, start = R.build(**k)
    for at, b in parts.items():
        for i, x in enumerate(b): r.poke(at + i, x); r.run(4000)
    r.run(60_000); return parts, start
def start_it(r, a, v): r.send(0xF0, 0x7D, 3, a >> 12, a >> 8 & 15, a >> 4 & 15, a & 15, v >> 4, v & 15); r.run(9000); r.send(0xF7)      # a pause before F7, see player.h
def stream(r, data, period=320, log=None):
    """bytes on the wire at a steady speed, like the UART: a byte that is not fetched in time is lost"""
    e, s = r.e, r.e.sci[0]; lost = 0; late = 0; t = e.cycles; cyc0 = t
    while s.brr == 9 and e.cycles - t < 3_000_000: e.step()
    if s.brr == 9: return None
    for _ in range(300): e.step()
    t = e.cycles
    for b in data:
        while e.cycles < t: e.step()
        if s.ssr & 0x40: lost += 1; s.ssr |= 0x20
        s.rdr = b; s.ssr |= 0x40; a = e.cycles
        while s.ssr & 0x40 and e.cycles - a < period: e.step()
        late = max(late, e.cycles - a); t += period
    return lost, late
def main(folder=None):
    r = T.Rig('build/mdc1_backend_be.bin'); used = set(); r.run(14_500_000); e = r.e
    ram0 = bytes(e.ram); check('F900-FFFF empty after boot', not any(ram0[0xF900:]))
    parts, start = load(r, **eval('dict(%s)' % os.environ.get('SET', ''))); check('code arrived', all(bytes(e.ram[a:a + len(b)]) == b for a, b in parts.items()), '%d bytes' % sum(map(len, parts.values())))
    check('task 2 sleeps at 06FC', e.ram[R.TCB] == 6 and e.ram[R.TCB + 1] == 0xFC); disp = r.disp()
    # a real Roland loop, 32000 -> 31250 Hz
    rom = open(os.path.join(ROOT, 'dumps', 'waves.bin'), 'rb').read(); _, waves, smp = W.tables(rom); a, lp, en, key = smp[int(os.environ.get('SMP', '0'))]
    x = np.array(W.pcm(rom, a, min(en - a, int(os.environ.get('LEN', '30000')))), float); x = x / max(1, abs(x).max()); x = np.interp(np.arange(0, len(x), 32000 / 31250), np.arange(len(x)), x)
    y = x * AMP; data = R.encode(y); check('8-bit steps', max(abs(np.array([R.VALUE[b] for b in data]) - y * 127)) < .6)
    ev = []; base = h8emu.H8.wr8
    def wr(s, ad, v):
        if ad >> 16 == 0xA0 and s.cp == 0x88: ev.append((s.cycles, ad & 0x3F, v & 0xFF))
        return base(s, ad, v)
    rd = h8emu.H8.sound_r
    def sr(s, o):
        if s.cp == 0x88 and o == 0: ev.append((s.cycles, -1, 0))
        return rd(s, o)
    h8emu.H8.wr8 = wr; h8emu.H8.sound_r = sr
    for rnd in ((1, 2, 3, 4) if not os.environ.get('ONCE') else (1,)):
        ev.clear(); start_it(r, *start); res = stream(r, data); check('round %d: player started' % rnd, res is not None)
        if res is None: return 1
        for _ in range(100):
            if e.ram[R.PAR + 6] == 0xD0: break
            r.run(2000)
        check('  ended by itself', e.ram[R.PAR + 6] == 0xD0); n = int.from_bytes(e.ram[R.PAR + 8:R.PAR + 12], 'big')
        check('  every byte taken', n == len(data) and res[0] == 0 and e.ram[R.PAR + 7] == 0, '%d of %d, slowest pick-up %d of 320 cycles' % (n, len(data), res[1]))
        e.sci[0].rxq.clear(); r.run(400_000); check('  Roland goes on: speed 31250, answers PEEK', e.sci[0].brr == 9 and r.peek(0xF80D, 2) == b'\xA5\x02')
        check('  task 2 back on its own stack, display the same', e.ram[R.TCB] == 6 and r.disp() == disp)
    r.new(); r.send(0xF0, 0x41, 0x10, 0x46, 0x11, 0, 0, 0x10, 0x0D, 0, 0, 0, 5, 0x5E, 0xF7); r.run(900_000); m = T.split(r.new())[0]; check('RQ1 is answered', any(q[:2] == [0xF0, 0x41] for q in m), m[:1])
    got = [v for _, g, v in ev if g == REG][:-1]; check('voice got the same bytes in order', bytes(got) == data)
    if folder:
        t0 = ev[0][0]; f = np.array([(int((c - t0) / 312.5), g, v) for c, g, v in ev], '<i4'); p = os.path.join(folder, 'ev.bin'); f.tofile(p); o = os.path.join(folder, 'o.raw'); n = int(f[-1, 0]) + 200
        subprocess.run([os.path.join(folder, 'replay.exe'), p, o, str(n)], check=True); z = np.fromfile(o, '<i4').astype(float).reshape(-1, 2)[:, 0]
        s = next(i for i, q in enumerate(f) if q[1] == REG); at = f[s, 0]; ix = [i for i, q in enumerate(f) if q[1] == REG][:-1]; ref = np.array([R.VALUE[b] for b in data])[np.cumsum(np.bincount(f[ix, 0] - at)) - 1]; m = min(len(ref), len(z) - at - 20)
        c = max((np.corrcoef(ref[:m], z[at + d:at + d + m])[0, 1], d) for d in range(0, 16)); check('chip model plays the loop', c[0] > .99, 'match %.4f, delay %d samples, peak %d' % (c[0], c[1], abs(z).max()))
        import wave; k = z / (abs(z).max() + 1) * 26000; h = wave.open(os.path.join(ROOT, 'dumps', 'ram_player_preview.wav'), 'wb'); h.setparams((1, 2, 32000, 0, 'NONE', '')); h.writeframes(k.astype('<i2').tobytes()); h.close()
    print('\n%d passed, %d failed' % (ok, fails)); return fails
if __name__ == '__main__': sys.exit(1 if main(*sys.argv[1:2]) else 0)
