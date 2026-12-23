"""Plays a looping jump list (jump_list.py) on a real M-DC1: no wire on the wave bus, no ROM burn, gone after a power cycle. docs/JUMP_LIST.md
Code and list go into the M-DC1's RAM through the ESP, voice 27 plays, and the code notes where the voice is and what the chip's running sum says. Loading takes about a minute.
The M-DC1 does nothing else for those two seconds. Mind the volume.
  python tools/jump_list.py chord dumps/chord.npy ; python tools/jump_play.py 192.168.4.1 dumps/chord.npy [pitch, 1 = normal] [volume 0-127]"""
import sys, os, time, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, h8asm, ram_player as R
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); LIST, LOG, MAX, N = 0xE000, 0xE800, 512, 4; DONE, ERR, LEFT = R.PAR + 6, R.PAR + 7, R.PAR + 8
def build(P, bank=8, jumps=18000, voice=27, level=0x40, pan=0x40, cutoff=0x3E80, damp=0x50, pitch=0x4000):
    assert 3 < len(P) <= MAX, 'a list for the RAM has 4 to %d pieces' % MAX
    a = h8asm.Asm(0x88, R.CODE); L = a.label; bit = 1 << (voice & 15)
    chip = lambda r, v: a.raw(0xED, r, 0x07, v >> 8, v & 0xFF)                                    # MOV.W #v, @(r, R5) with R5 = 0, EP = A0 = the sound chip
    hi = lambda r, v: a.raw(0xE5, r, 0x06, v); rdw = lambda r, d: a.raw(0xED, d, 0x80 + r)
    def wait(name, k): a.mov_w_imm(4, k); L(name); a.dec_w(4); a.bne(name)
    a.mov_b_r_abs(R.SLEEP_SP + 3, 0); a.mov_b_imm_abs(DONE, 0); a.clr_b_abs(ERR); a.mov_b_imm_a8(0x8A, 0); a.ldc_ep(0xA0); a.clr_w(5); hi(0x3E, voice)
    def mask(off):
        for i in (0, 1):
            a.mov_w_abs_r(1, 0x2A40 + 2 * i); a.raw(0xA9, 0x15)
            if off and i == (voice < 16): a.and_w_imm(1, 0xFFFF & ~bit)
            a.mov_w_r_d8(2 * i, 5, 1)
        a.tst_b_d8(0, 5)
    mask(True)
    for r, v in ((0x05, P[0]), (0x09, P[1]), (0x0D, P[0] + N - 1)): hi(r, v >> 16); chip(r + 1, v & 0xFFFF)      # start, loop = the next piece, end
    chip(0x10, 0); chip(0x12, 0); chip(0x14, 0); chip(0x1E, bank << 8 | voice); chip(0x1C, damp << 8); chip(0x1A, (cutoff >> 7) << 8)
    for r in (0x25, 0x29, 0x2D): hi(r, 0); chip(r + 1, 0)
    mask(False); wait('w2', 120)
    chip(0x32, 0); chip(0x34, 0); chip(0x36, cutoff); chip(0x16, level << 9); chip(0x18, 0xFE00); chip(0x12, pan << 8 | pan); chip(0x32, level << 8); chip(0x34, 0x7F00)
    a.mov_w_imm(1, LIST + 4); a.mov_w_imm(2, LOG); a.mov_w_imm(6, jumps); a.raw(0xF9, 0, 2, 0x83)    # R3 = where the next piece starts
    chip(0x10, pitch); a.mov_w_imm(4, 3000)
    L('poll')
    a.raw(0xE5, 0x05, 0x16); a.raw(0x00); rdw(0, 0x3A)                                             # where is the voice now
    a.raw(0xAB, 0x30); a.cmp_w_imm(0, N); a.bcs('hop'); a.dec_w(4); a.bne('poll'); a.inc_b_abs(ERR); a.bra16('end')
    L('hop')                                                                                       # it has jumped: only now may the end move, or the voice runs off
    a.mov_b_idx_r(4, 1, 1); a.mov_b_r_d8(0x0D, 5, 4); a.add_w_imm(3, N - 1); a.mov_w_r_d8(0x0E, 5, 3)
    a.add_w_imm(1, 4); a.cmp_w_imm(1, LIST + 4 * len(P)); a.bne('nw'); a.mov_w_imm(1, LIST); L('nw')
    a.mov_b_idx_r(4, 1, 1); a.mov_b_r_d8(0x09, 5, 4); a.raw(0xF9, 0, 2, 0x83); a.mov_w_r_d8(0x0A, 5, 3)
    a.cmp_w_imm(2, LOG + 4 * len(P)); a.beq('nl')                                                  # first time round: note the place and the sum
    a.mov_b_r_ind(2, 0, True); a.raw(0xE5, 0x25, 0x16); a.raw(0x00); a.mov_b_d8_r(0, 0x39, 5); a.mov_b_r_ind(2, 0, True); rdw(0, 0x3A); a.raw(0xCA, 0x90)
    L('nl'); a.mov_w_imm(4, 600); a.dec_w(6); a.bne('poll')
    L('end')
    for r in (0x16, 0x18, 0x32, 0x34, 0x36, 0x10): chip(r, 0)
    for r in (0x25, 0x29, 0x2D): hi(r, 0); chip(r + 1, 0)
    a.mov_w_r_abs(LEFT, 6); a.mov_b_a8_r(0, 0xCD)
    for b in (6, 5, 4, 3): a.bclr_a8(0xCC, b)
    a.mov_b_imm_abs(DONE, 0xD0); a.raw(0x5F, R.SLEEP_SP >> 8, R.SLEEP_SP & 0xFF); a.mov_w_r_abs(R.TCB, 7); a.raw(0xC7, 0x8B, 0x02, 0x7F, 0xC7, 0x8C, 0xCF, 0x88, 0x11, 0x19)
    code = a.assemble(); assert R.CODE + len(code) <= 0xFFFF
    frame = b''.join(w.to_bytes(2, 'big') for w in (0xFE,) + (0,) * 7 + (0x88, 0x0700, 0x88, R.CODE)); lst = b''.join((p >> 16).to_bytes(2, 'big') + (p & 0xFFFF).to_bytes(2, 'big') for p in P)
    return {R.CODE: code, R.FRAME: frame, LIST: lst, R.PAR: bytes(12)}
def sums(P, bank, rom):
    """what the chip's running sum should be after every byte"""
    out = []; s = 0
    for p in P:
        for o in range(p, p + N): e = rom[bank << 20 | o >> 5]; e = e >> 4 if o & 16 else e & 15; d = rom[bank << 20 | o]; s += (d - 256 * (d > 127)) << e; out.append(s)
    return np.array(out)
def check(P, bank, rom, log):
    """(jumps with the voice in the right piece, sums that are right in all 20 bits, right in the low 16 bits, offset left over from the start)"""
    g = np.frombuffer(log, np.uint8).reshape(-1, 4).astype(int); w = sums(P, bank, rom); v = (g[:, 1] & 15) << 16 | g[:, 2] << 8 | g[:, 3]; v -= (v >> 19) << 20
    d = v - w[((np.arange(len(P)) + 1) * N + g[:, 0] - 1) % len(w)]; base = int(np.median(d)); return int((g[:, 0] < N).sum()), int((d == base).sum()), int(((d - base) & 0xFFFF == 0).sum()), base
def main(host, path, pitch=1., level=0x40, jumps=18000):
    get = lambda u: urllib.request.urlopen('http://%s%s' % (host, u), timeout=6).read().decode(); t0 = time.time()
    def peek(a, n):
        for _ in range(8):
            try:
                b = bytes.fromhex(get('/peek?a=%X&n=%d' % (a, n)))
                if len(b) == n: return b
            except Exception: pass
            time.sleep(.15)
        raise SystemExit('The M-DC1 does not answer')
    read = lambda a, n: b''.join(peek(x, min(48, a + n - x)) for x in range(a, a + n, 48))
    def put(a, b):
        for _ in range(4):
            have = read(a, len(b)); d = [i for i in range(len(b)) if have[i] != b[i]]
            if not d: return
            for i in d: get('/poke?a=%X&v=%X' % (a + i, b[i]))
            time.sleep(.1)
        raise SystemExit('The code did not arrive in one piece')
    l = [int(x) for x in np.load(path)]; bank, P = l[0], l[1:]; rom = open(os.path.join(ROOT, 'dumps', 'waves.bin'), 'rb').read(); parts = build(P, bank, jumps, level=level, pitch=int(pitch * 0x4000))
    if peek(0xF80D, 1) != b'\xA5': raise SystemExit('Our ROM is not in this M-DC1')
    for a, b in parts.items():
        if a != R.FRAME: put(a, b)
    print('loaded in %.0f s' % (time.time() - t0), flush=True)
    for go in range(6):
        put(R.PAR, bytes(12)); put(R.FRAME, parts[R.FRAME])
        if peek(R.TCB, 2) != R.SLEEP_SP.to_bytes(2, 'big'): time.sleep(.3); continue
        get('/poke?a=%X&v=%X' % (R.TCB, R.PAGE)); time.sleep(jumps / 8000 / pitch + .8); p = peek(R.PAR, 12)
        if p[6] == 0xD0: break
    else: raise SystemExit('It did not start')
    place, good, low, base = check(P, bank, rom, read(LOG, 4 * len(P))); print('%d of %d jumps done, voice lost %d times' % (jumps - (p[8] << 8 | p[9]), jumps, p[7]))
    print('noted %d jumps: voice in the right place %d, sum right %d, right in the low 16 bits %d (offset %d)' % (len(P), place, good, low, base))
if __name__ == '__main__': main(sys.argv[1], sys.argv[2], *(f(x) for f, x in zip((float, int), sys.argv[3:])))
