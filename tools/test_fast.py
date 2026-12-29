"""The fast wave link (backend v2), ESP code and ROM together in the emulator: python tools/test_fast.py
Right bytes at several speeds and across a 64K page, damaged blocks refused, everything back to normal afterwards, an old ROM left alone."""
import sys, os, tempfile, shutil
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import esp_sim as S, test_panel as T
W = lambda a, n: bytes(T.wave(a + i) for i in range(n)); ok = fails = 0
def check(n, g, info=''):
    global ok, fails; ok += bool(g); fails += not g; print('%s  %s %s' % ('pass' if g else 'FAIL', n, info), flush=True)
def main():
    dll = S.build(); d = tempfile.mkdtemp(); r = T.Rig(os.environ.get('ROMIMG', 'build/mdc1_backend_be.bin')); r.run(14_500_000); e = S.Esp(dll, r, d); e.run(3000)
    ms = lambda: S.C.c_uint32.in_dll(e.d, 'h_ms').value; sci = r.e.sci[0]
    peek = lambda: e.req('/peek', a='F80D', n=2)[1]
    check('ROM says version 2', peek().replace(b' ', b'').lower().startswith(b'a502'), peek()); disp = r.disp()
    for bb in (0, 1, 4, 9, 15):
        a = 0x12FF40 + bb * 0x31007; t = ms(); r.e.ram[0x233A] = 0xF9; p0 = len(sci.txlog); c, b = e.req('/wave', a='%X' % a, n=6, fast=bb)
        burst = [i for i in range(p0, len(sci.txlog)) if sci.txbrr[i] == bb]
        check('right bytes at %d baud' % (312500 // (bb + 1)), c == 200 and b == W(a, 768), '%d %d bytes, %d ms' % (c, len(b), ms() - t))
        if bb != 9: check('  sent %d bytes at that speed, speed back to 31250' % len(burst), len(burst) == 6 * 135 and sci.brr == 9)
        check('  the link works after it', e.req('/peek', a='F80D', n=2)[1] == peek())
    a = 0x3FF000; t = ms(); cyc = r.e.cycles; c, b = e.req('/wave', a='%X' % a, n=64, fast=0)
    check('64 blocks', c == 200 and b == W(a, 8192), '%.1f KB/s in the emulator' % (8192 / 1.024 / max(1, ms() - t)))
    c, b = e.req('/wave', a='%X' % 0x20010, n=3); check('the slow reader still works', c == 200 and b == W(0x20010, 168))
    # one damaged byte, for every kind of place in a block
    real = sci.write
    for name, at in (('sync', 135), ('number', 137), ('data', 200), ('checksum', 269), ('first sync', 0)):
        n = [0]
        def bad(reg, v):
            if reg == 3 and sci.brr == 0: v ^= 0x10 * (n[0] == at); n[0] += 1
            return real(reg, v)
        sci.write = bad; c, b = e.req('/wave', a='1000', n=4, fast=0); sci.write = real
        check('damaged %s: refused, next try fine' % name, c == 504 and e.req('/wave', a='1000', n=4, fast=0)[1] == W(0x1000, 512), c)
    e.mute = True; c, _ = e.req('/wave', a='0', n=4, fast=0); e.mute = False; r.e.sci[0].rxq.clear(); check('unplugged: refused', c == 504, c)
    e.run(3000); check('ESP never spoke during a burst', e.clash == 0, e.clash); check('link up again, panel taken over', peek()[:2].lower() == b'a5' and r.e.ram[T.HOLD] > 0)
    r.new(); k0 = r.e.ram[0x23EC]; r.e.keys.add((0, 0)); r.run(250_000); r.e.keys.clear(); r.run(250_000)
    m = T.split(r.new())[0]; check('buttons still come through', [0xF0, 0x7D, 5, 0x40, 0xF7] in m and [0xF0, 0x7D, 5, 0, 0xF7] in m, m); check('Roland display unchanged', r.disp() == disp)
    if os.path.exists(os.path.join(T.ROOT, 'build', 'mdc1_backend_v1_be.bin')):
        old = T.Rig('build/mdc1_backend_v1_be.bin'); old.run(14_500_000); e2 = S.Esp(dll, old, d); e2.run(3000); c, _ = e2.req('/wave', a='0', n=2, fast=0)
        check('ROM version 1: fast refused, slow works', c == 501 and e2.req('/wave', a='0', n=2)[1] == W(0, 112), c)
    else: print('skip  ROM version 1: no build of it here')
    shutil.rmtree(d, ignore_errors=True); print('\n%d passed, %d failed' % (ok, fails)); return fails
if __name__ == '__main__': sys.exit(1 if main() else 0)
