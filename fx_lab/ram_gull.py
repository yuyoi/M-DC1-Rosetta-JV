"""SAM Artificial Wave Synthesis ON THE UNIT, no burn: code + a table of loop rows in the M-DC1's RAM (loaded and started like ram_jumps.py).
Voice 27 walks through free loops of Roland's own wave ROM: new loop address at the row's time, new end + pitch + level once the voice is seen in the new loop.
Interrupts off while it plays (Roland frozen for those seconds), time from Roland's 1 ms timer."""
import sys, pickle; sys.path[:0] = ['tools', 'fx_lab']
import h8asm, ram_player as R
LIST, ROW = 0xE000, 12; PAR = R.PAR; WD, MS, DONE, ERR, AT, HIT = PAR, PAR + 2, PAR + 6, PAR + 7, PAR + 8, PAR + 5; GAIN = 170
def rows(steps, P, NP, bank):
    """one row per step: t (ms), start high, end high, start low, end low, pitch, level. start high FF = same loop, only pitch and level. -> bytes, first loop, numbers"""
    out = []; t = 0; cur = None; first = None; skipped = changes = 0; p = 0x4000; fl = []; cf = next((st[4] for st in steps if len(st) > 4 and st[4]), None)          # fl: the filter of every row (the step's own, a rest keeps the one before)
    for kind, n, pk, T, *f5 in steps:
        ms = t // 32; t += n; cf = f5[0] if f5 and f5[0] else cf; fl.append(cf)
        if kind == 'rest' or not pk: out.append((ms, 0xFF, 0, 0, 0, p, 0x0090)); continue
        i, g = pk[0]; b, a, L = (int(q) for q in (P if kind == 'tone' else NP)[i]); assert b == bank; e = a + L - 1; lv = min(255, int(round(g * GAIN))) << 8 | 0x90; np_ = int(round(16384 * L / T)) if kind == 'tone' else 0x4000
        if first is None: first = cur = (a, L)
        if (a, L) == cur: p = np_; out.append((ms, 0xFF, 0, 0, 0, p, lv)); continue
        ca, cL = cur; far = e < ca or a > ca + cL - 1; lo = ((ca - a) & 0xFFFF) >= L and ((a - ca) & 0xFFFF) >= cL          # apart, also when only the low 16 bits of the address are looked at
        if not (far and lo): skipped += 1; out.append((ms, 0xFF, 0, 0, 0, p, lv)); continue
        p = np_; cur = (a, L); changes += 1; out.append((ms, a >> 16, e >> 16, a & 0xFFFF, e & 0xFFFF, p, lv))
    out.append((t // 32, 0xFE, 0, 0, 0, 0, 0)); fl.append(cf); assert len(fl) == len(out); rows.filt = fl if cf else None; return b''.join(bytes([m >> 8, m & 255, sh, eh, sl >> 8, sl & 255, el >> 8, el & 255, pp >> 8, pp & 255, lv >> 8, lv & 255]) for m, sh, eh, sl, el, pp, lv in out), first, dict(rows=len(out), changes=changes, skipped=skipped, ms=t // 32)
def build(table, first, bank, voice=27):
    a0, L0 = first; a = h8asm.Asm(0x88, R.CODE); L = a.label; bit = 1 << (voice & 15); chip = lambda r, v: a.raw(0xED, r, 0x07, v >> 8, v & 0xFF); hi = lambda r, v: a.raw(0xE5, r, 0x06, v)
    def wait(name, k): a.mov_w_imm(4, k); L(name); a.dec_w(4); a.bne(name)
    def tick(n): a.raw(0x0D, 0xB2, 0x84); a.mov_w_r_r(0, 4); a.raw(0xAA, 0x30); a.bcc('t' + n); a.inc_w(6); L('t' + n); a.mov_w_r_r(2, 4)          # Roland's timer counts 0..2500 and starts again: a reading below the last one = 1 ms more
    def dog(n): a.raw(0x1D, WD >> 8, WD & 0xFF, 0x08); a.bne('d' + n); a.bra16('err'); L('d' + n)                                                 # 65536 looks with no row done: give up, hand the unit back
    def mask(off):
        for i in (0, 1):
            a.mov_w_abs_r(1, 0x2A40 + 2 * i); a.raw(0xA9, 0x15)
            if off and i == (voice < 16): a.and_w_imm(1, 0xFFFF & ~bit)
            a.mov_w_r_d8(2 * i, 5, 1)
        a.tst_b_d8(0, 5)
    a.mov_b_r_abs(R.SLEEP_SP + 3, 0); a.mov_b_imm_abs(DONE, 0); a.clr_b_abs(ERR); a.mov_b_imm_a8(0x8A, 0); a.ldc_ep(0xA0); a.clr_w(5); hi(0x3E, voice)
    mask(True); chip(0x1E, bank << 8 | voice)                                                       # the voice starts the way Roland starts a note (0:2783), with our loop in place of the wave
    for r, v in ((0x05, a0), (0x09, a0), (0x0D, a0 + L0 - 1)): hi(r, v >> 16); chip(r + 1, v & 0xFFFF)
    for r, v in ((0x16, 0xA0BA), (0x1A, 0x7F5C), (0x1C, 0x2900), (0x14, 0x5F0A), (0x12, 0x5759), (0x18, 0x00BA), (0x10, 0x4000)): chip(r, v)
    mask(False); a.mov_w_imm(1, LIST); a.clr_w(6); a.raw(0x0D, 0xB2, 0x82); a.raw(0x1D, WD >> 8, WD & 0xFF, 0x13)
    L('set'); tick('a'); dog('a')
    a.mov_w_idx_r(0, 0, 1); a.raw(0xA8, 0x76); a.bcs('set')                                         # is the row's time here
    a.mov_b_idx_r(4, 2, 1); a.cmp_b_imm(4, 0xFE); a.bne('n1'); a.bra16('end'); L('n1'); a.cmp_b_imm(4, 0xFF); a.beq('pl')
    a.mov_b_r_d8(0x09, 5, 4); a.mov_w_idx_r(3, 4, 1); a.mov_w_r_d8(0x0A, 5, 3)                      # new loop address, high part first
    a.clr_b_abs(HIT); wait('w0', 100)                                                              # ON THE UNIT the read-back can still show what was just written: let the chip take the write first,
    L('wt'); tick('b'); dog('b')                                                                   # give it time between asking and reading, and believe it only when two looks in a row agree
    a.tst_b_d8(5, 5); wait('w1', 50); a.raw(0xED, 0x3A, 0x80); a.raw(0xAB, 0x30)                       # where is the voice, counted from the new loop's start
    a.mov_w_idx_r(4, 6, 1); a.raw(0xAB, 0x34); a.inc_w(4); a.raw(0xAC, 0x70); a.bcs('in'); a.clr_b_abs(HIT); a.bra('wt')           # not in the new loop yet
    L('in'); a.inc_b_abs(HIT); a.cmp_b_imm_abs(HIT, 2); a.bcs('wt')
    a.mov_b_idx_r(4, 3, 1); a.mov_b_r_d8(0x0D, 5, 4); a.mov_w_idx_r(4, 6, 1); a.mov_w_r_d8(0x0E, 5, 4)   # it is in: new end
    L('pl'); a.mov_w_idx_r(4, 8, 1); a.mov_w_r_d8(0x10, 5, 4); a.mov_w_idx_r(4, 10, 1); a.mov_w_r_d8(0x18, 5, 4)   # pitch, level
    a.add_w_imm(1, ROW); a.raw(0x1D, WD >> 8, WD & 0xFF, 0x13); a.bra16('set')
    L('err'); a.inc_b_abs(ERR); a.tst_b_d8(5, 5); a.raw(0x00); a.mov_b_d8_r(0, 0x39, 5); a.mov_b_r_abs(PAR + 4, 0); a.raw(0xED, 0x3A, 0x80); a.mov_w_r_abs(PAR + 10, 0)          # gave up: note where the voice is (high digit, low word)
    L('end'); chip(0x18, 0x0090); a.mov_w_r_abs(AT, 1); a.mov_w_r_abs(MS, 6); a.mov_w_imm(3, 8); L('fo'); wait('fw', 60000); a.dec_w(3); a.bne('fo')      # fade out, then leave the voice the way ram_jumps does
    for r in (0x16, 0x18, 0x10): chip(r, 0)
    a.mov_b_a8_r(0, 0xCD)
    for b in (6, 5, 4, 3): a.bclr_a8(0xCC, b)
    a.mov_b_imm_abs(DONE, 0xD0); a.raw(0x5F, R.SLEEP_SP >> 8, R.SLEEP_SP & 0xFF); a.mov_w_r_abs(R.TCB, 7); a.raw(0xC7, 0x8B, 0x02, 0x7F, 0xC7, 0x8C, 0xCF, 0x88, 0x11, 0x19)
    code = a.assemble(); build.labels = dict(a.labels); frame = b''.join(w.to_bytes(2, 'big') for w in (0xFE,) + (0,) * 7 + (0x88, 0x0700, 0x88, R.CODE)); assert R.CODE + len(code) <= 0x10000 and LIST + len(table) <= 0xF800, (len(code), len(table))
    return {R.CODE: code, R.FRAME: frame, LIST: table, PAR: bytes(12)}
def load(pkl='fx_lab/out/gull_sam_1bank.wav.pkl'):
    d = pickle.load(open(pkl, 'rb')); steps, banks = d['steps'][1]; table, first, info = rows(steps, d['P'], d['NP'], banks[0]); return build(table, first, banks[0]), info, d, banks[0]
if __name__ == '__main__':
    parts, info, d, bank = load(); print(info, 'bank', bank, {'%04X' % k: len(v) for k, v in parts.items()})
