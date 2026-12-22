"""Changes reverb type / chorus type over SysEx (DT1, performance common) in the emulator and logs every effect-page chip write.
python -I tools/test_fxtype.py"""
import sys, os, copy, struct
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h8emu
LOG = []
_orig = h8emu.H8.wr8
def wr8(self, a, v):                       # own log: the emulator's sound_writes is a capped deque
    if (a >> 16) == 0xA0:
        o = a & 0x3F
        if o == 0x3E: self._pg = v & 0x1F
        LOG.append((self.steps, self._pg, o, v & 0xFF))
        if 0x21 <= o <= 0x23: self._wa = (self._wa & ~(0xFF << 8 * (0x23 - o))) | (v << 8 * (0x23 - o))
    return _orig(self, a, v)
h8emu.H8.wr8 = wr8; h8emu.H8._pg = 0; h8emu.H8._wa = 0
_sr = h8emu.H8.sound_r
def sound_r(self, o):                      # A0:003F = wave ROM byte at the address in 21-23. No wave ROM dump: signature below 0x20, 01 above
    if (o & 0x3F) == 0x3F and (self.cp == 3 or self._wa >= 0x20): return 1      # (01 keeps the demo-song table in 3:4913 from overrunning RAM)
    return _sr(self, o)
h8emu.H8.sound_r = sound_r
def dt1(model, addr, data, dev=0x10):
    body = list(addr) + list(data)
    return bytes([0xF0, 0x41, dev, model, 0x12] + body + [(-sum(body)) & 0x7F, 0xF7])
rom = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'dumps', 'mdc1_ic10_be.bin'), 'rb').read()
W = lambda a: struct.unpack('>H', rom[a:a + 2])[0]
base = h8emu.H8(rom); base.enable_chip_id_spoof()
h8emu.run(base, 14_500_000, 0, [])
def show(e): return 'struct D402:', bytes(e.ram[0xD402:0xD40F]).hex(' '), '| D410:', bytes(e.ram[0xD410:0xD41F]).hex(' '), '| 253E:', bytes(e.ram[0x253E:0x254A]).hex(' ')
print('booted', *show(base))
def pages(log):
    st = {}
    for _, p, o, v in log:
        if p >= 0x1C and (0x10 <= o < 0x20 or 0x30 <= o < 0x38): st[(p, o)] = v
    return st
def test(name, model, addr, data, steps=2_500_000):
    e = copy.deepcopy(base); LOG.clear()
    e.inject_midi(dt1(model, addr, data)); h8emu.run(e, steps, 0, [])
    st = pages(LOG)
    w = lambda p, o: (st.get((p, o), 0) << 8) | st.get((p, o + 1), 0)
    taps = [w(0x1C, o) for o in (*range(0x10, 0x20, 2), *range(0x30, 0x38, 2))] + [w(0x1D, o) for o in (*range(0x10, 0x20, 2), 0x30)]
    print('%-22s writes %5d  effect-page %4d  ptr %s' % (name, len(LOG), sum(1 for x in LOG if x[1] >= 0x1C and x[2] != 0x3E), bytes(e.ram[0xD402:0xD405]).hex()))
    return taps, e
def coefs(e_log=None):
    st = pages(LOG); return {'%02X.%02X' % k: v for k, v in sorted(st.items())}
if __name__ == '__main__':
    test('control (model 6A)', 0x6A, (0, 0, 0x10, 0x0D), [3])
    for t in range(8):
        taps, e = test('reverb type %d' % t, 0x46, (0, 0, 0x10, 0x0D), [t])
        p = W(0xF8BA + 2 * t); want = [W(p + 2 * k) for k in range(21)]
        print('     taps on chip == ROM preset %d: %s%s' % (t, taps == want, '' if taps == want else '  differ at ' + str([(i, '%04X' % a, '%04X' % b) for i, (a, b) in enumerate(zip(taps, want)) if a != b])))
