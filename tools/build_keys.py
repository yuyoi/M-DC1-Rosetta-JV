"""Backend + JUMP ENGINE: a sound made of Roland's own ROM pieces plays from the keys like any other wave.
STATE 2026-12-23: runs in the emulator with a model of the sound chip only. Never burned, never run on a real M-DC1. See docs/JUMP_LIST.md.
Needs build/mdc1_backend_be.bin (tools/build_backend.py) and your own dumps/mdc1_ic10_be.bin.
A voice that Roland starts on a MARKER wave gets our list instead. FRT2 compare B then wakes us right after every jump to fill in the next one.
Roland keeps doing pitch, volume, filter and effects."""
import sys, os
sys.path[:0] = ['tools']
import numpy as np, h8asm, h8500
V, SZ = 4, 28; REC = 0xF910; END = REC + SZ * V; SHF = 0xF9C0; RR = 0xF9E0; RAMEND = 0xF9E2; PAGE, ORG = 4, 0x5000; K1 = int(os.environ.get('K1', 1280000)); RETRY, SYNC, HEAD = 4, int(os.environ.get('SYNC', 4)), 8; SWITCH = 0x4800; GUARD = 100; CATCH = 6; LEAD = 30
# K1 = timer ticks (2.5 MHz) per chip sample * 16384: 1280000 if the chip runs at 32000 Hz, 1237333 at 33103 Hz (24 MHz / 725). To be measured on the unit
# GUARD: the chip moves a voice once per sample period, so a place we read can be up to one period old: wake at least that much + 20 ticks after the jump we worked out
# Interrupt levels: 7 = only our timer (FRT2 compare B). Roland's own 1 ms tick that lived on FRT2 at level 6 moves to FRT1 compare B, still level 6.
# record: 0 tries left (0 = free, FF = waits for Roland to switch it on) | 1 voice | 2 wake time | 4 list pointer: the piece the voice jumps to next | 6 list page | 7 jumps until we look where the voice really is
#         8 ticks per piece | A ticks per sample | C samples per piece | E one less | 10 octaves down | 11 1 = pitch changed: the old wake times say nothing, 80+n = circles in its silent lead-in for n more laps, 40 = Roland let it go: stop it | 12,14 what to divide by the pitch | 16 the piece it is in now | 18 Roland's pitch | 1A the pitch for the chip
# list:   the words for C, E, 12, 14, then the pieces
# SHF: 32 bytes, one per voice: 0 = Roland's, FF = frozen (pitch stays 0: silent), else the low byte of its record
# RR: whose turn it is to make room
class A(h8asm.Asm):
    def w(s, r, d, n): s.raw(0xE8 + n, d, 0x80 + r)                # Rr = @(d,Rn).W
    def b(s, r, d, n): s.raw(0xE0 + n, d, 0x80 + r)
    def sw(s, d, n, r): s.raw(0xE8 + n, d, 0x90 + r)
    def sb(s, d, n, r): s.raw(0xE0 + n, d, 0x90 + r)
    def si(s, d, n, v): s.raw(0xE0 + n, d, 0x06, v)
    def bmi(s, l): s._br(0x2B, l)
    def bsr(s, l): s._br16(0x1E, l)
    def lvl6(s): s.raw(0x0C, 0x06, 0x00, 0x88)                    # let our timer through, nobody else
    def lock(s): s.raw(0x0C, 0x07, 0x00, 0x48); s.sb(0x3E, 5, 4)    # block again and point the chip at our voice again
    def frc(s, r): s.raw(0x0D, 0xB2, 0x80 + r)
def engine(sounds, V=V, loops=()):
    """sounds: [(marker bank, marker start, samples per piece, voices at most, [(bank, page, addr) for normal, half, quarter speed copy])]"""
    a = A(PAGE, ORG); L = a.label; END = REC + SZ * V; SYN = SZ * V; assert END < SHF and SYN + 1 < 128      # SYN (right after the records): somebody has looked at the chip in this round
    def each(again): a.add_w_imm(6, SZ); a.cmp_w_imm(6, END); a.bne(again)
    L('init2'); a.push(0); a.push(1); a.mov_w_imm(1, 0xF900); a.clr_w(0); L('i1'); a.mov_b_r_ind(1, 0, inc=True); a.cmp_w_imm(1, RAMEND); a.bcs('i1'); a.pop(1); a.pop(0)
    a.raw(0xB7, 0x9B, 0x04, 0xFE, 0x8B); a.raw(0x0D, 0xA6, 0x07, 0x04, 0xE2); a.raw(0xC7, 0x8B); a.pjmp(PAGE, 0x4000)                                       # FRT1 compare B = Roland's 1 ms tick
    # ---- Roland writes a pitch (Rr). Ours: halved for the slower copies, and the timer has to know. Stays masked: it is short
    def pitch(r, k):
        a.push(3); a.clr_w(3); a.mov_b_r_r(3, 4); a.mov_b_idx_r(3, SHF, 3); a.bne(k + 'o'); L(k + 's'); a.sw(0x10, 5, r); a.bra(k + 'x')
        L(k + 'o'); a.cmp_b_imm(3, 0xFF); a.beq(k + 'z'); a.raw(0x0C, REC >> 8, 0, 0x43); a.raw(0xE3, 1, 0x74); a.bne(k + 's')
        a.raw(0x12, 0x46); a.mov_w_r_r(6, 3); a.mov_w_r_r(3, r); a.bsr('newp'); a.sb(0x3E, 5, 4); a.sw(0x10, 5, 1); a.raw(0x02, 0x46); a.bra(k + 'x'); L(k + 'z'); a.clr_w(3); a.sw(0x10, 5, 3); L(k + 'x'); a.pop(3)      # R1 R2 R6 saved
    L('pit1'); a.w(1, 0x1C, 0); pitch(1, 'pa'); a.pjmp(0, 0x2848)
    L('pit2'); pitch(1, 'pb'); a.raw(0xC7, 0x8C); a.pjmp(0, 0x5432)
    L('pit3'); pitch(2, 'pc'); a.ldc_ep(0); a.pjmp(0, 0x2A65)
    # pitch R3 for record R6 -> R1 for the chip. A new pitch: look where the voice is right away
    L('newp'); a.raw(0xEE, 0x18, 0x73); a.bne('np1'); a.w(1, 0x1A, 6); a.rts()
    L('np1'); a.lvl6(); a.sw(0x18, 6, 3); a.w(2, 8, 6); a.push(2); a.bsr('t4'); a.pop(2); a.raw(0x0C, 0x07, 0x00, 0x48); a.raw(0xE6, 0, 0x16); a.beq('np2'); a.bmi('np3')       # the sums with our timer let through
    a.mov_w_r_r(3, 2); a.raw(0xEE, 8, 0x33); a.raw(0xAB, 0x09); a.cmp_w_imm(3, 5); a.bcs('np2')                                                               # 2 ticks or less per piece: the next look is soon enough
    a.si(7, 6, 1); a.si(0x11, 6, 1)                                                                                                                         # more: look where it is at the next wake, forget the old wake times
    a.mov_w_r_r(3, 2); a.raw(0xAB, 0x1B); a.raw(0xAB, 0x1B); a.raw(0xAB, 0x32); a.raw(0xEE, 8, 0x72); a._br(0x23, 'np2')                                        # a quarter faster or more: the wake would come too late, look now
    a.raw(0xB7, 0x9B, 0x04, 0xFE, 0x8B); a.frc(2); a.sw(2, 6, 2); a.add_w_imm(2, 24); a.raw(0x0D, 0xB6, 0x92); a.bset_a8(0xB0, 6); a.raw(0xC7, 0x8B)
    L('np2'); a.rts()
    L('np3'); a.rts()
    # pitch in R3, record in R6 -> ticks per piece and per sample, pitch for the chip in R1. Uses R2 R3
    L('t4'); a.b(1, 0x10, 6); a.beq('t6'); L('t7'); a.raw(0xAB, 0x1B); a.raw(0xA1, 0x0C); a.bne('t7')
    L('t6'); a.mov_w_r_r(1, 3); a.cmp_w_imm(3, 0x100); a.bcc('t5'); a.mov_w_imm(3, 0x100); L('t5'); a.push(1); a.mov_w_r_r(1, 3); a.w(2, 0x12, 6); a.w(3, 0x14, 6); a.raw(0xA9, 0xBA); a.sw(8, 6, 3)
    a.clr_w(2); a.raw(0xEE, 0xC, 0xBA); a.sw(0xA, 6, 3); a.pop(1); a.sw(0x1A, 6, 1); a.rts()
    # ---- Roland frees a voice: 56 bit clears in a row. Same thing, but our timer may come in between
    L('vfree'); a.push(2); a.push(3); a.clr_w(2); a.mov_b_r_r(2, 0); a.clr_w(3); a.mov_b_idx_r(3, SHF, 2); a.beq('vf1'); a.cmp_b_imm(3, 0xFF); a.beq('vfc')
    a.raw(0x0C, REC >> 8, 0, 0x43); a.raw(0xE3, 1, 0x72); a.bne('vfc'); a.raw(0xE3, 0, 0x16); a._br(0x2F, 'vf0'); a.raw(0xE3, 7, 0x06, 1); a.raw(0xE3, 0x11, 0x06, 0x40); a.bra('vf1')   # Roland lets a running voice of ours go: the timer stops it at its next turn (11 = 40)
    L('vf0'); a.raw(0xE3, 0, 0x13); L('vfc'); a.raw(0xF2, SHF >> 8, SHF & 255, 0x13); L('vf1'); a.pop(3); a.pop(2); a.raw(*VFREE[:17]); a.raw(0xBF, 0x98); a.lvl6(); a.raw(*VFREE[17:]); a.raw(0xCF, 0x88); a.pjmp(0, 0x4A99)
    # ---- a voice starts: R0 = Roland's record, R4 = voice, R5 = 0, EP = the chip, everything masked
    L('start'); a.raw(0x12, 0x4C); a.clr_w(1); a.mov_b_r_r(1, 4); a.mov_b_idx_r(2, SHF, 1); a.beq('f2'); a.raw(0xF1, SHF >> 8, SHF & 255, 0x13); a.cmp_b_imm(2, 0xFF); a.beq('f2'); a.clr_w(3); a.mov_b_r_r(3, 2); a.raw(0xF3, REC >> 8, 1, 0x74); a.bne('f2'); a.raw(0xF3, REC >> 8, 0, 0x13); L('f2')
    a.w(1, 0x26, 0); a.b(3, 0x2C, 0)
    for j, (mb, ms, bank, st, n) in enumerate(loops):        # SAM Artificial Wave Synthesis, a free loop: a zero-sum stretch, the chip circles in it by itself. Roland does everything else, we never come back
        a.cmp_w_imm(1, ms & 0xFFFF); a.bne('q%d' % j); a.cmp_b_imm(3, mb << 4 | ms >> 16); a.bne('q%d' % j); e = st + n - 1
        a.mov_b_imm(2, bank); a.sb(0x1E, 5, 2); a.sb(0x1F, 5, 4); a.mov_b_imm(2, st >> 16); a.mov_w_imm(3, st & 0xFFFF); a.sb(5, 5, 2); a.sw(6, 5, 3); a.sb(9, 5, 2); a.sw(0xA, 5, 3)
        a.mov_b_imm(2, e >> 16); a.mov_w_imm(3, e & 0xFFFF); a.sb(0xD, 5, 2); a.sw(0xE, 5, 3); a.raw(0x02, 0x4C); a.pjmp(0, 0x27E6); L('q%d' % j)
    for i, (mb, ms, n, mx, lv) in enumerate(sounds):
        a.cmp_w_imm(1, ms & 0xFFFF); a.bne('n%d' % i); a.cmp_b_imm(3, mb << 4 | ms >> 16); a.bne('n%d' % i); a.w(1, 0x1C, 0)
        for k, (bank, pg, at) in enumerate(lv):
            if k < len(lv) - 1: a.cmp_w_imm(1, SWITCH << k); a.bcc('n%d_%d' % (i, k))
            a.mov_b_imm(3, pg); a.mov_w_imm(2, k << 8 | bank); a.push(2); a.mov_w_imm(1, REC + SZ * mx); a.push(1); a.mov_w_imm(1, at); a.bra16('ours')
            if k < len(lv) - 1: L('n%d_%d' % (i, k))
        L('n%d' % i)
    L('stock'); a.raw(0x02, 0x4C); a.b(1, 0x2C, 0); a.sb(5, 5, 1); a.pjmp(0, 0x27C8)
    L('ours'); a.lvl6(); a.mov_w_imm(6, REC); L('g1'); a.raw(0xE6, 0, 0x16); a.beq('g3'); a.add_w_imm(6, SZ); a.raw(0xDF, 0x76); a.bne('g1')      # a free record, below the limit of this sound
    a.push(1); a.push(2); a.mov_w_abs_r(6, RR); a.add_w_imm(6, SZ); a.raw(0xEF, 4, 0x76); a.bcs('g4'); a.mov_w_imm(6, REC); L('g4'); a.cmp_w_imm(6, REC); a.bcc('g5'); a.mov_w_imm(6, REC); L('g5'); a.mov_w_r_abs(RR, 6)
    a.raw(0x0C, 0x07, 0x00, 0x48); a.raw(0xE6, 0, 0x13); a.clr_w(1); a.b(1, 1, 6); a.sb(0x3E, 5, 1); a.mov_b_imm(2, 0xFF); a.mov_b_r_idx(SHF, 1, 2); a.clr_w(2); a.sw(0x10, 5, 2); a.lvl6(); a.pop(2); a.pop(1)     # the oldest makes room: frozen
    L('g3'); a.raw(0xAF, 0x09)      # drop the limit
    L('g2'); a.sb(1, 6, 4); a.sb(6, 6, 3); a.pop(2); a.push(0); a.raw(0xB7, 0x9D); a.push(2); a.raw(0xA2, 0x10); a.sb(0x10, 6, 2); a.push(1); a.clr_w(1); a.mov_b_r_r(1, 4); a.mov_w_r_r(3, 6); a.mov_b_r_idx(SHF, 1, 3)
    a.w(3, 0x1C, 0); a.sw(0x18, 6, 3); a.pop(1); a.raw(0xE6, 6, 0x8D)                                                                                       # DP = the list's page
    for d in (0xC, 0xE, 0x12, 0x14): a.raw(0xC9, 0x82); a.sw(d, 6, 2)
    a.push(1); a.bsr('t4'); a.raw(0xEE, 2, 0x07, 0, 160); a.si(7, 6, 1); a.mov_b_r_r(2, 6); [a.raw(0xA2, 0x1B) for _ in range(5)]; a.raw(0x04, 0x80, 0x42); a.sb(0x11, 6, 2); a.pop(1); a.pop(2)   # first look 2 sample periods after "on". Laps = its record number: voices that start together come in one after the other
    a.lock(); a.sb(0x1E, 5, 2); a.sb(0x1F, 5, 4); a.raw(0xC9, 0x82); a.raw(0xC9, 0x83); a.sb(5, 5, 2); a.sw(6, 5, 3); a.sb(9, 5, 2); a.sw(0xA, 5, 3); a.sw(0x16, 6, 3); a.sb(0xD, 5, 2); a.raw(0xEE, 0xE, 0x23); a.sw(0xE, 5, 3)
    a.sw(4, 6, 1); a.si(0, 6, 0xFF); a.raw(0xC7, 0x8D); a.pop(0); a.raw(0x02, 0x4C); a.pjmp(0, 0x27E6)
    # ---- Roland has just switched the new voices on: from here the clock runs
    L('on'); a.raw(0xE4, 0, 0x16); a.raw(0xBF, 0x98); a.push(6); a.mov_w_imm(6, REC)
    for v in range(V): a.raw(0xE6, SZ * v, 0x04, 0xFF); a.beq('o1')
    L('o9'); a.pop(6); a.raw(0xCF, 0x88, 0xC7, 0x8C); a.pjmp(0, 0x1C0C)
    L('o1'); a.raw(0x0C, 0x07, 0x00, 0x48); a.raw(0x12, 0x06, 0xB7, 0x9B, 0x04, 0xFE, 0x8B); a.frc(1)                                                         # Roland runs this unmasked: our timer must not cut in between the clock read and the write
    for v in range(V): o = SZ * v; a.raw(0xE6, o, 0x04, 0xFF); a.bne('o2%d' % v); a.w(2, o + 2, 6); a.add_w_r_r(2, 1); a.sw(o + 2, 6, 2); a.si(o, 6, RETRY); L('o2%d' % v)
    a.frc(1); a.add_w_imm(1, 24); a.raw(0x0D, 0xB6, 0x91); a.bset_a8(0xB0, 6); a.raw(0xC7, 0x8B, 0x02, 0x06); a.bra('o9')
    # ---- the timer: whoever is due gets the next place. Written out per record, no loops: this is what costs the CPU.
    # Moving the end is urgent, so everybody due gets that first. The sums for a voice we had to look up come after (their address waits on the stack)
    L('isr'); a.raw(0x12, 0x7F, 0xB7, 0x9B, 0xB7, 0x9C, 0xB7, 0x9D, 0x04, 0xFE, 0x8B, 0x04, 0xA0, 0x8C); a.clr_w(5); a.mov_w_imm(6, REC)
    L('again'); a.bclr_a8(0xB1, 6); a.raw(0xE6, SYN, 0x13); a.raw(0xBF); a._abs(0x07, 'done'); L('pass'); a.frc(4); a.add_w_imm(4, 0x7000)
    def dead(o): a.clr_w(0); a.sw(0x10, 5, 0); a.b(0, o + 1, 6); a.raw(0x04, 0x88, 0x8D); a.mov_b_imm(2, 0xFF); a.mov_b_r_idx(SHF, 0, 2)                         # over: pitch 0, frozen
    def minw(to): a.raw(0xAC, 0x73); a.bpl(to); a.mov_w_r_r(4, 3)
    for v in range(V):
        o = SZ * v; q = lambda t: '%s%d' % (t, v)
        a.raw(0xE6, o, 0x16); a._br16(0x3F, q('next')); a.w(3, o + 2, 6); a.raw(0x0D, 0xB2, 0x73); a._br16(0x3A, q('min'))
        a.b(0, o + 1, 6); a.sb(0x3E, 5, 0); a.w(1, o + 4, 6); a.raw(0xE6, o + 6, 0x8D); a.raw(0xE6, o + 7, 0x0C); a.beq(q('sq')); a.raw(0xEE, o + 8, 0x23)          # counted along: R3 = the next wake
        L(q('go')); a.raw(0xC9, 0x82); a.sb(0xD, 5, 2); a.raw(0xC9, 0x82); a.sw(o + 0x16, 6, 2); a.raw(0xEE, o + 0xE, 0x22); a.sw(0xE, 5, 2)                        # it has jumped: move the end
        L(q('rd')); a.raw(0xD9, 0x82); a.bmi(q('spec')); a.sb(9, 5, 2); a.w(2, 2, 1); a.sw(0xA, 5, 2); a.sw(o + 4, 6, 1); a.sw(o + 2, 6, 3); a.bra16(q('min'))        # and where to go after that
        L(q('spec')); a.raw(0xAA, 0x08); a.beq(q('fin')); a.w(1, 2, 1); a.bra(q('rd'))                                                                              # 8000 = go on at ...
        L(q('fin')); a.raw(0xE6, o, 0x13); L(q('dead')); dead(o); a.bra16(q('next'))
        L(q('sq')); a.raw(0xE6, o + 0x11, 0x16); a.bne(q('sync')); a.raw(0xE6, SYN, 0x16); a.beq(q('sync')); a.si(o + 7, 6, 1); a.raw(0xEE, o + 8, 0x23); a.bra16(q('go'))   # somebody has looked already in this round: count this one along once more, look next time
        L(q('sync')); a.raw(0xE6, o + 0x11, 0xF6); a._br16(0x36, q('fin')); a.si(SYN, 6, 1); a.raw(0xE5, 5, 0x16); a.raw(0x00); a.w(0, 0x3A, 5); a.frc(2); a.push(2)                                                                       # look where it is. On the stack: the time
        a.mov_w_r_r(2, 0); a.raw(0xEE, o + 0x16, 0x32); a.raw(0xEE, o + 0xC, 0x72); a.bcs(q('wait'))                                                               # still in its piece: we are early
        a.raw(0xE9, 2, 0x30); a.raw(0xEE, o + 0xC, 0x70); a._br16(0x34, q('not'))
        a.raw(0xC9, 0x82); a.sb(0xD, 5, 2); a.raw(0xC9, 0x82); a.sw(o + 0x16, 6, 2); a.raw(0xEE, o + 0xE, 0x22); a.sw(0xE, 5, 2)                                    # in the next one: move the end and the next place now,
        L(q('rs')); a.raw(0xD9, 0x82); a.bmi(q('specs')); a.sb(9, 5, 2); a.w(2, 2, 1); a.sw(0xA, 5, 2); a.sw(o + 4, 6, 1)                                           # the sums for the next wake later
        a.si(o, 6, 0x80); a.push(0); a.raw(0xBF); a._abs(0x07, q('late')); a.bra16(q('next'))                                                                       # 80 = waits for its sums: not due
        L(q('specs')); a.raw(0xAA, 0x08); a.beq(q('fins')); a.w(1, 2, 1); a.bra(q('rs'))
        L(q('fins')); a.raw(0xAF, 0x09); a.bra16(q('fin'))
        L(q('wait')); a.raw(0xE6, o + 0x11, 0x16); a.bmi(q('lead')); a.raw(0xE6, o, 0x0C); a.beq(q('gone'))
        a.mov_w_r_r(0, 2); a.w(2, o + 0xC, 6); a.raw(0xA8, 0x32); a.raw(0xEE, o + 0xA, 0xAA); a.raw(0xCF, 0x23); a.add_w_imm(3, GUARD); a.si(o + 7, 6, 1); a.sw(o + 2, 6, 3); a.bra16(q('min'))
        L(q('gone')); a.raw(0xAF, 0x09); a.bra16(q('dead'))                                                                                                       # stands still: Roland has stopped it
        L(q('lead')); a.mov_w_r_r(0, 2); a.w(2, o + 0xC, 6); a.raw(0xA8, 0x32); a.raw(0xEE, o + 0xA, 0xAA); a.raw(0xCF, 0x23); a.add_w_imm(3, LEAD); a.si(o + 7, 6, 1); a.si(o, 6, RETRY)   # in its lead-in: R3 = just after the next lap starts
        a.raw(0xE6, o + 0x11, 0x04, 0x80); a.bne(q('lap')); a.raw(0xA8, 0x09); a.raw(0xEE, o + 0xE, 0x70); a._br(0x22, q('lap2'))                                    # laps done and at least 2 samples before the lap ends:
        a.raw(0xD9, 0x82); a.sb(9, 5, 2); a.w(2, 2, 1); a.sw(0xA, 5, 2); a.si(o + 0x11, 6, 1); a.add_w_imm(3, GUARD - LEAD); a.sw(o + 2, 6, 3); a.bra16(q('min'))       # out it goes at the end of this lap
        L(q('lap')); a.raw(0xE6, o + 0x11, 0x0C); L(q('lap2')); a.sw(o + 2, 6, 3); a.bra16(q('min'))
        L(q('not')); a.pop(3); a.raw(0xE6, o, 0x0C); a._br16(0x37, q('dead')); a.raw(0xE6, o + 0x11, 0x16); a.bmi(q('soon'))
        a.raw(0xE9, 2, 0x20); a.add_w_imm(0, CATCH); a.b(2, 0x39, 5); a.sb(0xD, 5, 2); a.sw(0xE, 5, 0)                                                          # neither: it ran past. A new end just ahead of it,
        a.raw(0xEE, o + 0xE, 0x30); a.sw(o + 0x16, 6, 0); a.add_w_imm(1, 4); a.si(o + 7, 6, 1); a.si(o + 0x11, 6, 1); a.raw(0xEE, o + 0xA, 0x23); a.raw(0xEE, o + 0xA, 0x23); a.bra16(q('rd'))   # from there on to the piece after: a click, not a dead note
        L(q('soon')); a.si(o + 7, 6, 1); a.add_w_imm(3, 80); a.sw(o + 2, 6, 3)                                                                                     # not started yet: look again one sample period later
        L(q('min')); minw(q('next'))
        L(q('next'))
    L('disp'); a.pop(0); a.raw(0x11, 0xD0)
    for v in range(V):
        o = SZ * v; q = lambda t: '%s%d' % (t, v)
        # R3 = the time we read its place + (N - pos) samples + GUARD: surely after the next jump. If the old wake times still count, the earlier one
        L(q('late')); a.pop(0); a.w(2, o + 0xC, 6); a.raw(0xA8, 0x32); a.raw(0xEE, o + 0xA, 0xAA); a.raw(0xCF, 0x23); a.add_w_imm(3, GUARD)
        a.w(2, o + 2, 6); a.raw(0xE6, o + 0x11, 0x16); a.bne(q('fresh')); a.raw(0xEE, o + 8, 0x22); a.add_w_imm(2, 2 * SYNC); a.mov_w_r_r(0, 2); a.raw(0xAB, 0x30); a.bpl(q('kept')); a.mov_w_r_r(3, 2); a.bra(q('kept'))
        L(q('fresh')); a.raw(0xE6, o + 0x11, 0x13)
        L(q('kept')); a.si(o, 6, RETRY); a.si(o + 7, 6, SYNC); a.sw(o + 2, 6, 3); a.bra16('pass')                                                                  # somebody may be due by now: look before the next sums
    L('done'); a.raw(0x0D, 0xB6, 0x94); a.raw(0x0D, 0xB2, 0x34); a.cmp_w_imm(4, 0x6800); a.bcc('odd'); a.cmp_w_imm(4, 3); a._br16(0x35, 'again')
    L('out'); a.raw(0xC7, 0x8D, 0xC7, 0x8C, 0xC7, 0x8B, 0x02, 0x7F, 0x0A)
    L('odd'); a.raw(0xAC, 0x16); a._br16(0x3B, 'again'); a.bclr_a8(0xB0, 6); a.bra('out')                                                                        # overdue, or nobody left
    return a
VFREE = open('dumps/mdc1_ic10_be.bin', 'rb').read()[0x4A7A:0x4A99]                                    # Roland's 0:4A7A, from your own ROM: 17 bytes up to its RTS, then the loop
def pack(P, loop, at, quiet=None, n=6):
    """the list as bytes for address `at`. loop: back to piece `loop`. Otherwise it ends in `quiet`, a place with zero steps"""
    P = [int(p) for p in P]; W2 = lambda *w: b''.join((x & 0xFFFF).to_bytes(2, 'big') for x in w)
    return W2(n, n - 1, K1 * n >> 16, K1 * n) + b''.join(W2(p >> 16, p) for p in P + ([quiet] if loop is None else [])) + (W2(0xFFFF, 0) if loop is None else W2(0x8000, at + HEAD + 4 * loop))
def chipfree(rom, at):
    """True if the stretch of code after ORC #0700 at `at` surely does not touch the sound chip"""
    import re; d = h8500.Dis(rom, at >> 16); pc = (at & 0xFFFF) + 4
    if b'\x04\xA0\x8D' in rom[at - 48:at] or b'\x04\xA0\x8C' in rom[at - 24:at]: return False
    for _ in range(80):
        try: t, n = d.dis(pc)
        except Exception: return False
        if re.search(r'JSR|BSR|JMP|TRAPA|RTE|@H\'00[0-3][0-9A-F]:16|@\(H\'00[0-3][0-9A-F], |H\'A0, [ED]P|\.DATA|LDC\.W', t) or re.search(r'\((H\'\w+|\d+|-\S+), R[45]\)|@R[45]|@-R[45]', t): return False
        if t.startswith('ANDC.W') and 'SR' in t: return True
        if t.startswith(('RTS', 'PRTS', 'BRA')): return False
        pc += n
    return False
LONG = (0x940, 0x7DD, 0x5FB, 0x54C, 0x4A1, 0x488, 0x3D4, 0x460)      # read by hand and watched in the emulator: panel scan, MIDI in, the task switcher. None touches the chip
def build(sounds, lists, masks=True, verbose=True, loops=()):
    """sounds: see engine(), lists {page<<16|addr: bytes}, loops [(marker bank, marker start, bank, loop start, length)] = SAM Artificial Wave Synthesis free loops (docs/SAM_WAVETABLE.md)"""
    img = bytearray(open('build/mdc1_backend_be.bin', 'rb').read()); org = bytes(open('dumps/mdc1_ic10_be.bin', 'rb').read()); a = engine(sounds, loops=loops); code = a.assemble()
    def put(at, b, old=None):
        if old is not None: assert bytes(img[at:at + len(old)]) == old, '%05X %s' % (at, bytes(img[at:at + len(old)]).hex())
        else: assert all(x == 0xFF for x in img[at:at + len(b)]), 'not free %05X' % at
        img[at:at + len(b)] = b
    put(PAGE << 16 | ORG, code); H = lambda s: bytes.fromhex(s); T = lambda k: bytes([PAGE]) + a.labels[k].to_bytes(2, 'big')
    put(0x299, b'\x03' + T('init2'), H('03044000')); put(0x27C2, b'\x13' + T('start') + b'\0\0', H('e02c81e50591')); put(0xB8, b'\0' + T('isr'), H('000001f4'))
    put(0x201E, H('05b00600'), H('05b00620')); put(0x2022, H('05b10600'), H('05b10601')); put(0x2030, H('040741'), H('04f051'))        # counter free, its interrupts at 7
    put(0x1C07, b'\x13' + T('on') + b'\0', H('e40016c78c'))
    put(0x281E, b'\x13' + T('pit1') + b'\0\0\0\0', H('e81c81ed10912022')); put(0x542D, b'\x13' + T('pit2') + b'\0', H('ed1091c78c')); put(0x2A5F, b'\x13' + T('pit3') + b'\0\0', H('ed109204008c'))
    put(0x2A77, H('04fe8b05a1d6'), H('04fe8b05b1d5')); put(0xA8, H('00002a67'), H('000001f4'))                                                              # Roland's 1 ms tick: now FRT1 compare B
    put(0x2839, H('04fe8b05a0c6') + b'\0' * 7, H('04ff8b620104f052040642' + '7201')); put(0x2A25, H('04fe8b05a0d6') + b'\0' * 4, H('04ff8b610104f0517101'))     # its on / off
    put(0x4A7A, b'\x13' + T('vfree'), VFREE[:4]); import hashlib; assert hashlib.md5(VFREE).hexdigest() == '9f4e29de4254727cd815994c096f19ae', 'not the ROM version this was made for'
    n = k = 0
    if masks:
        i = -1
        while (i := org.find(b'\x0c\x07\x00\x48', i + 1)) >= 0:
            if i in LONG or chipfree(org, i): img[i + 1] = 6; n += 1
            else: k += 1
    put(0x211, H('05020666'), H('05020667')); put(0x215, H('05030660'), H('05030670'))        # MIDI from 7 to 6: only our timer is on top
    for at, b in lists.items(): put(at, b)
    if verbose: print('engine %d bytes, masks lowered %d, kept %d' % (len(code), n, k))
    return bytes(img), a
if __name__ == '__main__':
    img, a = build([(4, 0x3D040, 6, 2, [(8, 5, 0), (8, 5, 0x800)])], {}); d = h8500.Dis(img, PAGE); pc = ORG
    while pc < ORG + a.size:
        for k, v in a.labels.items():
            if v == pc: print(k + ':')
        t, n = d.dis(pc); print('  %04X %s' % (pc, t)); pc += n
