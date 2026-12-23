"""POST /play, ESP code and ROM together in the emulator: python tools/test_play.py"""
import sys, os, tempfile, shutil
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, esp_sim as S, test_panel as T, ram_player as R, play as P, h8emu
ok = fails = 0
def check(n, g, info=''):
    global ok, fails; ok += bool(g); fails += not g; print('%s  %s %s' % ('pass' if g else 'FAIL', n, info), flush=True)
def main():
    dll = S.build(); d = tempfile.mkdtemp(); r = T.Rig('build/mdc1_backend_be.bin'); r.run(14_500_000); e = S.Esp(dll, r, d); e.run(3000); disp = r.disp(); got = []; drop = [False]; base = h8emu.H8.wr8
    def wr(s, a, v):
        if a == 0xA00029 and s.cp == 0x88: got.append(v & 0xFF)
        if drop[0] and a == 0x880000 + R.TCB and v & 0xFF == R.PAGE: return
        return base(s, a, v)
    far = [False]; base_r = h8emu.H8.rd8
    def rd(s, a): return 0xF0 if far[0] and s.cp == 4 and a == 0x880000 + R.TCB + 1 else base_r(s, a)      # only our PEEK sees it
    h8emu.H8.rd8 = rd; h8emu.H8.wr8 = wr; ms = lambda: S.C.c_uint32.in_dll(e.d, 'h_ms').value
    x = np.sin(np.arange(9000) * .11) * np.linspace(1, .2, 9000); data = P.convert(x, 44100); check('converter', len(data) == int(9000 * 31250 / 44100))
    alive = lambda: e.req('/peek', a='F80D', n=2)[1] == b'a502'
    def play(b, head=True): got.clear(); t = ms(); c, o = e.req('/play', 1, head, ('s', b)); return c, o.decode(), ms() - t
    c, o, t = play(data); check('first time: loads the code and plays', c == 200 and o == 'played %d of %d, damaged 0' % (len(data), len(data)), '%s (%d ms)' % (o, t)); check('  the voice got it', bytes(got[:-1]) == data)
    e.run(2500); check('  Roland back to normal, panel taken over', alive() and r.disp() == disp and r.e.ram[T.HOLD] > 0 and r.e.ram[R.TCB] == 6)
    c, o, t = play(data[:3000]); check('second time: no loading', c == 200 and o.startswith('played 3000 of 3000') and t < 1500, '%s (%d ms)' % (o, t))
    junk = len(r.e.sci[0].rxq); q = r.e.ram[0x2228:0x222A]; drop[0] = True; c, o, t = play(data); drop[0] = False; check('player does not start: nothing is streamed', c == 504 and not got and 'did not start' in o, o); e.run(500); check('  link fine', alive())
    far[0] = True; c, o, t = play(data); far[0] = False; check('task somewhere else: refused', c == 504 and not got, o); e.run(1000)
    e2 = play(data, False); check('page without our header: refused', e2[0] == 403 and not got); check('empty: refused', play(b'')[0] == 400)
    c, o, t = play(data); check('still plays after all that', c == 200, o); check('nothing sent at a wrong speed', e.clash == 0, e.clash)
    r.new(); r.e.keys.add((0, 0)); r.run(250_000); r.e.keys.clear(); r.run(250_000); check('buttons still come through', [0xF0, 0x7D, 5, 0x40, 0xF7] in T.split(r.new())[0])
    shutil.rmtree(d, ignore_errors=True); print('\n%d passed, %d failed' % (ok, fails)); return fails
if __name__ == '__main__': sys.exit(1 if main() else 0)
