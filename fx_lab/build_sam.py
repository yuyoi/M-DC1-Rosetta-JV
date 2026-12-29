"""SAM Artificial Wave Synthesis as a WAVE OF A NORMAL PATCH (ROM build, emulator only so far).
A voice that Roland starts on a MARKER wave walks a table of free loops instead. Roland keeps doing pitch (key, bend, LFO), filter, envelopes, effects.
We add: per row a pitch factor on top of Roland's pitch, and a level through the pan register. A 1 ms tick (FRT2 compare B, only while such a voice lives) does the walking.
record (16 bytes per voice at REC): 0 state (0 not ours, 1 settled, 2 new loop asked, 3 seen there once) | 1 table page | 2 next row | 4 ms | 6 pitch factor (8000 = 1) | 8 Roland's pitch | A pan L, R | C end of the loop it is in, low word | E the same, high digit
row (14 bytes): ms | start high (FF = same loop, FE = end) | end high | start low | end low | pitch factor | level, flag | filter target, damping (+80h high-pass; 00 80 = none)"""
import sys, os; sys.path[:0] = ['tools', 'fx_lab']
import h8asm
BASEIMG = os.environ.get('BASEIMG', 'build/mdc1_backend_be.bin')          # the ROM the engine goes on top of. make_r5 sets the backend v3 image
DIAG = int(os.environ.get('DIAG', 0)); DRAW = 0xF8EA; IRQI, IRQR = 0xF8EC, 0xFA40; DOV, DPH, TRI, CNTL, CNTB, RING, HOV, HPH = 0xF8E0, 0xF8E2, 0xF8E4, 0xF8E6, 0xF8E8, 0xF900, 0xFA00, 0xFA20          # DIAG=1 : the piece handler keeps notes for the real unit (a build for RAM, see ram_engine): per piece how many bytes the voice was too far (HOV: 16 words, index = bytes + 4), where in the sample the stop fell (HPH: 8 words, eighths of a sample), the last 128 pieces (RING: bytes too far, phase high byte), CNTL = late pieces walked by the chip, CNTB = late pieces cut. Costs no time between the stop and the pitch (it takes the place of NOPs), 16 instructions after it
SYNC = int(os.environ.get('SYNC', 0)); PJDL = int(os.environ.get('PJDL', 10)); SYWL = int(os.environ.get('SYWL', 6)); SYGAP = int(os.environ.get('SYGAP', 3)); CNTA, VLOG, VLI = 0xF8EE, 0xFA40, 0xF8EC          # SYNC=1 (2026-12-25, measured on the real chip with fx_lab/live_chip_timing.py): the chip itself rewrites a running voice's address, exponent, running sum and phase once per sample, and a CPU write that lands there is LOST (address / sum: counts 4-11 weakly and 27-31 strongly after the voice is seen to step, phase: 28-31; a count = about 1 us, a sample = 33). So the piece handler waits until it SEES the voice step onto the end of its piece, then writes address, exponent, sum and phase in the safe stretch (PJDL NOPs after the look) and never stops the voice: no standing sample, no pitch writes
PAGE, ORG, REC, LIST, NL, GMS, SCR, DIV, RAMEND, NV = 4, 0x5000, 0xE000, 0xE1C0, 0xE1F8, 0xE1FA, 0xE1FC, 0xE1FE, 0xE280, 28; LOST, WAIT, TOUT, LOOKW, LAG, TAILW, TAILK, TAILPI = 0xE1FF, 12, 150, 50, 24, 400, 1, 0x4800; PRM, DESC, STUB, SENDS, FROW, TABRAM, ROWN = 0xE200, 0xE220, 0xE240, 0xE280, 0xE2C0, 0xE340, 14; FONP = PRM + 0x14; UPPIP = PRM + 0x16; UPPI = 0; DJSH = int(__import__('os').environ.get('DJSH', 12)); DJK = 1; DJKP = PRM + 0x1A; PJK = int(__import__('os').environ.get('PJK', 2)); PJCAP = int(__import__('os').environ.get('PJCAP', 10)); PJCAPN = int(__import__('os').environ.get('PJCAPN', 4)); IPRX = int(__import__('os').environ.get('IPRX', 7)); PJKP = PRM + 0x1C; PJPH = int(__import__('os').environ.get('PJPH', '0x200'), 0); PJPHP = PRM + 0x1E; PJPAD = int(__import__('os').environ.get('PJPAD', 11)); PJPADL = int(__import__('os').environ.get('PJPADL', 1)); PJNP = int(__import__('os').environ.get('PJNP', 2)); NPP = PRM + 0x1E; PJW2 = int(__import__('os').environ.get('PJW2', 43)); DIRP = PRM + 0x18; DIRECT = int(__import__('os').environ.get('DIRECT', 1));          # DIRECT: a step = the chip's signal at the old loop's LAST byte, then one visit that writes the voice's live address, exponent and running sum (label dj). 0 = the old way (zero-sum end stretch, wait for the jump)          # FROW: 4 bytes per voice = the filter of the row it is in (target byte, damping + 80h for high-pass) and where Roland's record of the voice is. ROWN: bytes a row. FONP: 0 = rows do not touch the filter
_ = 0;          # SENDS: Roland's reverb and chorus feed per voice (2 bytes each), scaled by the row's level like the pan values
_ = 0; HOOKS = ('start', 'isr', 'irq'); WAITP, LOOKP, TOUTP, TICKP, LAGP, TAILP, TAILKP, TAILPIP = PRM, PRM + 2, PRM + 4, PRM + 6, PRM + 12, PRM + 14, PRM + 16, PRM + 18; HI, LS, CC, CS, NE, EQ, MI = 2, 3, 4, 5, 6, 7, 0xB
# LIST: the records of the voices that walk a table right now, NL = its end. GMS: milliseconds since power-on. The tick only goes through LIST: a voice that waits for its next row costs 9 instructions a tick.
# record: 0 state (0 not ours, 1 settled, 2 new loop asked, 3 seen there once) | 1 table page | 2 next row | 4 when it is due (GMS) | 6 pitch factor (8000 = 1) | 8 Roland's pitch | A pan L, R | C end of the loop it is in, low word | E the same, high digit
# state 5 = step by the TAIL way (row flag 2, steps down, no looks): the loop address is put K bytes before the end of the loop the voice is in (K = TAILK + 4 x pitch, so the voice needs 4-8 samples from there to the end at any key; with under 3 the handler comes too late in the chip model and the voice plays the last bytes twice) and the chip is armed.
#   When the chip says the voice is there, the handler writes the real loop address. Then the new end must wait until the voice has jumped: a low voice (Roland's pitch under TAILPI) -> state 6, the tick writes it 1-2 ms later; a high voice -> the handler waits TAILW counts and writes it.
#   +4 of the record is always the time of the row; +F = the tick (low byte) from which a state 6 voice gets its end.
# state 4 = the chip was told to say when the voice lands in the new loop (only for a loop that lies ABOVE the old one): +4 = give up at this time, +C = the real due time. LOST = how often that signal never came (the voice is silenced then).
# WAIT: counts between the loop-address write and the re-arm write (real chip: straight after, the re-arm is sometimes lost; 2..36 counts gave 136 of 136). TOUT: ms to wait for the signal. LOOKW: counts between asking where a voice is and reading it (real chip).
# row: ms since the row before | start high (FF = same loop, FE = end) | end high | start low | end low | pitch factor | level, 1 if the new loop lies above the old one (the chip's signal can be used)
class A(h8asm.Asm):
    def w(s, r, d, n): s.raw(0xE8 + n, d, 0x80 + r)
    def b(s, r, d, n): s.raw(0xE0 + n, d, 0x80 + r)
    def sw(s, d, n, r): s.raw(0xE8 + n, d, 0x90 + r)
    def sb(s, d, n, r): s.raw(0xE0 + n, d, 0x90 + r)
    def si(s, d, n, v): s.raw(0xE0 + n, d, 0x06, v)
    def j(s, cc, l): s._br16(0x30 + cc, l)
    def bsr(s, l): s._br16(0x1E, l)
    def rec(s): s.clr_w(6); s.mov_b_r_r(6, 4); [s.shll_w(6) for _ in range(4)]; s.add_w_imm(6, REC)          # R6 = the record of voice R4
def sy_poll(a, tag, dead):
    """wait until the voice stands on or past the end of its piece (low byte at REC+5; R6 -> the record, R5 = 0, EP = chip, voice selected, REC+E = 0). R3 (byte) = where it stands.
    Short loop on the low byte only (the shorter the loop, the sharper the moment is known): 7 instructions a look. Gives up after 256 looks (-> dead)"""
    a.label('pw' + tag); a.raw(0xE6, 0xE, 0x08); a.j(EQ, dead); a.tst_b_d8(5, 5); a.raw(0x00); a.b(3, 0x3B, 5); a.raw(0xE6, 5, 0x73); a._br(0x2B, 'pw' + tag)
def sy_jump(a, pad, diag, mut=False):
    """right after sy_poll saw the step: R0 = address high digit, R2 = address low word, R1 = sum high digit << 8 | exponent + bank, stack = sum low word, R4 (byte) = 20h + voice.
    Wait PJDL counts, read the phase, then SEVEN writes in a row: address (2), exponent + key (1 word), sum (2 + a pop), phase (also arms the signal). Measured on the real chip: fx_lab/live_chip_timing.py MODE=sync"""
    a.raw(0xE6, 5, 0x33); a.raw(0x15, DOV >> 8, DOV & 255, 0x93)          # bytes past the end of the piece (0 = on it): a note for DIAG, written in every build so the timing is the same in all of them
    a.raw(0xA1, 0x10); a.mov_b_r_r(3, 4); a.mov_b_r_r(4, 1); a.mov_b_r_r(1, 3)          # R1 = exponent + bank << 8 | key byte (one word for 1E / 1F), R4 = sum high digit
    a.mov_w_imm(3, max(1, pad)); a.label('sydl'); a.dec_w(3); a.bne('sydl')          # the wait: PJDL counts (about 1 us each; a NOP is too short to be of use)
    a.tst_b_d8(0x30, 5); a.raw(0x00); a.raw(0x00); a.w(3, 0x3A, 5); (a.raw(0x0C, 0x10, 0x00, 0x63) if mut else a.and_w_imm(3, 0x3FFF))          # mut: the timing test writes the phase back CHANGED (same instruction length), so a lost write shows
    gap = lambda: [a.raw(0x00) for _ in range(SYGAP)]          # the real chip takes a written word over a moment later; a next write that comes at once can put ITS high byte into the word before (seen 12-25: the address got the exponent byte). So: SYGAP NOPs after a word
    a.sb(5, 5, 0); a.sw(6, 5, 2); gap(); a.sw(0x1E, 5, 1); gap(); a.sb(0x25, 5, 4); a.pop(1); a.sw(0x26, 5, 1); gap(); a.sw(0x30, 5, 3)
def defaults(sounds, tick=1, labels=None):
    """the 64 bytes the start-up copies to RAM at PRM: they can be changed in the running unit (POKE), no burn. Words WAIT, LOOKW, TOUT, byte tick; +8 three hook switches; words +C LAG, +E TAILW, +10 TAILK, +12 TAILPI; from +20 two 16-byte cards (one per sound):
    bank | first loop start high | start low (2) | end high | table page | end low (2) | table address (2) | ms of the first row (2) | marker: bank * 16 + start high digit (FF = card not used), 0, start low (2) = the sample of Roland's that stands for this sound in a patch. A table loaded into RAM (from TABRAM, page 88) is used by writing its card."""
    b = bytearray(0x80); b[0:7] = bytes([WAIT >> 8, WAIT & 255, LOOKW >> 8, LOOKW & 255, TOUT >> 8, TOUT & 255, tick]); b[12:16] = bytes([LAG >> 8, LAG & 255, TAILW >> 8, TAILW & 255])          # LAG: ms a voice may be behind its timetable (slow laps at low keys: the timetable then slips). TAILW: counts the tail way waits before the new end (high voices). TAILK: bytes before the end, on top of the pitch part. TAILPI: Roland's pitch below which the tick writes the end 1-2 ms later instead (low voices)
    b[16:20] = bytes([TAILK >> 8, TAILK & 255, TAILPI >> 8, TAILPI & 255]); b[0x14] = 1; b[0x16:0x18] = bytes([UPPI >> 8, UPPI & 255]); b[0x18] = DIRECT; b[0x1A:0x1C] = bytes([DJK >> 8, DJK & 255]); b[0x1C:0x20] = bytes([PJK >> 8, PJK & 255, 0, 0]); b[0x2C] = b[0x3C] = 0xFF
    for i, (mb, ms, bank, a0, L0, pg, at, t0) in enumerate(sounds): e0 = a0 + L0 - 1; b[32 + 16 * i:48 + 16 * i] = bytes([bank, a0 >> 16, a0 >> 8 & 255, a0 & 255, e0 >> 16, pg, e0 >> 8 & 255, e0 & 255, at >> 8, at & 255, t0 >> 8, t0 & 255, mb << 4 | ms >> 16, 0, ms >> 8 & 255, ms & 255])
    for k, name in enumerate(HOOKS):          # +40: a little jump per hook, run FROM RAM: 'if the byte at PRM+8+k is 0 go to the ROM routine, else to the address in the second jump'. So a fixed routine can be loaded into RAM (from TABRAM) and switched in with one POKE, no burn.
        at = labels[name] if labels else 0; f = PRM + 8 + k; b[0x40 + 16 * k:0x4E + 16 * k] = bytes([0x15, f >> 8, f & 255, 0x16, 0x26, 0x04, 0x13, PAGE, at >> 8, at & 255, 0x13, PAGE, at >> 8, at & 255])
    return bytes(b)
def engine(sounds, tick=1):
    """sounds: [(marker bank, marker start, bank, first loop start, its length, table page, table address, ms of the first row)]. tick: walk every so many ms"""
    a = A(PAGE, ORG); L = a.label; BRBACK = lambda: a.raw(0xC7, 0x8B)
    def prio(r): a.raw(0x04, 0xFF, 0x8B); a.raw(0x60 + r, 0x01); a.raw(0x04, 0xF0, 0x50 + r); a.raw(0x04, 0x06, 0x40 + r); a.raw(0x70 + r, 0x01)          # the 1 ms timer's interrupt level = 6, the way Roland sets it
    assert len(sounds) <= 2; a.raw(*bytes(0x80))          # at ORG: room for defaults(), which the start-up copies to RAM at PRM
    L('init2'); a.push(0); a.push(1); a.push(4); a.raw(0xB7, 0x9D, 0xB7, 0x9C, 0x04, 0x88, 0x8D, 0x04, PAGE, 0x8C)                                              # this early the data page is not the RAM yet: set it for our own writes, put it back after
    a.mov_w_imm(1, REC); a.clr_w(0); L('i1'); a.mov_b_r_ind(1, 0, inc=True); a.cmp_w_imm(1, PRM); a.bcs('i1'); a.mov_w_imm(4, ORG); L('i2'); a.raw(0xC4, 0x80); a.mov_b_r_ind(1, 0, inc=True); a.cmp_w_imm(1, RAMEND); a.bcs('i2')
    a.mov_w_imm(1, LIST); a.mov_w_r_abs(NL, 1); a.mov_b_imm_abs(DIV, 1); a.raw(0xC7, 0x8C, 0xC7, 0x8D)
    a.raw(0xB7, 0x9B); prio(0); a.raw(0x04, 0xFE, 0x8B); a.raw(0x0D, 0xB6, 0x07, 0x04, 0xE2); BRBACK(); a.pop(4); a.pop(1); a.pop(0); a.pjmp(PAGE, 0x4000)                      # compare B in the middle of every 1 ms round
    L('ron'); prio(2); a.raw(0x04, 0xFE, 0x8B); a.bset_a8(0xB0, 5); a.raw(0x11, 0x19)                                                                          # Roland switches its own 1 ms tick on: level + its enable bit
    # ---- Roland writes a pitch (Rr) for voice R4: ours get it times the row's factor
    def pitch(r, k):
        a.raw(0x12, 0x4C); a.rec(); a.raw(0xE6, 0, 0x16); a.beq(k + 'p'); a.raw(0xE6, 0, 0x04, 8); a.beq(k + '8'); a.sw(8, 6, r)
        if r != 2: a.mov_w_r_r(2, r)
        a.raw(0xEE, 6, 0xAA); a.shll_w(2); a.sw(0x10, 5, 2); a.raw(0x02, 0x4C); a.j(0, k + 'x'); L(k + '8')          # state 8 (pieces): +8 holds the pitch the CHIP gets (Roland's x factor, corrected for the one sample every jump stands still), the handler writes it back after every jump
        if r != 2: a.mov_w_r_r(2, r)
        a.raw(0xEE, 6, 0xAA); a.shll_w(2); a.bsr('pcorr'); a.sw(8, 6, 2); a.sw(0x10, 5, 2); a.raw(0x02, 0x4C); a.j(0, k + 'x'); L(k + 'p'); a.raw(0x02, 0x4C); a.sw(0x10, 5, r); L(k + 'x')
    L('pit1'); a.w(1, 0x1C, 0); pitch(1, 'pa'); a.pjmp(0, 0x2848)
    L('pit2'); pitch(1, 'pb'); a.raw(0xC7, 0x8C); a.pjmp(0, 0x5432)
    L('pit3'); pitch(2, 'pc'); a.ldc_ep(0); a.pjmp(0, 0x2A65)
    # ---- a voice starts: R0 = Roland's record, R4 = voice, R5 = 0, EP = the chip, everything masked
    L('start'); a.raw(0x12, 0x4C); a.rec(); a.raw(0xE6, 0, 0x04, 8); a.bne('st0'); a.raw(0x15, NPP >> 8, NPP & 255, 0x09); a.raw(0xE6, 0, 0x13); L('st0'); a.w(1, 0x26, 0); a.b(3, 0x2C, 0)          # state 8 (plays pieces) is NOT in the tick's list: as good as 'not ours' when the voice starts again
    for i in range(2):          # the two cards in RAM say which of Roland's samples stand for a SAM sound
        q = 'q%d' % i; D = DESC + 16 * i; a.raw(0x1D, (D + 14) >> 8, (D + 14) & 255, 0x71); a.j(NE, q); a.raw(0x15, (D + 12) >> 8, (D + 12) & 255, 0x73); a.j(NE, q)
        a.raw(0xE6, 0, 0x16); a.bne(q + 'h'); a.mov_w_abs_r(1, NL); a.raw(0xD9, 0x96); a.raw(0xA9, 0x09); a.mov_w_r_abs(NL, 1); L(q + 'h')                               # not in the list yet: add its record
        a.si(0, 6, 1); a.mov_b_abs_r(2, D + 5); a.sb(1, 6, 2); a.mov_w_abs_r(2, D + 8); a.sw(2, 6, 2); a.mov_w_abs_r(2, GMS); a.mov_w_abs_r(3, D + 10); a.add_w_r_r(2, 3); a.sw(4, 6, 2); a.mov_w_imm(2, 0x8000); a.sw(6, 6, 2); a.w(2, 0x1C, 0); a.sw(8, 6, 2); a.w(2, 0x24, 0); a.sw(0xA, 6, 2); a.w(2, 0x22, 0); a.mov_w_r_r(3, 6); a.sub_w_imm(3, REC); [a.raw(0xAB, 0x1B) for _ in range(3)]; a.add_w_imm(3, SENDS); a.sw(0, 3, 2); a.sub_w_imm(3, SENDS); a.shll_w(3); a.add_w_imm(3, FROW); a.mov_w_imm(2, 0x0080); a.sw(0, 3, 2); a.sw(2, 3, 0)          # Roland's pan pair and its reverb / chorus feed; the filter entry: 'Roland's own filter' until the first row, and where Roland's record is
        a.mov_b_abs_r(2, D); a.sb(0x1E, 5, 2); a.sb(0x1F, 5, 4); a.sb(0xF, 6, 2); a.mov_b_abs_r(2, D + 1); a.mov_w_abs_r(3, D + 2); a.sb(5, 5, 2); a.sw(6, 5, 3); a.sb(9, 5, 2); a.sw(0xA, 5, 3)
        a.mov_b_abs_r(2, D + 4); a.mov_w_abs_r(3, D + 6); a.sb(0xE, 6, 2); a.sw(0xC, 6, 3); a.sb(0xD, 5, 2); a.sw(0xE, 5, 3); a.clr_w(2); a.sw(0x30, 5, 2); a.raw(0xE0, 0x21, 0xC0)          # 'already asked' off; bit 0 of Roland's +21 = this voice may signal (Roland copies it to register 1C)
        a.raw(0xB7, 0x9B); prio(2); a.raw(0x04, 0xFE, 0x8B); a.bset_a8(0xB0, 6); BRBACK(); a.raw(0x02, 0x4C); a.pjmp(0, 0x27E6); L(q)
    a.raw(0xE6, 0, 0x16); a.beq('s9'); a.raw(0xE6, 0, 0x13); a.mov_w_imm(1, LIST); L('s1'); a.raw(0xC9, 0x83); a.raw(0xAE, 0x73); a.bne('s1'); a.raw(0xA9, 0x0D)       # a voice of ours starts on a normal wave: out of the list
    a.mov_w_abs_r(3, NL); a.raw(0xAB, 0x0D); a.mov_w_r_abs(NL, 3); a.raw(0xDB, 0x83); a.raw(0xD9, 0x93)
    L('s9'); a.raw(0x02, 0x4C); a.b(1, 0x2C, 0); a.sb(5, 5, 1); a.pjmp(0, 0x27C8)
    # ---- the 1 ms tick
    L('isr'); a.raw(0x0C, 0x07, 0x00, 0x48, 0xB7, 0x9C, 0x04, 0x88, 0x8D); a.raw(0xB7, 0x9B, 0x04, 0xFE, 0x8B, 0x05, 0xB1, 0xD6, 0xC7, 0x8B); a.raw(0x1D, GMS >> 8, GMS & 255, 0x08)
    a.dec_b_abs(DIV); a.beq('go'); a.raw(0xC7, 0x8C, 0xCF, 0x88, 0x11, 0x19); L('go'); a.raw(0x12, 0x7F); a.mov_b_abs_r(0, TICKP); a.mov_b_r_abs(DIV, 0); a.mov_w_abs_r(2, GMS); a.mov_w_imm(3, LIST)          # walk the list every TICKP ms
    L('lp'); a.raw(0x1D, NL >> 8, NL & 255, 0x73); a.j(CC, 'done'); a.raw(0xCB, 0x86); a.b(0, 0, 6); a.cmp_b_imm(0, 2); a.j(CC, 'busy'); a.mov_w_r_r(1, 2); a.raw(0xEE, 4, 0x31); a._br(0x2B, 'lp')   # the common case: its next row is not due
    def row(): a.b(1, 1, 6); a.raw(0xA1, 0x8C); a.w(5, 2, 6)                    # R5 -> the row, EP = its page
    def chip(): a.ldc_ep(0xA0); a.clr_w(5); a.sb(0x3E, 5, 4)
    def who(): a.push(3); a.push(2); a.mov_w_r_r(4, 6); a.sub_w_imm(4, REC); [a.raw(0xAC, 0x1B) for _ in range(4)]          # R4 = its voice number
    who(); a.raw(0x1D, LAGP >> 8, LAGP & 255, 0x71); a.bcs('lagok'); a.mov_w_abs_r(0, GMS); a.raw(0x1D, LAGP >> 8, LAGP & 255, 0x30); a.sw(4, 6, 0); L('lagok')          # more than LAG ms behind: the timetable slips
    row(); a.b(1, 2, 5); a.cmp_b_imm(1, 0xFE); a.j(EQ, 'fin'); a.cmp_b_imm(1, 0xFD); a.j(EQ, 'pst'); a.cmp_b_imm(1, 0xFF); a.bne('nl'); a.bsr('apply'); a.j(0, 'back')
    L('nl'); a.b(3, 11, 5); a.mov_b_r_r(0, 3); a.and_b_imm(0, 3); a.cmp_b_imm(0, 2); a.bcc('tail'); a.cmp_b_imm(3, 4); a.bcs('nup'); a.w(0, 8, 6); a.raw(0x1D, UPPIP >> 8, UPPIP & 255, 0x70); a.bcc('tail')          # a step UP into a short loop (the row has a K): a voice at UPPI or higher goes the tail way, the handler then writes the new end itself (the landing signal would come too late for a fast voice)
    L('nup'); a.w(2, 4, 5); chip(); a.sb(9, 5, 1); a.sw(0xA, 5, 2)                                             # new loop address, high part first
    a.and_b_imm(3, 3); a.j(NE, 'arm'); a.si(0, 6, 2); a.j(0, 'back')                                                                                                    # flag 0: look for the jump every tick
    L('tail'); a.tst_b_abs(DIRP); a.j(NE, 'tdj'); a.and_w_imm(3, 0x00FC); a.beq('tk0'); a.raw(0xAB, 0x1B); a.raw(0xAB, 0x1B); a.dec_w(3); L('tkw'); chip(); a.b(1, 0xE, 6); a.w(2, 0xC, 6); a.raw(0xAB, 0x32); a.sb(9, 5, 1); a.sw(0xA, 5, 2); a.mov_b_imm(3, 5); a.j(0, 'armx')          # the row says K (flag byte >> 2): the last K + 1 bytes of the loop the voice is in SUM TO ZERO, so a voice that plays them twice (handler late) keeps its running sum. No look, no sum.
    L('tk0'); a.w(2, 8, 6); a.raw(0xEE, 6, 0xAA); [a.raw(0xAA, 0x1B) for _ in range(11)]; a.mov_w_abs_r(3, TAILKP); a.add_w_r_r(3, 2)                                 # flag 2: K = TAILK + 4 x the voice's pitch (the bytes it moves in 4 samples)
    chip(); a.tst_b_d8(5, 5); a.mov_w_abs_r(1, LOOKP); L('tl'); a.dec_w(1); a.bne('tl'); a.raw(0xED, 0x3A, 0x80); a.w(2, 0xC, 6); a.mov_w_r_r(1, 2); a.raw(0xA8, 0x31); a.mov_w_r_r(0, 3); a.raw(0xA8, 0x1B); a.raw(0xA8, 0x1B); a.add_w_r_r(0, 3); a.raw(0xA8, 0x71); a.j(CS, 'back')          # first look where the voice is: with under 1.25 K bytes to its end (K = 4 samples; the look is 3 samples old by the time the address is written) it would pass the end before the handler has put the real loop address in, and play the last K bytes twice (its running sum then shifts for good). Try again next tick.
    a.b(1, 0xE, 6); a.raw(0xAB, 0x32); a.sb(9, 5, 1); a.sw(0xA, 5, 2); a.mov_b_imm(3, 5); a.bra('armx')                                 # loop address K bytes before the end of the loop it is in
    L('arm'); a.mov_b_imm(3, 4)                                                                                                                                # flag 1 (a loop above): the chip will say when the voice lands
    L('armx'); a.sb(0, 6, 3); a.mov_w_abs_r(0, WAITP); L('aw'); a.dec_w(0); a.bne('aw'); a.sw(0x30, 5, 0); a.j(0, 'back')                                             # 'already asked' off, a little after the loop address
    L('busy'); a.cmp_b_imm(0, 8); a.j(EQ, 'lp'); a.cmp_b_imm(0, 9); a.j(EQ, 'p9'); a.cmp_b_imm(0, 4); a.j(CS, 'heavy'); a.cmp_b_imm(0, 7); a.j(EQ, 's7'); a.mov_w_r_r(1, 2); a.cmp_b_imm(0, 6); a.beq('s6'); a.raw(0xEE, 4, 0x31); a.raw(0x1D, TOUTP >> 8, TOUTP & 255, 0x71); a.j(CS, 'lp')          # waiting for the chip's signal, at most TOUT ms after the row's time
    who(); L('kill'); chip(); a.clr_w(0); a.sw(0x12, 5, 0); a.sw(0x14, 5, 0); a.inc_b_abs(LOST); a.j(0, 'fin')                                                                   # it never came: silence the voice, drop it
    L('s6'); a.raw(0xE6, 0xF, 0x31); a.j(MI, 'lp'); who(); a.bsr('conf'); a.j(0, 'back')                                                                        # state 6: the voice has jumped by now: new end, pitch, level
    L('s7'); who(); chip(); a.tst_b_d8(5, 5); a.mov_w_abs_r(1, LOOKP); L('sw'); a.dec_w(1); a.bne('sw'); a.raw(0xED, 0x3A, 0x80); a.w(2, 0xC, 6); a.raw(0xA8, 0x32); a.cmp_w_imm(2, 65); a.j(CC, 'cf'); a.j(0, 'out2')          # state 7: a slow voice the handler could not wait for: look every tick; out of the last 64 bytes of its old loop = it has jumped: new end
    L('heavy'); who(); chip(); a.tst_b_d8(5, 5); a.mov_w_abs_r(1, LOOKP); L('hw'); a.dec_w(1); a.bne('hw'); a.raw(0xED, 0x3A, 0x80); row(); a.w(2, 4, 5); a.w(3, 6, 5); a.raw(0xAA, 0x30); a.raw(0xAA, 0x33); a.raw(0xAB, 0x70); a._br(0x22, 'out')
    a.b(0, 0, 6); a.cmp_b_imm(0, 3); a.beq('cf'); a.si(0, 6, 3); a.j(0, 'back')                                                                               # two looks in a row must see it in the new loop
    L('out'); a.si(0, 6, 2); L('out2'); a.mov_w_abs_r(1, GMS); a.raw(0xEE, 4, 0x31); a.raw(0x1D, TOUTP >> 8, TOUTP & 255, 0x71); a.j(CS, 'back'); a.j(0, 'kill')            # not there yet; after TOUT ms: it ran away, silence it
    L('cf'); a.bsr('conf')
    L('back'); a.pop(2); a.pop(3); a.j(0, 'lp')
    L('fin'); a.raw(0xE6, 0, 0x13); L('fin2'); a.pop(2); a.pop(3); a.raw(0xAB, 0x0D); a.mov_w_abs_r(1, NL); a.raw(0xA9, 0x0D); a.mov_w_r_abs(NL, 1); a.raw(0xD9, 0x80); a.raw(0xDB, 0x90); a.j(0, 'lp')   # table over: out of the list, the last one takes its place
    L('done'); a.mov_w_abs_r(1, NL); a.cmp_w_imm(1, LIST); a.bne('ix'); a.raw(0xB7, 0x9B, 0x04, 0xFE, 0x8B); a.bclr_a8(0xB0, 6); BRBACK(); L('ix'); a.raw(0x02, 0x7F, 0xC7, 0x8C, 0xCF, 0x88, 0x11, 0x19)
    # ---- shared: the voice R4 (record R6) is in its new loop: new end, then the row's pitch and level. Uses R0-R3, R5, EP.
    L('conf'); row(); a.b(1, 3, 5); a.w(3, 6, 5); a.sb(0xE, 6, 1); a.sw(0xC, 6, 3); chip(); a.sb(0xD, 5, 1); a.sw(0xE, 5, 3)
    L('apply'); row(); a.w(2, 8, 5); a.sw(6, 6, 2); a.b(1, 10, 5); a.w(0, ROWN, 5); a.w(3, 4, 6); a.add_w_r_r(3, 0); a.sw(4, 6, 3); a.mov_w_r_r(3, 6); a.sub_w_imm(3, REC); a.raw(0xAB, 0x1B); a.raw(0xAB, 0x1B); a.add_w_imm(3, FROW); a.w(0, 12, 5); a.sw(0, 3, 0); a.mov_w_r_r(2, 5); a.add_w_imm(2, ROWN); a.sw(2, 6, 2); chip()          # R3 -> the voice's filter entry, gets the row's two filter bytes
    for o in (0, 1): a.b(0, 0xA + o, 6); a.raw(0xA1, 0xA8); a.mov_w_r_abs(SCR, 0); a.mov_b_abs_r(0, SCR); a.sb(0x12 + o, 5, 0)                                  # level: Roland's pan values times the row's level
    a.mov_w_r_r(2, 6); a.sub_w_imm(2, REC); [a.raw(0xAA, 0x1B) for _ in range(3)]; a.add_w_imm(2, SENDS)
    for o in (0, 1): a.b(0, o, 2); a.raw(0xA1, 0xA8); a.mov_w_r_abs(SCR, 0); a.mov_b_abs_r(0, SCR); a.sb(0x14 + o, 5, 0)                                       # and its reverb / chorus feed, or quiet steps stay loud in the effects
    a.bsr('filt'); a.w(2, 8, 6); a.raw(0xEE, 6, 0xAA); a.shll_w(2); a.sw(0x10, 5, 2); a.si(0, 6, 1); a.raw(0x19)                                                              # the row's filter; pitch: Roland's times the row's factor
    # ---- the filter of a SAM voice. R3 -> its filter entry, the chip is set to the voice (R5 = 0, EP). Uses R0-R2.
    #   row byte 1 bit 7 clear = LOW-PASS row: target and damping of the row; if the patch's filter is LOW too, Roland's values are a ceiling (the lower of the two = the patch can close the filter and add peak)
    #   bit 7 set, target 0 = the row has no filter: Roland's own values, the patch's filter works as always.   bit 7 set, target > 0 = HIGH-PASS row, as it is
    L('filt'); a.w(2, 2, 3); a.tst_b_abs(FONP); a.beq('fro'); a.b(0, 0, 3); a.b(1, 1, 3); a.btst_b(1, 7); a.beq('flp'); a.tst_b(0); a.bne('fhp')
    L('fro'); a.w(0, 0x1A, 2); a.sw(0x1A, 5, 0); a.w(0, 0x20, 2); a.sw(0x1C, 5, 0); a.raw(0x19)
    L('fhp'); a.and_b_imm(1, 0x7F); a.mov_b_imm(2, 3); a.bra('fw')
    L('flp'); a.raw(0xE2, 0x21, 0xF1); a.bne('fl1'); a.raw(0xE2, 0x1A, 0x70); a.bcs('f1'); a.b(0, 0x1A, 2); L('f1'); a.raw(0xE2, 0x20, 0x71); a.bcs('fl1'); a.b(1, 0x20, 2)
    L('fl1'); a.mov_b_imm(2, 1)
    L('fw'); a.raw(0xA0, 0x10); a.mov_b_imm(0, 0xBA); a.sw(0x1A, 5, 0); a.raw(0xA1, 0x10); a.mov_b_r_r(1, 2); a.sw(0x1C, 5, 1); a.raw(0x19)          # target at once (speed BA, as Roland's key-on does); register 1C = damping, bit 0 'may signal', bit 1 high-pass
    # ---- Roland writes a voice's filter (0:53C6, R1 -> 1A, R2 -> 1C, its record R0 has them already): for ours the row has its say
    L('flt'); a.raw(0x12, 0x4F); a.rec(); a.raw(0xE6, 0, 0x16); a.beq('fn'); a.clr_w(3); a.mov_b_r_r(3, 4); a.shll_w(3); a.shll_w(3); a.add_w_imm(3, FROW); a.bsr('filt'); a.raw(0x02, 0x4F); a.pjmp(0, 0x53CC)
    L('fn'); a.raw(0x02, 0x4F); a.sw(0x1A, 5, 1); a.sw(0x1C, 5, 2); a.pjmp(0, 0x53CC)
    # ---- the chip's signal: a voice reached its loop address (Roland's handler: 0:29EA, same first 20 bytes)
    L('irq'); a.raw(0x0C, 0x07, 0x00, 0x48, 0xB7, 0x9C, 0x04, 0xA0, 0x8C, 0x12, 0x33, 0x5D, 0x00, 0x00, 0xE5, 0x3E, 0x84)
    if DIAG >= 2:          # DIAG 2: every visit of the chip's interrupt leaves the RAW byte it read from register 3E in a ring of 64 (IRQR, place IRQI), before the voice number is cut out of it
        a.raw(0x04, 0x88, 0x8D); a.clr_w(0); a.raw(0x15, IRQI >> 8, IRQI & 255, 0x80); a.and_b_imm(0, 63); a.raw(0xF0, IRQR >> 8, IRQR & 255, 0x94); a.raw(0x15, IRQI >> 8, IRQI & 255, 0x08)
    a.raw(0x04, 0x1F, 0x54); a.raw(0x04, 0x88, 0x8D)
    a.clr_w(0); a.mov_b_r_r(0, 4); [a.shll_w(0) for _ in range(4)]; a.add_w_imm(0, REC); a.raw(0xE0, 0, 0x16); a.bne('mine'); a.pjmp(0, 0x29FE)                   # not one of ours: Roland's code, R4 = the voice
    L('mine'); a.raw(0x12, 0x4C); a.mov_w_r_r(6, 0); a.b(0, 0, 6); a.cmp_b_imm(0, 8); a.j(EQ, 'pjh'); a.cmp_b_imm(0, 4); a.j(EQ, 'm4'); a.cmp_b_imm(0, 5); a.j(NE, 'iout'); a.tst_b_abs(DIRP); a.j(NE, 'dj')
    row(); a.b(1, 2, 5); a.w(2, 4, 5); a.w(0, 6, 5); chip(); a.sb(9, 5, 1); a.sw(0xA, 5, 2); a.raw(0xAA, 0x30)          # tail way: the voice is in the last bytes of its loop: now the real loop address. R0 = length of the new loop
    a.w(2, 8, 6); a.raw(0xEE, 6, 0xAA); [a.raw(0xAA, 0x1B) for _ in range(5)]; a.raw(0xAA, 0x70); a.bcs('fast'); a.si(0, 6, 7); a.bra('iout')          # the new loop is longer than the voice moves in 8 ms (64 x its pitch): its end can wait for the tick's looks (state 7). Else stay here until it has jumped
    L('fast'); a.mov_w_imm(3, 60)                                                    # a high voice or a short new loop: look here until the voice has left the last 64 bytes of its old loop (it has jumped), 10 looks at most
    L('tw'); a.tst_b_d8(5, 5); a.mov_w_abs_r(1, LOOKP); L('tx'); a.dec_w(1); a.bne('tx'); a.raw(0xED, 0x3A, 0x80); a.w(2, 0xC, 6); a.raw(0xA8, 0x32); a.cmp_w_imm(2, 65); a.bcc('m4'); a.dec_w(3); a.bne('tw'); a.si(0, 6, 7); a.bra('iout')          # still in its old loop after 60 looks (a very slow voice): the tick goes on looking (state 7). Never write the end blind: the voice would run away
    L('m4'); a.bsr('conf')                                                          # new end, pitch, level
    L('iout'); a.raw(0x02, 0x4C, 0x02, 0x33, 0xC7, 0x8C, 0xCF, 0x88, 0x11, 0x19)
    # ---- DIRECT JUMP (DIRP not 0): the voice is at the zero-sum point of its old loop. One visit, no wait: new loop address and end, then the voice's LIVE address (registers 5-7) = the new loop's start,
    #   the exponent of that block (register 1E high digit, from the low digit of the row's pitch word; bank from the record +F; 1F = 20h + voice: key stays on) and its running sum = 0 (registers 25-27).
    #   Order: address, exponent, sum: a sample that falls in between costs at most the new loop's first step as a fixed offset until the next step. Nothing to wait for, nothing can run away.
    L('dj'); row(); a.b(0, 9, 5); a.and_b_imm(0, 0x0F); [a.shll_b(0) for _ in range(4)]; a.b(1, 0xF, 6); a.or_b_r_r(0, 1); a.mov_b_r_abs(SCR, 0)
    a.b(1, 3, 5); a.w(3, 6, 5); a.sb(0xE, 6, 1); a.sw(0xC, 6, 3); a.b(0, 2, 5); a.w(2, 4, 5); chip()
    a.push(1); a.clr_w(1); a.sw(0x10, 5, 1); a.pop(1)          # pitch 0 first: the voice stands still while it is rewritten, so a sample that falls between the writes reads no byte (else: one byte past the old end, the new place at the old size, or the new loop's first step lost = a fixed offset for the whole loop). 'apply' sets the pitch again
    a.sb(9, 5, 0); a.sw(0xA, 5, 2); a.sb(0xD, 5, 1); a.sw(0xE, 5, 3); a.mov_b_r_r(3, 4); a.or_b_imm(3, 0x20)          # loop, end; R3 = 20h + voice (register 1F: key stays on)
    a.mov_b_abs_r(1, SCR); a.sb(0x1E, 5, 1); a.sb(0x1F, 5, 3); a.sb(5, 5, 0); a.sw(6, 5, 2); a.clr_w(1); a.sb(0x25, 5, 1); a.sw(0x26, 5, 1)          # the new block's exponent, live address, running sum = 0
    a.bsr('apply'); a.j(0, 'iout')
    L('tdj'); a.w(2, 8, 6); a.raw(0xEE, 6, 0xAA); [a.raw(0xAA, 0x1B) for _ in range(DJSH)]; a.mov_w_abs_r(3, DJKP); a.add_w_r_r(3, 2); a.j(0, 'tkw')          # direct way, the tick's part: the signal point lies DJK + the bytes the voice moves in 2 samples (DJSH 12) before the end of its loop, whatever the row's K says. Early = the last byte or two are left out, late = they are played twice; the handler sets the running sum, so neither stays
    # ---- PIECES PLAYED ONCE, no loops (state 8). A row with start-high FD = 'a piece list follows': list page, list address, N (bytes a piece), then the usual pitch factor, level, filter.
    #   piece (8 bytes): exponent << 4 | bank (FF = list over) | address high, low word | sum high digit, low word | spare.   The chip signals when the voice is PJK bytes before the end of its piece;
    #   one visit: stand still (pitch 0), running sum, exponent + bank, live address, next signal point, pitch back, signal armed again (that write also sets the sub-sample phase: PJPH). The tick does nothing for such a voice.
    #   piece (8 bytes): 80 = the list ends here | address high digit | address low word | running sum high digit | exponent << 4 | bank | running sum low word
    L('pst'); a.clr_w(2); a.b(2, 6, 5); a.b(0, 3, 5); a.w(1, 4, 5); a.push(0); a.push(1); a.push(2); a.bsr('apply'); a.pop(2); a.pop(1); a.pop(0); a.sb(1, 6, 0); a.sw(2, 6, 1)
    a.sw(0xC, 6, 2); a.clr_w(1); a.sw(0xE, 6, 1); a.si(0, 6, 8); a.raw(0x15, NPP >> 8, NPP & 255, 0x08); a.w(2, 8, 6); a.raw(0xEE, 6, 0xAA); a.shll_w(2); a.bsr('pcorr'); a.sw(8, 6, 2)
    if SYNC:          # +F = PJK (the signal comes that many bytes before the end of the piece), +C = N + 1 - PJK is NOT used: a piece is N bytes, +C = N - PJK. The voice is NOT stopped: it runs on the silent start loop (its end moved out of the way) at the pitch of the run until the first piece takes it
        a.mov_w_abs_r(1, PJKP); a.sb(0xF, 6, 1); a.w(3, 0xC, 6); a.raw(0xA9, 0x33); a.sw(0xC, 6, 3)
        chip(); a.mov_b_imm(0, 0x0F); a.mov_w_imm(1, 0xFFFF); a.sb(0xD, 5, 0); a.sw(0xE, 5, 1); a.w(2, 8, 6); a.sw(0x10, 5, 2); a.bsr('pjs'); a.j(0, 'fin2')
    else:
        a.mov_w_r_r(3, 2); [a.raw(0xAB, 0x1B) for _ in range(10)]; a.clr_w(1); a.mov_w_abs_r(0, PJKP); a.j(7, 'pv2'); L('pv1'); a.add_w_r_r(1, 3); a.sub_w_imm(0, 1); a.j(NE, 'pv1'); L('pv2'); a.add_w_imm(1, 8); [a.raw(0xA9, 0x1B) for _ in range(4)]; a.sb(0xF, 6, 1)          # +F = the bytes THIS voice walks while the handler is on its way: PJK (set for 1 byte a sample) times its pitch
        a.w(3, 0xC, 6); a.raw(0xA9, 0x33); a.sw(0xC, 6, 3); a.add_w_imm(1, 1); a.raw(0xA9, 0x1B); a.sb(0xE, 6, 1)          # +C = N - PJK; state 8; +8 = the pitch the chip gets in this run
        chip(); a.mov_b_imm(0, 0x0F); a.mov_w_imm(1, 0xFFFF); a.sb(0xD, 5, 0); a.sw(0xE, 5, 1); a.clr_w(3); a.sw(0x10, 5, 3); a.tst_b_d8(5, 5); a.w(3, 0x3A, 5); a.sw(4, 6, 3); a.bsr('pj'); a.j(0, 'fin2')          # the end register out of the way (top of the bank); voice stopped; 'stands where it should'; first piece; then OUT of the tick's list (state stays 8): from here only the chip's signal works on this voice, and with no other voice in the list the tick stops
    L('p9'); who(); a.j(0, 'fin')
    #   the handler, one visit per piece. FIRST the voice stands still (pitch 0) and a look where it stands. Against +4 (where it should have stopped): ov bytes too far (handler late) or too short.
    #   The voice stands still for ONE sample period exactly while address, exponent + bank and running sum of the new piece are written (the one sample it stands is in the plan: the pieces were searched with it).
    #     in time or too short (down to -PJCAPN; more = a stray signal): pitch back. Too short: the signal point later, so a wrong PJK tunes itself away.
    #     too far: for ONE more sample period the voice gets the pitch (its own + ov bytes), so the CHIP walks the bytes the voice is late and adds them up itself: the piece goes on at the right place with the right
    #       running sum, nothing is shifted and the list needs nothing extra. The pitch register holds under 4 bytes a sample: what does not fit comes off the piece's END (signal point earlier, at most PJCAP).
    #   Sub-sample phase kept (read back), signal armed, next list place.
    L('pjh'); a.sb(0x3E, 5, 4); a.bsr('pj'); a.j(0, 'iout')
    def rowp(): a.b(0, 1, 6); a.raw(0xA0, 0x8C); a.w(5, 2, 6)          # R5 -> the list place, EP = its page
    def sigp(): a.raw(0xEE, 0xC, 0x22); a.raw(0xAB, 0x32); a.sb(9, 5, 0); a.sw(0xA, 5, 2); a.raw(0xE6, 0xF, 0x2A); a.sw(4, 6, 2)          # R0 = address high digit, R2 = address low word, R3 = bytes off the signal point: the next signal point; then +4 = where the voice will stand when the handler stops it in time
    def arm(tag):
        a.tst_b_d8(0x30, 5); a.w(3, 0x3A, 5); a.and_w_imm(3, 0x3FFF); a.sw(0x30, 5, 3); (DIAG and tag != 'l') and a.raw(0x1D, DPH >> 8, DPH & 255, 0x93)          # armed again, with the sub-sample phase the voice had
        a.w(3, 2, 6); a.add_w_imm(3, 8); a.sw(2, 6, 3); a.j(NE, 'pj1' + tag); a.raw(0xE6, 0x01, 0x08); L('pj1' + tag)          # next list place; the list may run over a 64 K page
    #   the list is read BEFORE the voice is stopped, so the new address, exponent + bank and running sum stand 11 instructions after the stop: the one sample the voice stands almost always shows the new piece already
    ret = lambda: a.j(0, 'ptr') if DIAG else a.raw(0x19)
    DX = (0, 2, 3)[DIAG]          # instructions the notes add between the stop and the pitch: taken out of the NOP rows (DIAG 2 makes the late way 1 instruction longer)
    if DIAG:          # notes of one piece, after the pitch is back: R0-R3 are free here, DP = 88
        assert PJPADL >= 1 and PJPAD >= 4
        L('ptr'); a.clr_w(0); a.raw(0x15, DOV >> 8, DOV & 255, 0x80); a.add_b_imm(0, 4); a.and_b_imm(0, 15); a.shll_b(0); a.raw(0xF8, HOV >> 8, HOV & 255, 0x08)          # bytes too far -> HOV
        a.clr_w(0); a.raw(0x15, DPH >> 8, DPH & 255, 0x80); a.shlr_b(0); a.shlr_b(0); a.and_b_imm(0, 0x0E); a.raw(0xF8, HPH >> 8, HPH & 255, 0x08)          # phase: eighths of a sample -> HPH
        if DIAG >= 2:          # DIAG 2: the ring holds the last 64 pieces, 4 bytes each: bytes too far BEFORE the cap (word), phase high byte, Roland's 1 ms counter (timer 0's FRC, 0..2499 in a ms) / 16 at the moment the handler is done
            a.clr_w(0); a.raw(0x15, TRI >> 8, TRI & 255, 0x80); a.raw(0x1D, DRAW >> 8, DRAW & 255, 0x81); a.raw(0xF8, RING >> 8, RING & 255, 0x91); a.raw(0x15, DPH >> 8, DPH & 255, 0x81); a.raw(0xF0, (RING + 2) >> 8, (RING + 2) & 255, 0x91)
            a.raw(0xB7, 0x9B, 0x04, 0xFE, 0x8B, 0x0D, 0xA2, 0x81, 0xC7, 0x8B); [a.raw(0xA9, 0x1B) for _ in range(4)]; a.raw(0xF0, (RING + 3) >> 8, (RING + 3) & 255, 0x91)
            [a.raw(0x15, TRI >> 8, TRI & 255, 0x08) for _ in range(4)]; a.raw(0x19)
        else:
            a.clr_w(0); a.raw(0x15, TRI >> 8, TRI & 255, 0x80); a.raw(0x15, DOV >> 8, DOV & 255, 0x81); a.raw(0xF0, RING >> 8, RING & 255, 0x91); a.raw(0x15, DPH >> 8, DPH & 255, 0x81); a.raw(0xF0, (RING + 1) >> 8, (RING + 1) & 255, 0x91)
            a.raw(0x15, TRI >> 8, TRI & 255, 0x08); a.raw(0x15, TRI >> 8, TRI & 255, 0x08); a.raw(0x19)
    if SYNC:
        assert DIAG <= 1
        def lread(): rowp(); a.w(0, 0, 5); a.j(MI, 'pe'); a.w(2, 2, 5); a.w(1, 4, 5); a.w(3, 6, 5); a.push(3); a.ldc_ep(0xA0); a.clr_w(5); a.and_w_imm(4, 0x001F); a.or_b_imm(4, 0x20)
        def sigw(q):          # the signal point of the NEW piece, written at once: the chip has signalled and stays quiet until the phase write arms it again. A piece may run over a 64 K border: carry into the high digit
            a.mov_w_r_r(3, 2); a.raw(0xEE, 0xC, 0x23); a.bcc(q + 'a'); a.add_b_imm(0, 1); a.sb(9, 5, 0); a.sub_b_imm(0, 1); a.bra(q + 'b'); L(q + 'a'); a.sb(9, 5, 0); L(q + 'b'); a.sw(0xA, 5, 3); a.mov_w_imm(3, SYWL); L(q + 'w'); a.dec_w(3); a.bne(q + 'w')          # then SYWL counts with no chip access: on the real chip a look that follows a write too closely can come back with the WRITTEN value (found 12-23, again 12-25)
        look = lambda: (a.raw(0xE6, 0xE, 0x13), a.tst_b_d8(5, 5), a.raw(0x00), a.b(3, 0x3B, 5))          # looks so far = 0; R3 (byte) = where the voice stands
        L('pj'); lread(); sigw('sg'); look(); a.raw(0xE6, 5, 0x73); a.j(MI, 'pwp')          # not at the end of its piece yet: the normal way
        L('pjl'); a.add_b_imm(3, 1); a.sb(5, 6, 3); DIAG and a.raw(0x1D, CNTL >> 8, CNTL & 255, 0x08)          # late (or the first piece): the voice's NEXT step is the moment
        sy_poll(a, 'p', 'pdead'); sy_jump(a, PJDL, DIAG)
        a.raw(0xEE, 0xC, 0x22); a.raw(0xE6, 0xF, 0x2A); a.sw(4, 6, 2)          # +4 = where the new piece ends (signal point + PJK)
        a.w(3, 2, 6); a.add_w_imm(3, 8); a.sw(2, 6, 3); a.j(NE, 'pjx'); a.raw(0xE6, 0x01, 0x08); L('pjx')          # next list place
        if DIAG:          # notes: looks it took; and a CHECK of the jump: the voice must stand on the new piece's first bytes (R2 = its end, +C = N - PJK). A miss is counted (CNTA) and the first 16 are kept (VLOG: end of the piece, what was read)
            a.tst_b_d8(5, 5); a.raw(0x00); a.raw(0x00); a.raw(0x00); a.w(3, 0x3A, 5); a.b(1, 0x39, 5); a.and_b_imm(1, 0x0F); a.cmp_b_r_r(1, 0); a.bne('vbad')
            a.mov_w_r_r(1, 2); a.raw(0xAB, 0x31); a.raw(0xEE, 0xC, 0x31); a.cmp_w_imm(1, 4); a.bcs('vok')
            L('vbad'); a.raw(0x1D, CNTA >> 8, CNTA & 255, 0x08); a.clr_w(0); a.mov_b_abs_r(0, VLI); a.cmp_b_imm(0, 64); a.bcc('vok'); a.raw(0xF8, VLOG >> 8, VLOG & 255, 0x92); a.raw(0xF8, (VLOG + 2) >> 8, (VLOG + 2) & 255, 0x93); [a.inc_b_abs(VLI) for _ in range(4)]
            L('vok'); a.clr_w(0); a.b(0, 0xE, 6); a.raw(0xA0, 0x10); a.mov_w_r_abs(DPH, 0)
        ret()
        L('pjs'); lread(); sigw('sh'); look(); a.j(0, 'pjl')          # the first piece of a note
        L('pdead'); a.pop(1)          # the voice does not move (256 looks): drop it like a list that is over
    else:
        L('pj'); rowp(); a.w(0, 0, 5); a.j(MI, 'pe'); a.w(2, 2, 5); a.w(1, 4, 5); a.w(3, 6, 5); a.push(3); a.ldc_ep(0xA0); a.clr_w(5); a.or_b_imm(4, 0x20)
        a.raw(0xED, 0x10, 0x13); a.tst_b_d8(5, 5); a.w(3, 0x3A, 5)          # THE STOP (pitch 0) and the look where the voice stands
        a.sb(5, 5, 0); a.sw(6, 5, 2); a.sb(0x1E, 5, 1); a.sb(0x1F, 5, 4); a.raw(0xA1, 0x10); a.sb(0x25, 5, 1); a.pop(1); a.sw(0x26, 5, 1)          # live address, exponent + bank, key stays on, running sum: this order (the chip model takes no other)
        a.raw(0xEE, 4, 0x33); (DIAG >= 2) and a.raw(0x1D, DRAW >> 8, DRAW & 255, 0x93); a.cmp_w_imm(3, PJCAP + 1); a.j(CS, 'pk'); a.cmp_w_imm(3, (-PJCAPN) & 0xFFFF); a.j(CC, 'pk'); a.cmp_w_imm(3, 0x8000); a.j(CC, 'pkn'); a.mov_w_imm(3, PJCAP); a.j(0, 'pk'); L('pkn'); a.clr_w(3); L('pk'); DIAG and a.raw(0x15, DOV >> 8, DOV & 255, 0x93)          # R3 = bytes too far (+) or too short (-) against +4
        a.raw(0xAB, 0x16); a.j(MI, 'pnm'); a.j(7, 'pnz'); a.raw(0xE6, 0xE, 0x73); a.j(CC, 'pl')          # too far by a full sample or more (+E, set per voice from its pitch)? Less than that is the normal play of a voice that walks more than a byte a sample
        L('pnc'); sigp(); arm('n'); a.w(2, 8, 6); [a.raw(0x00) for _ in range(PJPAD - DX)]; a.sw(0x10, 5, 2); ret()          # 45 instructions from the stop to the pitch = one sample period, on every way through
        L('pnz'); a.raw(0x00); L('pnm'); a.j(0, 'pnc')
        L('pnb'); sigp(); arm('b'); a.w(2, 8, 6); [a.raw(0x00) for _ in range(PJPAD - 2 - DX)]; a.sw(0x10, 5, 2); DIAG and a.raw(0x1D, CNTB >> 8, CNTB & 255, 0x08); ret()
        #   too far: R1 = own pitch + 4000 per byte, as long as it fits 16 bits and bytes are left (2 at most); R3 = the bytes left over. Every way through takes the same time (the NOP row): 45 instructions to the first pitch, 45 more to the second.
        L('pl'); a.raw(0x15, NPP >> 8, NPP & 255, 0x04, PJNP + 1); a.j(CC, 'pnb'); a.w(1, 8, 6)          # more than PJNP piece voices playing (count at E21E): no second window (it holds the CPU and the handlers would pile up), the bytes come off the piece's end instead
        a.add_w_imm(1, 0x4000); a.j(CS, 'plu0'); a.sub_w_imm(3, 1); a.j(NE, 'pli'); a.j(0, 'psl3'); L('plu0'); a.sub_w_imm(1, 0x4000); a.j(0, 'psl4')
        L('pli'); a.add_w_imm(1, 0x4000); a.j(CS, 'plu1'); a.sub_w_imm(3, 1); a.j(0, 'psl0'); L('plu1'); a.sub_w_imm(1, 0x4000); a.j(0, 'psl0')
        for k in range(4, 0, -1): L('psl%d' % k); a.raw(0x00)
        L('psl0'); sigp(); arm('l'); [a.raw(0x00) for _ in range(max(0, PJPADL - (DX + 1) // 2))]; a.sw(0x10, 5, 1); [a.raw(0x00) for _ in range(PJW2)]; a.w(2, 8, 6); a.sw(0x10, 5, 2); DIAG and a.raw(0x1D, CNTL >> 8, CNTL & 255, 0x08); ret()
    L('pe'); a.ldc_ep(0xA0); a.clr_w(5); a.si(0, 6, 0); a.raw(0x15, NPP >> 8, NPP & 255, 0x09); a.clr_w(0); a.sw(0x12, 5, 0); a.sw(0x14, 5, 0); a.sw(0x10, 5, 0); a.raw(0x19)          # list over: level 0, the voice stays stopped, the record is free
    #   the pitch for a piece run. R2 = the pitch the sound should have (4000 = 1 byte a sample) -> R2 = the pitch the chip gets: every piece of N bytes also stands still for one sample, so the bytes must run a little faster: p' = p x N / (N + 1 - p/4000). Uses R3. Over C000 (3 bytes a sample): left as it is
    L('pcorr'); SYNC and a.raw(0x19); a.cmp_w_imm(2, 0xC000); a.j(CC, 'pcz'); a.push(2); a.w(3, 0xC, 6); a.raw(0xE6, 0xF, 0x2B); a.raw(0xA3, 0x10); a.shll_w(3); a.shll_w(3); a.add_w_imm(3, 0x400); [a.raw(0xAA, 0x1B) for _ in range(4)]; a.raw(0xAA, 0x33); a.pop(2); a.push(3)
    a.w(3, 0xC, 6); a.raw(0xE6, 0xF, 0x2B); a.raw(0xA3, 0x10); a.shll_w(3); a.shll_w(3); a.raw(0xAB, 0xAA); a.raw(0xEF, 0x00, 0xBA); a.mov_w_r_r(2, 3); a.pop(3); L('pcz'); a.raw(0x19)
    return a
CAL = float(os.environ.get('CAL', 0x4000 / 0x3DDE)) if 'os' in dir() else 0x4000 / 0x3DDE          # Roland plays the marker sample 58 cents flat at its own key (pitch word 3DDE at key 60, not 4000): the table's pitch factors make up for it
import os as _os; KLO, KHI, NSUB = [int(_os.environ.get(k, v)) for k, v in (('KLO', 0), ('KHI', 20), ('NSUB', 4))]          # a tail step's K is picked in this range (bytes before the end where the temporary loop address goes). NSUB: the chip reads up to this many bytes a sample (pitch under 4)
def nibs(bank):
    """the chip's exponent of every 16-byte block of a bank"""
    import numpy as np; from loops_fit import W
    b = W[bank << 20:(bank + 1) << 20]; k = np.arange(1 << 16); e = b[k >> 1]; return np.where(k & 1, e >> 4, e & 15)
def tail_ok(nb, T, E):
    """may the chip circle T..E at a pitch above 1? The block rule (chip model): in the sample of a jump it has only two exponents, the old block's and the jump target's block. A target in the block before the end's block must leave room to stay in its block for the rest of that sample (or both blocks share an exponent)."""
    return (T >> 4) == (E >> 4) or (T & 15) <= 16 - NSUB or nb[(T >> 4) & 0xFFFF] == nb[(E >> 4) & 0xFFFF]
def table(rows12, first, irq=True, tail=False, cal=None, filt=None, bank=None, allt=True):
    """ram_gull rows -> ROM rows (14 bytes): ms since the row before, pitch factor with 8000 = 1, level, flag byte, two filter bytes. first = (start, length) of the first loop. -> bytes, ms of the first row, (steps up, steps down)
    flag byte, low 2 bits: 0 = step by looks, 1 = the new loop lies above (chip signal at landing), 2 = tail way, 3 = tail way into a short loop.  High 6 bits (bank given): K of a tail step, chosen so that the old loop's last K + 1 bytes sum to zero.
    allt: a step UP into a short loop gets a K too (flag 1 + K): the engine sends a voice at UPPI or higher the tail way (its handler writes the new end itself right after the jump)."""
    out = bytearray(rows12); last = 0; cur = (first[0], first[0] + first[1] - 1); ud = [0, 0]; info = dict(tail=0, up=0, upk=0, looks=0, worst=0, over=0, block=0)
    if bank is not None: from loops_fit import cs; c = cs(bank)[0]; nb = nibs(bank)
    for i in range(0, len(out), 12):
        t = out[i] << 8 | out[i + 1]; dt = t - last; last = t; out[i] = dt >> 8; out[i + 1] = dt & 255; p = min(0xFFFF, int(round((out[i + 8] << 8 | out[i + 9]) * 2 * (CAL if cal is None else cal)))); out[i + 8] = p >> 8; out[i + 9] = p & 255; out[i + 11] = 0
        if out[i + 2] < 0xFE:
            st = out[i + 2] << 16 | out[i + 4] << 8 | out[i + 5]; e2 = out[i + 3] << 16 | out[i + 6] << 8 | out[i + 7]; a0, end = cur; up = st > end; ud[not up] += 1; short = e2 - st < 95
            zone = min((end - x) & 0xFFFF for x in (st, e2)) >= 65 and (e2 - st) < 0xFF00 and not (((end - st) & 0xFFFF) < (e2 - st))          # seen through the low 16 bits the new loop stays clear of the old loop's last 64 bytes (the handler's 'has it jumped' test)
            can = tail and irq and (end & 0xFFFF) >= 64 and zone; K = 0          # K here = the row's value = bytes before the end + 1 (0 = none)
            if can and bank is not None and (not up or allt):
                L = end - a0 + 1; ks = [k for k in range(KLO, KHI + 1) if L - 1 - k >= 1]
                if ks:
                    v = [(abs(int(c[a0 + L - 1 - k]) - int(c[a0])), not tail_ok(nb, end - k, end), k) for k in ks]; z = min(v); info['worst'] = max(info['worst'], z[0]); info['over'] += z[0] > 0; info['block'] += z[1]
                    if z[0] == 0: K = z[2] + 1          # no zero-sum end: no K (a step down then takes the old way: K from the pitch, look first; a step up waits for the landing signal)          # a step up without a zero-sum end stays a plain step up
            if bank is not None: out[i + 9] = (out[i + 9] & 0xF0) | int(nb[(st >> 4) & 0xFFFF])          # direct jump: the handler sets the chip's exponent for the new loop's first block itself
            if bank is not None: info['block'] += (end & 15) < NSUB - 1 or not ((st & 15) <= 16 - NSUB or nb[(st >> 4) & 0xFFFF] == nb[min(((st >> 4) & 0xFFFF) + 1, 65535)])          # loops that break the block rule at a pitch above 1 (the translator's book should not hold any)
            if can and st < end - 64: out[i + 11] = (2 if not short else 3) | K << 2; info['tail'] += 1
            elif up and irq: out[i + 11] = 1 | K << 2; info['up'] += 1; info['upk'] += K > 0
            else: info['looks'] += 1
            cur = (st, e2)
    table.info = info; fb = lambda k: bytes([0, 0x80]) if not filt or not filt[k] else bytes([filt[k][0], filt[k][1] | (0x80 if filt[k][2] else 0)])          # two more bytes a row: the filter (target byte of register 1A, damping + 80h for high-pass; 00 80 = no filter of its own)
    return b''.join(bytes(out[i:i + 12]) + fb(i // 12) for i in range(0, len(out), 12)) + bytes(ROWN), max(2, out[0] << 8 | out[1]), tuple(ud)
def ram_engine(sounds, org=0xE400, tick=1, **kw):
    """the same engine built to run from RAM at 88:org -> (bytes for org + 80h and up, labels). kw: module values for this build only (PJPAD=.., PJK=.., DIAG=1 ...).
    Loaded with the backend's LOAD; the three RAM jumps (STUB + 16 k: start, isr, irq) are pointed at it with stub_pokes(). Only init2 knows the ROM position, and it is not used from RAM."""
    g = globals(); old = {k: g[k] for k in ('PAGE', 'ORG', *kw)}; g.update(PAGE=0x88, ORG=org, **kw)
    try: a = engine(sounds, tick); code = a.assemble()
    finally: g.update(old)
    return bytes(code[0x80:]), dict(a.labels)
def stub_pokes(labels, on=True):
    """[(address, byte)] that send the three hooks to a RAM engine (the far jump first, its switch last), or back to the ROM"""
    out = []
    for k, name in enumerate(HOOKS):
        at = labels[name]
        if on: out += [(STUB + 16 * k + 11, 0x88), (STUB + 16 * k + 12, at >> 8), (STUB + 16 * k + 13, at & 255)]
    return out + [(PRM + 8 + k, 1 if on else 0) for k in range(len(HOOKS))]
def build(sounds, lists, verbose=True, tick=1):
    img = bytearray(open(BASEIMG, 'rb').read()); a = engine(sounds, tick); code = bytearray(a.assemble()); code[0:0x80] = defaults(sounds, tick, a.labels); code = bytes(code); SV = lambda k: bytes([0x88]) + (STUB + 16 * k).to_bytes(2, 'big'); H = bytes.fromhex; T = lambda k: bytes([PAGE]) + a.labels[k].to_bytes(2, 'big')
    def put(at, b, old=None):
        if old is not None: assert bytes(img[at:at + len(old)]) == old, '%05X %s' % (at, bytes(img[at:at + len(old)]).hex())
        else: assert all(x == 0xFF for x in img[at:at + len(b)]), 'not free %05X' % at
        img[at:at + len(b)] = b
    put(PAGE << 16 | ORG, code); put(0x299, b'\x03' + T('init2'), H('03044000')); put(0x27C2, b'\x13' + SV(0) + b'\0\0', H('e02c81e50591')); put(0xB8, b'\0' + SV(1), H('000001f4')); put(0x80, b'\0' + SV(2), H('000029ea'))          # the three hooks go through the RAM jumps
    put(0x201E, H('05b00600'), H('05b00620'))                                                                                                                    # Roland's own tick: enabled by its bit, not by the level any more
    put(0x2839, b'\x03' + T('ron') + b'\0' * 9, H('04ff8b620104f052040642' + '7201')); put(0x2A25, H('04fe8b05b0d5') + b'\0' * 4, H('04ff8b610104f0517101'))
    put(0x53C6, b'\x13' + T('flt') + b'\0\0', H('ed1a91ed1c92')); put(0x281E, b'\x13' + T('pit1') + b'\0\0\0\0', H('e81c81ed10912022')); put(0x542D, b'\x13' + T('pit2') + b'\0', H('ed1091c78c')); put(0x2A5F, b'\x13' + T('pit3') + b'\0\0', H('ed109204008c'))
    if IPRX:          # the chip's signal alone on the top level: Roland's start-up gives the serial ports 6 instead of 7 (every routine of Roland's shuts all others out anyway, so only the order of waiting ones changes), the sound start gives the chip's signal 7 instead of 6, and the panel timer routine no longer shuts everything out: our handler can cut into the panel scan (0.07 ms long, it held 6 % of the pieces up)
        if IPRX & 1: put(0x211, H('05020666'), H('05020667')); put(0x215, H('05030660'), H('05030670'))
        if IPRX & 2: put(0x200A, H('047041'), H('046041'))
        if IPRX & 4: put(0x940, bytes(4), H('0c070048'))
    for at, b in lists.items(): put(at, b)
    if verbose: print('SAM engine %d bytes at %X:%04X' % (len(code), PAGE, ORG))
    return bytes(img), a
