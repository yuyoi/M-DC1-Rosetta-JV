"""Backend v1 test in the emulator: python -I tools/test_panel.py
Boots the patched ROM with junk in the battery RAM, then checks PEEK/POKE, panel takeover, injected buttons, LEDs, the timeout,
the wave ROM reader (against a made-up wave ROM) and that our SysEx never mixes with the firmware's own."""
import sys, os, random, multiprocessing
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h8emu
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
B = 0xF800
VER = 2
HOLD, LEDON, INJ, LEDBUF = B + 0x10, B + 0x11, B + 0x12, B + 0xC0
KEYS = list(range(6)) + list(range(8, 13))
wave = lambda a: (a * 167 + (a >> 8) * 91 + (a >> 16) * 13 + 5) & 0xFF        # stands in for the wave ROMs, which nobody has dumped yet
P5 = {}; WA = [0]
_w, _r = h8emu.H8.wr8, h8emu.H8.sound_r
def wr8(s, a, v):
    if a >> 16 == 0xA0 and 0x21 <= a & 0x3F <= 0x23:
        sh = 8 * (0x23 - (a & 0x3F)); WA[0] = (WA[0] & ~(0xFF << sh)) | (v & 0xFF) << sh
    if a == 0xFE8A: s._p5 = v & 0xFF
    if a == 0xFE86 and s._p5: P5[(v & 0xFF)] = s._p5
    return _w(s, a, v)
def sound_r(s, o):
    if o & 0x3F == 0x3F:
        if s.cp == 4: return wave(WA[0])
        if s.cp == 3 or WA[0] >= 0x20: return 1                              # see test_fxtype.py
    return _r(s, o)
h8emu.H8.wr8, h8emu.H8.sound_r, h8emu.H8._p5 = wr8, sound_r, 0

ok = fails = 0
def check(name, good, info=''):
    global ok, fails
    ok += bool(good); fails += not good
    print('%s  %s %s' % ('pass' if good else 'FAIL', name, info if not good or info else ''), flush=True)
class Rig:
    def __init__(s, path, junk=True):
        s.e = h8emu.H8(open(os.path.join(ROOT, path), 'rb').read()); s.e.enable_chip_id_spoof(); s.pos = 0
        if junk:
            rnd = random.Random(7)
            for i in range(0xF800, 0xF900): s.e.ram[i] = rnd.randrange(256)
            s.e.ram[B + 0x0D] = 0xA5; s.e.ram[HOLD] = 0xFF                    # the nasty case: looks valid from last time
    def run(s, n): h8emu.run(s.e, n, 0, [])
    def new(s):
        t = s.e.sci[0].txlog; r = [b for _, b in t[s.pos:]]; s.pos = len(t); return r
    def send(s, *b): s.e.inject_midi(bytes(b))
    def poke(s, a, v): s.send(0xF0, 0x7D, 3, a >> 12, a >> 8 & 15, a >> 4 & 15, a & 15, v >> 4, v & 15, 0xF7)
    def peek(s, a, n):
        s.new(); s.send(0xF0, 0x7D, 2, a >> 12, a >> 8 & 15, a >> 4 & 15, a & 15, n, 0xF7); s.run(500_000)
        r = [m for m in split(s.new())[0] if m[:3] == [0xF0, 0x7D, 2]]
        return bytes(r[0][3 + 2 * i] << 4 | r[0][4 + 2 * i] for i in range(n)) if r and len(r[0]) == 4 + 2 * n else None
    def disp(s): return bytes(s.e.ram[0x248A:0x249A])
    def tap(s, k):
        key = (1 if k >= 8 else 0, k & 7)
        s.e.keys.add(key); s.run(250_000); s.e.keys.discard(key); s.run(250_000)
def split(b):
    """MIDI bytes -> (list of SysEx, anything malformed)"""
    out, cur, bad = [], None, []
    for x in b:
        if x == 0xFE: continue
        if x == 0xF0:
            if cur is not None: bad.append(cur)
            cur = [x]
        elif cur is None: bad.append([x])
        else:
            cur.append(x)
            if x == 0xF7: out.append(cur); cur = None
            elif x & 0x80: bad.append(cur); cur = None
    if cur: bad.append(cur)
    return out, bad

BOOT = 14_500_000
def stock_ram(nudge):
    s = Rig('dumps/mdc1_ic10_be.bin', junk=False); s.run(300_000); s.e.cycles += nudge; s.run(BOOT - 300_000); return bytes(s.e.ram)
def stock_hex(n): return stock_ram(n).hex()
def ours(): r = Rig(os.environ.get('ROMIMG', 'build/mdc1_backend_be.bin')); r.run(BOOT); return r
def stock(): r = Rig('dumps/mdc1_ic10_be.bin', junk=False); r.run(BOOT); return r
# Every part boots its own unit, so they run side by side.
def p_boot(nudged):
    st, r = stock(), ours()
    check('boots to the same display as stock', r.disp() == st.disp() and any(r.disp()), r.disp().hex(' '))
    # stock boots with the timing nudged show which RAM moves by itself; the rest of LIVE is the voice allocation cycle and tick counters
    stocks = [bytes.fromhex(x) for x in nudged] + [bytes(st.e.ram)]
    LIVE = [(0x24BA, 0x24C5), (0x26C4, 0x26FC), (0x5D97, 0x5D98), (0x5DFC, 0x5E0A)]
    diff = [a for a in range(0x1F14, 0xF800) if all(x[a] == stocks[-1][a] for x in stocks) and r.e.ram[a] != st.e.ram[a] and not any(x <= a < y for x, y in LIVE)]
    check('settings and patch RAM same as stock after boot', not diff, '%d bytes differ %s' % (len(diff), ['%04X' % a for a in diff[:12]]))
    check('voice allocation table is sane', sorted(r.e.ram[0x26C4:0x26E0]) == list(range(28)))
    check('junk in battery RAM cleared', r.e.ram[HOLD] == 0 and r.e.ram[B + 0x0E] == VER)
    check('nothing sent by itself', not r.new())
    v = r.peek(B + 0x0D, 2); check('PEEK version', v == bytes([0xA5, VER]), v)

def p_buttons():                                                 # stock behaviour without takeover
    st, r = stock(), ours(); r.new(); moved = []
    for k in KEYS:
        st0 = st.disp(); r0 = r.disp(); st.tap(k); r.tap(k); moved.append((k, st.disp() != st0, r.disp() == st.disp()))
    check('no takeover: every button does what it does on the stock ROM', all(m[2] for m in moved), str(moved) if not all(m[2] for m in moved) else 'display moved for buttons %s' % [m[0] for m in moved if m[1]])
    check('no takeover: no button messages', not r.new())

def p_takeover():
    r = ours(); r.poke(HOLD, 200); r.run(200_000); r0 = r.disp(); r.new(); got = []
    for k in KEYS: r.tap(k); got.append(split(r.new()))
    want = [([[0xF0, 0x7D, 5, k | 0x40, 0xF7], [0xF0, 0x7D, 5, k, 0xF7]], []) for k in KEYS]
    check('takeover: press + release message for all %d buttons' % len(KEYS), got == want, '' if got == want else str(got))
    check('takeover: Roland display did not react', r.disp() == r0)
    r.e.keys |= {(0, 1), (1, 2)}; r.run(250_000); r.e.keys.clear(); r.run(250_000)
    m = [x[3] for x in split(r.new())[0]]; check('two buttons at once', sorted(m) == [1, 10, 0x41, 0x4A], ['%02X' % x for x in m])

def p_leds():
    r = ours(); r.poke(HOLD, 200); r.run(200_000); pat = [0x11, 0x22, 0x44, 0x88, 0x5A]
    for i, x in enumerate(pat): r.poke(LEDBUF + 2 * i + 1, x)
    r.poke(LEDON, 1); r.run(900_000); P5.clear(); r.run(300_000)
    check('LEDs show the ESP pattern', sorted(set(P5.values())) == sorted(pat) and len(P5) == 5, {('%02X' % k): '%02X' % x for k, x in P5.items()})
    r.poke(LEDON, 0); r.run(200_000)

    # the ESP presses an original button
    k = KEYS[0]; r0 = r.disp()
    r.poke(INJ + (k >> 3), 1 << (k & 7)); r.run(400_000); held = r.e.ram[0x23EC + k] & 0x80
    r.poke(INJ + (k >> 3), 0); r.run(400_000)
    check('ESP can press Roland button %d' % k, held and not r.e.ram[0x23EC + k] & 0x80)

def p_wave():                                                    # wave reader, crossing a 64K page, while the firmware answers a request of its own
    r = ours(); r.poke(HOLD, 200); r.run(200_000); r.new(); a0 = 0x12FFD0; n = 6
    r.send(0xF0, 0x7D, 7, *[a0 >> s & 15 for s in (20, 16, 12, 8, 4, 0)], n, 0xF7)
    body = [0, 0, 0x10, 0, 0, 0, 0, 0x1F]; ck = -sum(body) & 127
    r.send(0xF0, 0x41, 0x10, 0x46, 0x11, *body, ck, 0xF7)
    r.poke(HOLD, 100); r.run(700_000); r.e.keys.add((0, 0)); r.run(2_500_000); r.e.keys.clear(); r.run(300_000)
    msgs, bad = split(r.new()); data = bytearray(); sums = True; seq = []
    for m in msgs:
        if m[:3] == [0xF0, 0x7D, 7]:
            p = m[4:68]; sums &= sum(p) & 127 == m[68] and len(m) == 70; seq.append(m[3])
            for g in range(8): data += bytes(p[8 * g + 1 + i] | (p[8 * g] >> i & 1) << 7 for i in range(7))
    check('wave reader: right bytes, order and checksums', bytes(data) == bytes(wave(a0 + i) for i in range(56 * n)) and sums and seq == list(range(n)), '%d bytes' % len(data))
    rol = [m for m in msgs if m[1] == 0x41]
    check('Roland answers its own SysEx request at the same time', rol and all(sum(m[5:-1]) & 127 == 0 for m in rol), ' '.join('%02X' % x for x in (rol[0] if rol else [])))
    check('button messages got through too', [0xF0, 0x7D, 5, 0x40, 0xF7] in msgs)
    check('no mixed or broken messages', not bad, str(bad[:3]) if bad else '')

def p_gone():                                                    # the ESP goes away
    r = ours(); k = KEYS[0]; r.poke(HOLD, 200); r.run(200_000); r.poke(HOLD, 1); r.run(1_500_000); check('no refresh: takeover ends', r.e.ram[HOLD] == 0)
    r.new(); st0 = r.disp(); r.tap(k); check('stock panel is back, no messages', not r.new() and r.e.ram[B + 0x0E] == VER)
PARTS = ('boot', 'buttons', 'takeover', 'leds', 'wave', 'gone')
def part(a):
    import io, contextlib, traceback
    global ok, fails; ok = fails = 0; b = io.StringIO()
    with contextlib.redirect_stdout(b):
        try: globals()['p_' + a[0]](*a[1:])
        except Exception: check(a[0] + ' crashed', False, traceback.format_exc())
    return b.getvalue(), ok, fails
def main():
    with multiprocessing.Pool(9) as pool:
        nudged = pool.map_async(stock_hex, (5100, 1700, 9300, 3300), 1); rest = [pool.apply_async(part, ((n,),)) for n in PARTS[1:]]; res = [part(('boot', nudged.get()))] + [x.get() for x in rest]
    for o, _, _ in res: print(o, end='')
    f = sum(x[2] for x in res); print('\n%d passed, %d failed' % (sum(x[1] for x in res), f)); return f
if __name__ == '__main__': sys.exit(1 if main() else 0)
