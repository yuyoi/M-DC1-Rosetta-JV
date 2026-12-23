"""jump_play.py in the emulator. Voice 27 of the sound chip walks through the wave ROM copy, one step every 312.5 cycles.   python tools/test_jumps.py [pitch]"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h8emu, chipreg, jump_play as J, jump_list as JL, ram_player as R, test_panel as T
def main(pitch=1.):
    rom = open(os.path.join(J.ROOT, 'dumps', 'waves.bin'), 'rb').read(); y = JL.chord() * JL.LEVEL * 2 ** 19; P, o = JL.fit(y, *JL.book(rom, 8), True); P = [int(x) for x in P]; bad = 0
    def check(n, g, info=''): nonlocal bad; bad += not g; print('%s  %s %s' % ('pass' if g else 'FAIL', n, info), flush=True)
    check('the chord fits', JL.quality(y, o) > 20 and o[-1] == 0, '%.1f dB' % JL.quality(y, o)); r = T.ours(); e = r.e; chipreg.fit(e); st = dict(on=False, t=0, ph=0)
    def walk(s):
        c = s.c1[27]; on = s.cmask >> 27 & 1
        if on and not st['on']: st.update(on=True, t=s.cycles + 625, ph=0)
        if not on: st['on'] = False; return
        while s.cycles >= st['t']:
            st['t'] += 312.5; st['ph'] += s.c2[27][0]; b = (s.c2[27][7] >> 8 & 15) << 20
            while st['ph'] >= 0x4000:
                st['ph'] -= 0x4000; a = c[4]; x = rom[b | a >> 5]; x = x >> 4 if a & 16 else x & 15; d = rom[b | a]; c[5] = (c[5] + ((d - 256 * (d > 127)) << x)) & 0xFFFFF; c[4] = c[2] if a == c[0] else (a + 1) & 0xFFFFF
    bw, br = h8emu.H8.wr8, h8emu.H8.sound_r
    def wr(s, a, v):
        if a >> 16 == 0xA0: walk(s)
        bw(s, a, v)
    def rd(s, o):
        walk(s); q = br(s, o)
        if o < 4: walk(s)
        return q
    h8emu.H8.wr8 = wr; h8emu.H8.sound_r = rd; parts = J.build(P, jumps=900, pitch=int(pitch * 0x4000)); disp = r.disp()
    for a, b in parts.items(): e.ram[a:a + len(b)] = b
    was = bytes(e.ram); a = R.TCB; r.send(0xF0, 0x7D, 3, a >> 12, a >> 8 & 15, a >> 4 & 15, a & 15, R.PAGE >> 4, R.PAGE & 15); r.run(9000); r.send(0xF7)
    for _ in range(1500):
        r.run(1000)
        if e.ram[J.DONE] == 0xD0: break
    check('900 jumps, voice never lost', e.ram[J.DONE] == 0xD0 and e.ram[J.ERR] == 0 and e.ram[J.LEFT:J.LEFT + 2] == b'\0\0'); p, g, l, base = J.check(P, 8, rom, bytes(e.ram[J.LOG:J.LOG + 4 * len(P)]))
    check('voice in the right piece', p == len(P), '%d of %d' % (p, len(P))); check('running sum is the one in the list', g == len(P), '%d of %d' % (g, len(P)))
    check('no other RAM touched', not [a for a in range(0xD580, 0xF800) if e.ram[a] != was[a] and not J.LOG <= a < J.LOG + 4 * len(P)]); r.run(400_000)
    check('the M-DC1 goes on', r.peek(0xF80D, 2) == b'\xA5\x02' and r.disp() == disp); return bad
if __name__ == '__main__': sys.exit(main(*(float(x) for x in sys.argv[1:])))
