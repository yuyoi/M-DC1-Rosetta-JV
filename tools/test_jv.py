"""How much JV is in the M-DC1 ROM? Asks for the JV-880 memory areas over SysEx (RQ1) and writes a patch name + tone byte back (DT1). Emulator only."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_panel as T
r = T.Rig(sys.argv[1] if len(sys.argv) > 1 else 'build/mdc1_backend_be.bin'); r.run(14_500_000)
def ck(b): return -sum(b) & 127
def rq(addr, size, steps=1_200_000):
    r.new(); b = list(addr) + list(size); r.send(0xF0, 0x41, 0x10, 0x46, 0x11, *b, ck(b), 0xF7); r.run(steps)
    m, bad = T.split(r.new()); return [x for x in m if x[1] == 0x41], bad
def dt(addr, data):
    b = list(addr) + list(data); r.send(0xF0, 0x41, 0x10, 0x46, 0x12, *b, ck(b), 0xF7); r.run(700_000)
AREAS = [('system common', (0, 0, 0, 0), 0x22), ('temp performance common', (0, 0, 0x10, 0), 0x1F), ('temp performance part 1', (0, 0, 0x18, 0), 0x23), ('temp performance part 8', (0, 0, 0x1F, 0), 0x23),
 ('perf mode: part 1 patch common', (0, 0, 0x20, 0), 0x22), ('perf mode: part 1 tone 1', (0, 0, 0x28, 0), 0x74), ('perf mode: part 7 patch common', (0, 6, 0x20, 0), 0x22),
 ('patch mode: temp patch common', (0, 8, 0x20, 0), 0x22), ('patch mode: temp tone 1', (0, 8, 0x28, 0), 0x74), ('patch mode: temp tone 4', (0, 8, 0x2B, 0), 0x74),
 ('temp rhythm key 1', (0, 7, 0x40, 0), 0x34), ('temp rhythm key 61', (0, 7, 0x7C, 0), 0x34), ('internal performance 1', (1, 0, 0x10, 0), 0x1F), ('internal patch 1', (1, 0x40, 0x20, 0), 0x22), ('internal patch 64', (1, 0x7F, 0x20, 0), 0x22),
 ('internal rhythm key 1', (1, 0x7F, 0x40, 0), 0x34), ('card patch 1', (2, 0x40, 0x20, 0), 0x22)]
if __name__ == '__main__':
    for n, a, s in AREAS:
        m, bad = rq(a, (0, 0, s >> 7, s & 127)); d = sum(len(x) - 11 for x in m)
        print('%-32s %s  asked %3d got %3d %s%s' % (n, ' '.join('%02X' % x for x in a), s, d, 'YES' if d == s else 'no ' if not m else 'part', '  broken' if bad else ''), flush=True)
    for n, a in (('patch mode temp patch', (0, 8, 0x20, 0)), ('perf mode part 1 patch', (0, 0, 0x20, 0)), ('internal patch 1', (1, 0x40, 0x20, 0))):
        dt(a, b'ROSETTA JV  '); m, _ = rq(a, (0, 0, 0, 12)); print('write name to %-24s -> %r' % (n, bytes(m[0][9:-2]) if m else None))
    t = (0, 8, 0x28, 0); dt(t, [2, 0, 5]); m, _ = rq(t, (0, 0, 0, 3)); print('tone 1 wave group=2 (EXP), wave no=5 ->', [x[9:-2] for x in m])
    for c in range(3): dt((0, 0, 0x10, 0x11), [c]); print('chorus type', c, '-> settings pointer %02X%02X' % tuple(r.e.ram[0xD408:0xD40A]))
    # program change, bank 80/81 as in the manual
    for bank, pc in ((80, 4), (81, 9)):
        b0 = bytes(r.e.ram); r.send(0xB0, 0, bank, 0xB0, 32, 0, 0xC0, pc); r.run(2_000_000); print('bank %d program %d: display %s, %d RAM bytes changed' % (bank, pc + 1, r.disp()[:8].hex(' '), sum(x != y for x, y in zip(b0[0x2A00:0xF800], r.e.ram[0x2A00:0xF800]))))
