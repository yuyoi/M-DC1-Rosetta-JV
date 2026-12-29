"""CHAIN ENGINE (2026-12-26): a sample as a chain of N-byte pieces of Roland's wave ROM that the CHIP joins by itself (its own loop jump: level carried, exponent fetched, sample-exact; real chip: fx_lab/live_chain.py).
The CPU never times anything. A fast tick (FRT at FEB0, compare B, TPM times a ms, only while a chain voice lives) LOOKS where each chain voice stands; once it is seen (twice) in the piece it was waiting for,
the tick writes that piece's END and the NEXT piece's start (the loop address) and waits for the next one. Any time in the first 13 of 16 samples of a piece will do.
Runs from RAM on chip 3 (backend v3 + SAM engine in ROM): hooks 'start' and 'isr' go to this code, the chip-signal hook stays on the ROM engine. Roland's pitch / filter hooks in the ROM treat state 1-3 as 'ours': pitch = Roland's x factor at record +6.
record (16 bytes a voice at E000): 0 state (1 = running, 3 = waits to land in the silent stretch after the last piece, 2 = over / dropped) | 1 - | 2 list pointer (next entry) | 4 low word of the piece it waits for | 6 pitch factor (8000 = 1) | 8 Roland's pitch
   | A voice | B strikes (looks that found it in neither piece) | C ticks since the last service | D ticks to skip | E low word of the piece it is in
list: 2 bytes a piece = the low word of its start. All pieces lie in one 64 K stretch of one bank (card: bank, hi). The voice starts in a stretch of zero bytes (za: 100 zero bytes) and ends there.
notes at F8E0: services (word) | ticks (word) | notes started (word) | notes that reached the end (word) | ran past its piece and was sent on (byte) | timed out (byte) | most ticks between two services (byte)"""
import sys, os; sys.path[:0] = ['tools', 'fx_lab']; import build_sam as B
REC, LIST, NL, DESC, FROW, PRM, STUB = B.REC, B.LIST, B.NL, B.DESC, B.FROW, B.PRM, B.STUB; CC, CS, NE, EQ = B.CC, B.CS, B.NE, B.EQ
ORG, LISTA, LMAX = 0xE480, 0xE800, 0xF800; CNT = 0xF8E0; TMO = 200; MARG = 6; LVL = int(os.environ.get('LVL', 5)); MAXV = int(os.environ.get('MAXV', 0))          # LVL: the tick's interrupt level (Roland's own are all 6: they go first) | MAXV: chain voices at once
HZ = float(os.environ.get('HZ', 32000 * B.CAL))          # the REAL chip's sample rate: 33102 Hz (real unit 12-26: a 16 kHz sample came out 3.38 % sharp on four keys; Roland's own pitch word for its 32 kHz marker wave is 3DDE, not 4000 = the same 3.44 %). The emulator's wav writer says 32000: its files read 58 cents flat from now on, the unit is the truth
CHOPKEY = 36          # the 16 chop pads: keys 36-51 (the pads of an Akai, bank A)
TD = 0xF900          # diag=1: +0 the timer when the tick came in | +2 longest tick | +4 time inside all ticks, 32 bits (units of 0.4 us: the timer counts 2.5 MHz)
# STEPPING ASIDE (12-29): the tick runs with every interrupt held, and a MIDI byte waits 320 us at most. From about 12 voices up a tick is longer than that: a byte was lost, and Roland's answer to a lost byte is to silence EVERYTHING.
# So the tick looks at the serial port before each voice. A byte waiting: it notes where it is (RESUME), sets the timer to come back in 16 us (the regular time is kept in SAVE) and leaves; Roland takes the byte, the tick goes on.
RESUME, SAVE, YORG = 0xE1FA, 0xE1FC, 0xF940; YIELD = int(os.environ.get('YIELD', 1)); BACK = 40; GAP = 250; STP = 0xF930          # +0 where the count of the work stands (0 = nothing to do), +2 the sum so far, +4 places left
# THE CAP COUNTS WORK, NOT NOTES (12-29): a key an octave up needs twice the visits. A voice's speed = Roland's pitch (+8, the pitch hook in ROM keeps it fresh) x its factor (+6), high word: 3959 = 667 visits a second of 24 bytes; a new note adds them up from the
# newest voice to the oldest, and whoever does not fit under VISITS (or is one too many) ends at its next piece. Real unit: 10 pads = 0 late, 10 high keys = 159 late looks per 100 notes before this.
MID = 5600          # 16 kHz / 24 bytes = 8 voices, JSW's pick 12-29 (7000 = 10 voices, more late looks in rolls and chords)
VISITS = int(os.environ.get('VISITS', 0))
# A VOICE THAT STOPS FADES OUT (12-29): in the zero bytes the running sum stands still, so a voice that was pushed out left a frozen offset (up to 0.14, more than the note itself) until its key was let go. Now the chip's own level ramp takes it to 0:
# register 16 = target (high byte), speed (low byte). 0080 = 7.7 ms from full level (chip model)
HEAVY = float(os.environ.get('HEAVY', 1.35))          # at 3 ticks a ms: a voice this many times faster than the sample's own pitch counts one and a half times: its pieces are so short that it is the one that comes late (12-29: rolls and chords, all late looks were key 72)
CHUNK = int(os.environ.get('CHUNK', 6))
MISS = int(os.environ.get('MISS', 1))
FADE = int(os.environ.get('FADE', '80'), 16)
def aside(lab, card={}):
    w8 = lambda at: (at >> 8, at & 255); a = B.A(0x88, YORG); L = a.label; jmp = lambda n: a.raw(0x10, lab[n] >> 8, lab[n] & 255)
    L('yield'); a.mov_w_r_abs(RESUME, 1); a.raw(0x05, 0xCC, 0xF5); a.beq('y0'); a.raw(0x15, (CNT + 14) >> 8, (CNT + 14) & 255, 0x08); L('y0');          # a byte was lost all the same: count it
    a.raw(0x0D, 0xB2, 0x80); a.add_w_imm(0, BACK); a.cmp_w_imm(0, 2500); a.bcs('y1'); a.sub_w_imm(0, 2500); L('y1'); a.raw(0x0D, 0xB6, 0x90); jmp('ix')
    # CHK: R0 = when the next tick should come. Is that time over already? Then the timer would go a whole round (1 ms) first = late looks: come back in 100 us instead (Roland's own work gets a turn). Sets the timer. Uses R2, R3
    L('chk'); card.get('tpm') == 1 and a.bra('q2'); a.raw(0x0D, 0xB2, 0x82); a.mov_w_r_r(3, 2); a.raw(0xA8, 0x33); a.bcc('q1'); a.add_w_imm(3, 2500); L('q1'); a.cmp_w_imm(3, 1250); a.bcc('q2'); a.mov_w_r_r(0, 2); a.add_w_imm(0, GAP); a.cmp_w_imm(0, 2500); a.bcs('q2'); a.sub_w_imm(0, 2500); L('q2'); a.raw(0x0D, 0xB6, 0x90, 0x19)
    L('resume'); a.mov_w_abs_r(0, SAVE); a.raw(0x18, *w8(card.get('_yc', YORG)))
    a.raw(0x0D, 0xB2, 0x80); a.mov_w_r_abs(TD, 0); a.ldc_ep(0xA0); a.clr_w(5); a.mov_w_abs_r(1, RESUME); a.clr_w(0); a.mov_w_r_abs(RESUME, 0); a.raw(0x1D, NL >> 8, NL & 255, 0x71); a.bcs('r1'); jmp('done'); L('r1'); jmp('nb')          # at least one voice each time: it can never stand still
    if card.get('cap'):
        lend2 = card['lista'] + 2 * card.get('words', card['count']) + 2; shr = lambda r: a.raw(0xA8 + r, 0x1B)
        # A new note leaves STP = the end of the list. The tick then counts the work at its end, CHUNK voices at a time, newest first (12-29: all at once inside the note start held the interrupts 270 us with 18 voices
        # = a lost MIDI byte = Roland silences everything). R2 walks the list, R4 = the sum, R5 = places left, R3 = a record, R0:R1 = the product, R6 = how many more now
        L('steal'); a.mov_w_abs_r(2, STP); a.beq('sx'); a.raw(0x05, 0xCC, 0xF6); a.bne('sx'); a.raw(0x1D, *w8(NL), 0x72); a.bcs('sc'); a.mov_w_abs_r(2, NL); a.clr_w(4); a.mov_w_imm(5, card['maxv'] + 1); a.bra('s0')
        L('sc'); a.mov_w_abs_r(4, STP + 2); a.mov_w_abs_r(5, STP + 4)
        L('s0'); a.mov_w_imm(6, CHUNK)
        L('s1'); a.cmp_w_imm(2, LIST); a.beq('s4'); a.raw(0xBA, 0x83); a.raw(0xE3, 0x00, 0x04, 0x03); a.beq('s5'); a.w(0, 2, 3); a.cmp_w_imm(0, lend2); a.beq('s5')          # on its way out already: does not count
        a.sub_w_imm(5, 1); a.beq('s2'); a.w(0, 8, 3); a.raw(0xEB, 6, 0xA8); card.get('heavy') and (a.cmp_w_imm(0, card['heavy']), a.bcs('hv'), a.mov_w_r_r(1, 0), shr(1), a.add_w_r_r(0, 1), L('hv')); shr(0); shr(0); a.raw(0xAC, 0x20); a.cmp_w_imm(0, card['cap']); a.bcc('s3'); a.mov_w_r_r(4, 0); a.bra('s5')
        L('s2'); a.mov_w_imm(5, 1)
        L('s3'); a.mov_w_imm(0, lend2); a.sw(2, 3, 0); a.raw(0x15, (CNT + 11) >> 8, (CNT + 11) & 255, 0x08)
        L('s5'); a.sub_w_imm(6, 1); a.bne('s1'); a.mov_w_r_abs(STP + 2, 4); a.mov_w_r_abs(STP + 4, 5); a.bra('s6')
        L('s4'); a.clr_w(2)
        L('s6'); a.mov_w_r_abs(STP, 2)
        L('sx'); jmp('done2')
    return a.assemble(), dict(a.labels)
def auto(plan, tpm=0):
    """ticks a ms and the voice cap for this plan. Real unit 12-29, silent: 8 kHz / 24 bytes = 28 voices at 1 tick a ms (8976 visits a second, 100 %), 16 kHz / 24 = 12 voices at 3 ticks (7391 visits, 100 %, 2-8 late looks a second = small clicks), 14 were too many: 8 (10 worked, with more clicks). 16 kHz / 12 = 5, at 4 ticks"""
    v = plan['rate'] / plan['N']; t = tpm or (1 if v < 340 else 3 if v < 1200 else 4); return t, MAXV or max(4, min(28, int((9400 if t == 1 else MID if v < 1200 else 7000) / v)))
def engine(card, tpm=4, org=ORG, gap=3, pause=int(os.environ.get('PAUSE', 0)), diag=1):
    """card: bank, hi (high digit of the 64 K stretch), za (20-bit address of 100+ zero bytes in the bank), lista, count, n, fact"""
    a = B.A(0x88, org); L = a.label; N, hi, za, lista = card['n'], card['hi'], card['za'], card['lista']; lend = lista + 2 * card.get('words', card['count']); STEP = 2500 // tpm; FIRST = STEP // 2
    nops = lambda: [a.raw(0x00) for _ in range(gap)]; w8 = lambda at: (at >> 8, at & 255)
    def prio(r): a.raw(0x04, 0xFF, 0x8B); a.raw(0x60 + r, 0x01); a.raw(0x04, 0xF0, 0x50 + r); a.raw(0x04, LVL, 0x40 + r); a.raw(0x70 + r, 0x01)
    # ---- Roland starts a voice: R0 = Roland's record, R4 = voice, R5 = 0, EP = the chip, everything masked
    L('start'); a.raw(0x12, 0x4C); a.rec(); a.raw(0xE6, 0, 0xF0); a.beq('st0'); a.bsr('unl')          # it was a chain voice in the list (state 1 or 3): out of the list
    L('st0'); a.raw(0xE6, 0, 0x13); a.w(1, 0x26, 0); a.b(3, 0x2C, 0)
    a.raw(0x1D, *w8(DESC + 14), 0x71); a.j(NE, 's9'); a.raw(0x15, *w8(DESC + 12), 0x73); a.j(NE, 's9')          # the marker wave of card 0?
    a.si(0, 6, 1); a.mov_w_imm(3, lista); a.mov_w_imm(1, card['fact'])          # R3 = where its list starts, R1 = its pitch factor
    if card.get('cht'):          # CHOPS: a key in CHOPKEY .. +15 starts the sample at its own list entry, at the sample's own pitch (table: 4 bytes a pad = list pointer, pitch factor that undoes Roland's key pitch). Roland's record +30 = the key
        a.clr_w(2); a.b(2, 0x30, 0); a.sub_w_imm(2, CHOPKEY); a.cmp_w_imm(2, 16); a.bcc('nc'); a.shll_w(2); a.shll_w(2); a.add_w_imm(2, card['cht']); a.w(3, 0, 2); a.w(1, 2, 2); L('nc')
    a.w(2, 0, 3); a.sw(4, 6, 2); a.raw(0xAB, 0x09); a.sw(2, 6, 3); a.sw(6, 6, 1); a.w(2, 0x1C, 0); a.sw(8, 6, 2)
    a.sb(0xA, 6, 4); a.clr_w(2); a.sb(0xB, 6, 2); a.sw(0xC, 6, 2); a.mov_w_imm(2, (za + 64 - N) & 0xFFFF); a.sw(0xE, 6, 2)          # the piece it is in = the last N zero bytes (was za + 48: right for N = 24 and 16 only, with 12 every note was 'lost' once at its start)
   
    a.clr_w(3); a.mov_b_r_r(3, 4); a.shll_w(3); a.shll_w(3); a.add_w_imm(3, FROW); a.mov_w_imm(2, 0x0080); a.sw(0, 3, 2); a.sw(2, 3, 0)          # filter: Roland's own
    a.mov_b_imm(2, card['bank']); a.sb(0x1E, 5, 2); a.sb(0x1F, 5, 4)
    a.mov_b_imm(2, za >> 16); a.mov_w_imm(3, (za + 60) & 0xFFFF); a.sb(5, 5, 2); a.sw(6, 5, 3); nops()          # it starts 4 bytes before the end of the silent stretch ...
    a.mov_w_imm(3, (za + 63) & 0xFFFF); a.sb(0xD, 5, 2); a.sw(0xE, 5, 3); nops()
    a.mov_b_imm(2, hi); a.w(3, 4, 6); a.sb(9, 5, 2); a.sw(0xA, 5, 3); nops()                                          # ... and the chip jumps into the first piece by itself
    a.clr_w(2); a.sb(0x25, 5, 2); a.sw(0x26, 5, 2); nops(); a.sw(0x30, 5, 2); a.raw(0xE0, 0x21, 0xD0)                  # level 0, phase 0, the voice may not signal
    if not (YIELD and card.get('cap')): a.mov_w_abs_r(1, NL); a.cmp_w_imm(1, LIST + 2 * card.get('maxv', MAXV or 6)); a.bcs('cp'); a.mov_w_abs_r(3, LIST); a.mov_w_imm(2, lend + 2); a.sw(2, 3, 2); a.raw(0x15, *w8(CNT + 11), 0x08); L('cp')          # full house: the first voice in the list ends now
    a.mov_w_abs_r(1, NL); a.raw(0xD9, 0x96); a.raw(0xA9, 0x09); a.mov_w_r_abs(NL, 1); YIELD and card.get('cap') and a.mov_w_r_abs(STP, 1); a.raw(0x1D, *w8(CNT + 4), 0x08)
    a.raw(0xB7, 0x9B); prio(2); a.raw(0x04, 0xFE, 0x8B); a.bset_a8(0xB0, 6); a.raw(0xC7, 0x8B); a.raw(0x02, 0x4C); a.pjmp(0, 0x27E6)
    L('s9'); a.raw(0x02, 0x4C); a.b(1, 0x2C, 0); a.sb(5, 5, 1); a.pjmp(0, 0x27C8)
    L('unl'); a.mov_w_imm(1, LIST); L('u1'); a.raw(0x1D, *w8(NL), 0x71); a.bcc('u9'); a.raw(0xC9, 0x83); a.raw(0xAE, 0x73); a.bne('u1'); a.raw(0xA9, 0x0D)
    a.mov_w_abs_r(3, NL); a.raw(0xAB, 0x0D); a.mov_w_r_abs(NL, 3); a.raw(0xDB, 0x83); a.raw(0xD9, 0x93); L('u9'); a.raw(0x19)
    # ---- the tick
    L('isr'); a.raw(0x0C, 0x07, 0x00, 0x48, 0xB7, 0x9C, 0x04, 0x88, 0x8D); a.raw(0x12, 0x7F); a.raw(0xB7, 0x9B, 0x04, 0xFE, 0x8B, 0x05, 0xB1, 0xD6); YIELD and (a.mov_w_abs_r(0, RESUME), a.beq('nr'), a.raw(0x10, *w8(card.get('_yr', YORG))), L('nr'))
    a.raw(0x0D, 0xB6, 0x80); diag and a.mov_w_r_r(1, 0); a.add_w_imm(0, STEP); a.cmp_w_imm(0, 2500 - STEP // 2); a.bcs('oc'); a.mov_w_imm(0, FIRST); L('oc'); a.raw(0x18, *w8(card.get('_yc', YORG))) if YIELD and MISS and tpm >= 3 else a.raw(0x0D, 0xB6, 0x90); YIELD and a.mov_w_r_abs(SAVE, 0); diag and (a.raw(0x0D, 0xB2, 0x80), a.mov_w_r_abs(TD, 0), a.raw(0xA9, 0x30), a.bcc('e1'), a.add_w_imm(0, 2501), L('e1'), a.raw(0x1D, *w8(TD + 8), 0x70), a._br(0x23, 'e2'), a.mov_w_r_abs(TD + 8, 0), L('e2')); YIELD or a.raw(0xC7, 0x8B)          # the next tick: compare B moves on by a TPM-th of Roland's 1 ms round
    a.raw(0x1D, *w8(CNT + 2), 0x08); a.ldc_ep(0xA0); a.clr_w(5); a.mov_w_imm(1, LIST)
    L('lp'); a.raw(0x1D, *w8(NL), 0x71); a.j(CC, 'done'); YIELD and (a.raw(0x05, 0xCC, 0xF6), a.beq('nb'), a.raw(0x10, *w8(YORG)), L('nb')); a.raw(0xC9, 0x86); a.raw(0xE6, 0xC, 0x08); a.raw(0xE6, 0xC, 0x04, TMO); a.j(CC, 'tmo')
    a.raw(0xE6, 0xD, 0x16); a.beq('look'); a.raw(0xE6, 0xD, 0x0C); a.bra('lp')                                          # not due yet
    L('look'); a.b(4, 0xA, 6); a.sb(0x3E, 5, 4); a.tst_b_d8(5, 5); a.raw(0x00); a.raw(0x00); a.w(3, 0x3A, 5); a.mov_w_r_r(2, 3); a.raw(0xEE, 4, 0x33); a.cmp_w_imm(3, N); a.bcs('in1')
    a.raw(0xEE, 0xE, 0x32); a.cmp_w_imm(2, N); a.bcc('str'); a.raw(0xE6, 0xB, 0x13); a.bra('lp')                        # still in the piece before: fine
    L('str'); a.raw(0xE6, 0xB, 0x08); a.raw(0xE6, 0xB, 0x04, 3); a.bcs('lp'); a.j(0, 'lost')                              # in neither, three looks in a row: it ran away
    L('in1'); a.tst_b_d8(5, 5); a.raw(0x00); a.raw(0x00); a.w(3, 0x3A, 5); a.raw(0xEE, 4, 0x33); a.cmp_w_imm(3, N); a.bcc('lp')          # a second look must agree
    a.raw(0xE6, 0xB, 0x13); a.sb(1, 6, 3); a.raw(0xE6, 0, 0x04, 3); a.j(EQ, 'zin')          # +1 = how many bytes into the piece it already is
    a.w(2, 4, 6); a.sw(0xE, 6, 2); a.add_w_imm(2, N - 1); a.mov_b_imm(0, hi)
    L('wr'); a.sb(0xD, 5, 0); a.sw(0xE, 5, 2); nops(); a.mov_b_imm(0, hi)          # THE END of the piece it is in
    a.clr_w(3); a.b(3, 0xA, 6); a.shll_w(3); a.shll_w(3); a.raw(0xFB, *w8(FROW + 2), 0x83); a.raw(0xE3, 0x01, 0xF7); a.j(NE, 'last')          # Roland's voice is over (key let go and faded out): stop here
    a.w(3, 2, 6); L('rd'); a.cmp_w_imm(3, lend); (a.bcs('go'), a.bne('last'), a.mov_w_imm(3, lista + 2 * card['loop']), L('go')) if card.get('loop') else a.bcc('last');          # list over: a looped sample goes back to its loop piece (pointer exactly at the end; past the end = this voice must stop)
    a.raw(0xDB, 0x82); card.get('gt') and (a.cmp_w_imm(2, 0x100), a.bcc('pc'), a.shll_w(2), a.raw(0x1D, *w8(GACT), 0x22), a.w(3, 0, 2), a.j(0, 'rd'), L('pc')); a.raw(0xAB, 0x09); a.sw(2, 6, 3); a.sb(9, 5, 0); a.sw(0xA, 5, 2); nops(); a.sw(4, 6, 2)          # THE NEXT piece = the loop address
    L('srv'); a.b(3, 0xC, 6); a.raw(0x15, *w8(CNT + 10), 0x73); a._br(0x23, 'mx'); a.mov_b_r_abs(CNT + 10, 3); L('mx'); a.raw(0xE6, 1, 0x04, max(1, N // 4)); a.bcc('s0'); a.shlr_b(3); a.sub_b_imm(3, 1); a.bcc('sk'); L('s0'); a.raw(0xA3, 0x13); L('sk'); a.sb(0xD, 6, 3); a.raw(0xE6, 0xC, 0x13)          # looks can be skipped for half the ticks the last piece took, but only if this visit came early in its piece (a late visit would make the next one later still)
    a.raw(0x1D, *w8(CNT), 0x08); pause and (a.mov_w_imm(3, pause), L('pz'), a.dec_w(3), a.bne('pz')); a.j(0, 'lp')          # a look right after a write can read the written value (real chip): the 17 instructions from the last write to the next look are pause enough (pause > 0 adds counts)
    L('last'); FADE and (a.mov_w_imm(2, FADE), a.sw(0x16, 5, 2)); a.mov_b_imm(0, za >> 16); a.mov_w_imm(2, za & 0xFFFF); a.sb(9, 5, 0); a.sw(0xA, 5, 2); nops(); a.sw(4, 6, 2); a.si(0, 6, 3); a.bra('srv')          # after the last piece: into the zero bytes
    L('zin'); a.mov_b_imm(0, za >> 16); a.mov_w_imm(2, (za + 100) & 0xFFFF); a.sb(0xD, 5, 0); a.sw(0xE, 5, 2); nops(); a.raw(0x1D, *w8(CNT + 6), 0x08); a.bra('drop')          # it is there: it circles 100 zero bytes from now on
    L('tmo'); a.raw(0x15, *w8(CNT + 9), 0x08); a.bra('drop')                                                            # it stands (Roland stopped it): leave it
    L('lost'); a.tst_b_d8(5, 5); a.raw(0x00); a.raw(0x00); a.w(2, 0x3A, 5); a.b(0, 0x39, 5); a.and_b_imm(0, 0x0F)          # it ran past its piece (the visit came too late): where is it now?
    if diag and not card.get('gt'): a.push(0); a.clr_w(0); a.mov_b_abs_r(0, CNT + 8); a.cmp_b_imm(0, 8); a.bcc('lg'); a.shll_w(0); a.shll_w(0); a.b(3, 0xA, 6); a.raw(0xF0, *w8(TD + 16), 0x93); a.b(3, 0xC, 6); a.raw(0xF0, *w8(TD + 17), 0x93); a.w(3, 8, 6); a.raw(0xF8, *w8(TD + 18), 0x93); L('lg'); a.pop(0)
    a.raw(0x15, *w8(CNT + 8), 0x08); a.raw(0x1D, *w8(CNT + 12), 0x08); a.raw(0xE6, 0xB, 0x13); a.si(1, 6, N); a.raw(0xE6, 0, 0x04, 3); a.j(EQ, 'lz')
    a.mov_w_r_r(3, 2); a.sub_w_imm(3, 4); a.sw(0xE, 6, 3); a.add_w_imm(2, MARG); a.j(0, 'wr')          # its end = a few bytes ahead of where it is, then on as usual: the chip takes it into the next piece. Costs a click, not the note
    L('lz'); a.mov_w_r_r(3, 2); a.sub_w_imm(3, 4); a.sw(0xE, 6, 3); a.add_w_imm(2, MARG); a.sb(0xD, 5, 0); a.sw(0xE, 5, 2); nops(); a.j(0, 'lp')          # it was on its way to the zero bytes: same, the loop address already points there
    L('drop'); a.si(0, 6, 2); a.raw(0xA9, 0x0D); a.mov_w_abs_r(3, NL); a.raw(0xAB, 0x0D); a.mov_w_r_abs(NL, 3); a.raw(0xDB, 0x83); a.raw(0xD9, 0x93); a.j(0, 'lp')
    L('done'); YIELD and card.get('cap') and a.raw(0x10, *w8(card.get('_ys', YORG))); L('done2'); a.mov_w_abs_r(1, NL); a.cmp_w_imm(1, LIST); a.bne('ix'); YIELD or a.raw(0xB7, 0x9B, 0x04, 0xFE, 0x8B); a.bclr_a8(0xB0, 6); YIELD or a.raw(0xC7, 0x8B); L('ix')
    if diag:
        a.raw(0x0D, 0xB2, 0x80) if YIELD else a.raw(0xB7, 0x9B, 0x04, 0xFE, 0x8B, 0x0D, 0xB2, 0x80, 0xC7, 0x8B); a.raw(0x1D, *w8(TD), 0x30); a.bcc('d1'); a.add_w_imm(0, 2501); L('d1'); a.raw(0x1D, *w8(TD + 2), 0x70); a._br(0x23, 'd2'); a.mov_w_r_abs(TD + 2, 0)
        L('d2'); a.mov_w_abs_r(2, TD + 6); a.add_w_r_r(2, 0); a.mov_w_r_abs(TD + 6, 2); a.bcc('d3'); a.raw(0x1D, *w8(TD + 4), 0x08); L('d3')
    YIELD and a.raw(0xC7, 0x8B); a.raw(0x02, 0x7F, 0xC7, 0x8C, 0xCF, 0x88, 0x11, 0x19)
    return a.assemble(), dict(a.labels)
def chop_points(plan, n=16):
    """n start points for the pads, as piece numbers, in time order. Pad 1 = where the sound begins (not the silence before it). Then the clearest attacks
    (level up 6 dB or more inside 40 ms, 80 ms apart at least); if there are fewer than n, the longest stretch of SOUND without a point is halved until there are n. No point lies in silence.
    Each point then moves to the piece border close by where the PLAN's level is nearest zero: a pad starts from level 0, so that is where it starts without a click and without an offset."""
    import numpy as np; x, y, N, rate, M = np.asarray(plan['x'], float), np.asarray(plan['y'], float), plan['N'], plan['rate'], len(plan['starts']); h = max(1, rate // 400); w = 8
    e = np.sqrt(np.array([(x[i:i + 4 * h] ** 2).mean() for i in range(0, len(x) - 4 * h, h)]) + 1.0); loud = e > 0.05 * e.max(); F = len(e); first = int(np.argmax(loud)); pts = [max(0, first - 2)]
    q = np.zeros(F); q[w:F - w] = e[2 * w:] / e[:F - 2 * w]; cand = sorted(((min(q[f], 8.0) * e[f + w], f) for f in range(w, F - w) if q[f] >= 2 and loud[f + w] and q[f] == q[max(0, f - 32):f + 33].max()), reverse=True)
    for sc, f in cand:
        if len(pts) < n and all(abs(f - 2 - g) >= 32 for g in pts): pts.append(max(0, f - 2))
    cum = np.concatenate([[0], np.cumsum(loud)])
    while len(pts) < n:
        pts.sort(); gaps = [(cum[b] - cum[a], a, b) for a, b in zip(pts, pts[1:] + [F])]; g, a, b = max(gaps)
        if g < 32: break
        pts.append(int(np.searchsorted(cum, cum[a] + g // 2)))          # the frame in the middle of that stretch's sound
    out = []
    for f in sorted(pts):
        k0 = int(round(f * h / float(N))); ks = [k for k in range(max(out[-1] + 4 if out else 0, k0 - 6), min(M - 8, k0 + 3))]
        if ks: out.append(min(ks, key=lambda k: abs(y[k * N]) + (1e9 if not out and k else 0)) if out or k0 > 6 else 0)
    return out
# GRAINS: a plan with 'grains' (piece numbers where a grain begins, fx_lab/grain_plan.py) has a word 00gg in the list at the end of grain g. The engine then takes its next list pointer from the table GT[g]:
# the order of the grains is DATA in RAM and can be changed while it plays (stutter, scramble, backwards, freeze, loop). Every grain starts and ends at level 0 exactly, so any order is clean.
# TWO tables, GT and GT2, and one word that says which is live (both at E8xx: only its low byte ever changes, so the switch is one byte and the tick can never see half a pointer): write the idle table, then switch.
GT, GT2, GMETA, GLIST, GMAX = 0xE880, 0xE800, 0xE8E0, 0xE900, 48; GACT = GMETA + 12          # tables (48 words each) | 'GR', number of grains, 0, list pointer of the first grain, end pointer, address of the home table | the list
def order_table(plan, nxt, lista=GLIST):
    """nxt[g] = the grain that follows grain g (None = the end) -> the bytes of GT"""
    g, M = plan['grains'], len(plan['starts']); st = [lista + 2 * (k + i) for i, k in enumerate(g)]; lend = lista + 2 * (M + len(g)); return b''.join((lend + 2 if n is None else st[n]).to_bytes(2, 'big') for n in nxt)
def set_order(l, plan, nxt):
    now = l.read(0x88, GACT, 2); idle = GT2 if now[1] == (GT & 255) else GT; l.load(idle, order_table(plan, nxt)); l.poke(GACT + 1, idle & 255)
def home_order(plan): n = len(plan['grains']); return [i + 1 for i in range(n - 1)] + [plan.get('gloop')]
def card_of(plan, root=60, lista=LISTA, za=0x48, chop=None):
    if plan.get('grains'): return grain_card(plan, root, za, chop)
    """plan (chain_plan.py) -> the engine's card + the list bytes. root: the key that plays the sample at its own pitch"""
    import numpy as np; W = np.frombuffer(open('dumps/waves.bin', 'rb').read(), np.uint8); bank, win, st = plan['bank'], plan['win'], plan['starts']; zb = (bank << 20) + za
    assert not W[zb:zb + 104].any(), 'no zero bytes at %05X in bank %d' % (za, bank); assert all(p >> 16 == win and 0x100 <= (p & 0xFFFF) < 0xFF00 for p in st); assert lista + 2 * len(st) <= LMAX, 'list too long: %d pieces' % len(st)
    fact = int(round(0x8000 * B.CAL * plan['rate'] / HZ * 2 ** ((60 - root) / 12.0)))
    card = dict(bank=bank, hi=win, za=za, lista=lista, count=len(st), n=plan['N'], fact=fact); lst = b''.join((p & 0xFFFF).to_bytes(2, 'big') for p in st)
    if plan.get('loop'): card['loop'] = plan['loop']
    if chop is None: chop = int(os.environ.get('CHOP', 0))
    if chop:
        pts = plan.get('chops') or chop_points(plan); pts = (pts + [pts[-1]] * 16)[:16]; f60 = 0x8000 * B.CAL * plan['rate'] / HZ; card['cht'] = lista + len(lst); card['chops'] = pts
        lst += b''.join((lista + 2 * k).to_bytes(2, 'big') + min(0xFFFF, int(round(f60 * 2 ** ((60 - (CHOPKEY + i)) / 12.0)))).to_bytes(2, 'big') for i, k in enumerate(pts)); assert lista + len(lst) <= LMAX, 'no room for the chop table'
    return card, lst
def grain_card(plan, root, za, chop):
    import numpy as np; W = np.frombuffer(open('dumps/waves.bin', 'rb').read(), np.uint8); bank, win, st, g = plan['bank'], plan['win'], plan['starts'], plan['grains']; zb = (bank << 20) + za; assert not W[zb:zb + 104].any(); assert all(p >> 16 == win and 0x100 <= (p & 0xFFFF) < 0xFF00 for p in st) and len(g) <= GMAX and g[0] == 0
    f60 = 0x8000 * B.CAL * plan['rate'] / HZ; ends = set(k - 1 for k in g[1:] + [len(st)]); words = []; n = 0
    for k, p in enumerate(st):
        words.append(p & 0xFFFF)
        if k in ends: words.append(n); n += 1
    lst = b''.join(w.to_bytes(2, 'big') for w in words); at = lambda gr: GLIST + 2 * (g[gr] + gr); lend = GLIST + 2 * len(words); gt = order_table(plan, home_order(plan)); card = dict(bank=bank, hi=win, za=za, lista=GLIST, count=len(st), words=len(words), n=plan['N'], fact=int(round(f60 * 2 ** ((60 - root) / 12.0))), gt=GT, grains=g)
    if chop is None: chop = int(os.environ.get('CHOP', 1))
    if chop: pick = [round(i * len(g) / 16.0) for i in range(16)] if len(g) >= 16 else list(range(len(g))) + [len(g) - 1] * (16 - len(g)); card['cht'] = GLIST + len(lst); card['chops'] = [g[i] for i in pick]; lst += b''.join(at(q).to_bytes(2, 'big') + min(0xFFFF, int(round(f60 * 2 ** ((60 - (CHOPKEY + i)) / 12.0)))).to_bytes(2, 'big') for i, q in enumerate(pick))
    home = GLIST + len(lst); lst += gt; assert GLIST + len(lst) <= LMAX, 'grain list too long by %d bytes' % (GLIST + len(lst) - LMAX)
    card['head'] = (gt + bytes(2 * GMAX))[:2 * GMAX] + (b'GR' + bytes([len(g), 0]) + GLIST.to_bytes(2, 'big') + (lend + 2).to_bytes(2, 'big') + home.to_bytes(2, 'big') + bytes(2) + GT.to_bytes(2, 'big') + (sum(gt[i] << 8 | gt[i + 1] for i in range(0, len(gt), 2)) & 0xFFFF).to_bytes(2, 'big') + bytes(32))[:32]; return card, lst
def install(l, plan, root=60, tpm=4, chop=None, **kw):
    """load list + engine into the unit's (or the emulator's) RAM and point the two hooks at it. Any chain voice still playing is forgotten first."""
    card, lst = card_of(plan, root, chop=chop); tpm, card['maxv'] = auto(plan, tpm); card['tpm'] = tpm; code, lab = engine(card, tpm, **kw)
    if YIELD: card['heavy'] = int(HEAVY * plan['rate'] / plan['N'] * card['n'] * 8192 / HZ) if HEAVY and tpm == 3 else 0; card['cap'] = int((VISITS or (9000 if tpm == 1 else MID if plan['rate'] / plan['N'] < 1200 else 6000)) * card['n'] * 8192 / HZ / 4); code, lab = engine(card, tpm, **kw); q = aside(lab, card)[1]; card['_yr'], card['_ys'], card['_yc'] = q['resume'], q['steal'], q['chk']; code, lab = engine(card, tpm, **kw); far = aside(lab, card)[0]
    assert ORG + len(code) <= (GT2 if card.get('gt') else card['lista']), 'engine too long: %d' % len(code)
    for k in range(3): l.poke(PRM + 8 + k, 0)                      # hooks to the ROM engine while RAM changes
    l.load(REC, bytes(28 * 16)); l.poke(NL, LIST >> 8); l.poke(NL + 1, LIST & 255); l.poke(B.NPP, 0); l.load(CNT, bytes(16)); l.load(TD, bytes(64)); YIELD and (l.poke(RESUME, 0), l.poke(RESUME + 1, 0), l.load(YORG, far))
    l.load(card['lista'], lst); l.load(ORG, code); card.get('gt') and l.load(GT, card['head'])
    if l.read(0x88, ORG, len(code)) != code or l.read(0x88, card['lista'], len(lst)) != lst: raise SystemExit('engine or list does not read back')
    for k, name in ((0, 'start'), (1, 'isr')):
        at = lab[name]
        for o, v in ((11, 0x88), (12, at >> 8), (13, at & 255)): l.poke(STUB + 16 * k + o, v)
        l.poke(PRM + 8 + k, 1)
    return card, code, lab
def notes(l):
    b = l.read(0x88, CNT, 15); t = l.read(0x88, TD, 48); w = lambda i: b[i] << 8 | b[i + 1]; return dict(tick_came_late_us=round((t[8] << 8 | t[9]) * 0.4), lost_log=['voice %d, %d ticks since its service, pitch %04X' % (t[16 + 4 * i], t[17 + 4 * i], t[18 + 4 * i] << 8 | t[19 + 4 * i]) for i in range(min(8, b[8])) if any(t[16 + 4 * i:20 + 4 * i])], longest_tick_us=round((t[2] << 8 | t[3]) * 0.4), in_ticks_s=round(int.from_bytes(t[4:8], 'big') * 0.4e-6, 4), services=w(0), ticks=w(2), started=w(4), ended=w(6), lost=b[8], late=w(12), midi_lost=b[14], timed_out=b[9], most_ticks=b[10], cut_for_room=b[11])
if __name__ == '__main__':
    import pickle; p = pickle.load(open(sys.argv[1], 'rb')); card, lst = card_of(p); code, lab = engine(card); print('engine %d bytes at %04X-%04X, list %d bytes at %04X-%04X, card %s' % (len(code), ORG, ORG + len(code) - 1, len(lst), card['lista'], card['lista'] + len(lst) - 1, {k: (hex(v) if isinstance(v, int) else v) for k, v in card.items()}))
    import h8500; img = bytearray(0x10000); img[ORG:ORG + len(code)] = code; print(h8500.listing(bytes(img), 0, ORG, ORG + len(code)) if '-l' in sys.argv else '')
