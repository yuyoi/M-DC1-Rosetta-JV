"""Play sound the ESP streams in, with code that lives in the M-DC1's RAM (no ROM burn, gone after a power cycle).

The RTOS keeps each sleeping task's stack pointer in RAM (0x88:003E + 2 * task). Task 2 (MIDI in) always sleeps with SP = 06FC and wakes at every MIDI byte.
So: POKE code + a made-up stack frame at xxFC, then POKE one byte, the high half of that SP. The wake-up "returns" into our code; at the end it returns through the real frame.
Player: interrupts off, UART at 312500 / (bb + 1); every byte that comes in goes straight into a voice, so the ESP's clock is the sample clock. No byte for ~20 ms = the end.
A byte is a signed 8-bit sample with its halves swapped (the chip takes the top 4 bits first, see encode), so the H8 does no arithmetic at all.

  python tools/ram_player.py [--header]     prints the code, or writes firmware/mdc1_panel/player_code.h"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h8asm, h8500
TASK, SLEEP_SP, PAGE = 2, 0x06FC, 0xFA                 # frame at FAFC, after our backend's RAM (F800-F8FF)
TCB = 0x3E + 2 * TASK
FRAME, PAR, CODE = PAGE << 8 | SLEEP_SP & 0xFF, 0xFA00, 0xFB20
# parameters / results, bytes at PAR
P = dict(brr=0, voice=1, level=2, pan=3, cutoff=4, done=6, errors=7, count=8)      # cutoff and count are words
# The same byte goes to the top 4 bits (low half) and the next 8 (whole byte), so its low half shows up once more below the 8 bits: a tiny offset, always known.
VALUE = [((h := b & 15) - (h > 7) * 16) * 16 + b / 16 for b in range(256)]             # what byte b means to the chip, in 8-bit steps
def encode(x):
    """numpy floats -1..1 -> the bytes for the wire, nearest value the chip can get"""
    import numpy as np
    o = np.argsort(VALUE, kind='stable'); v = np.array(VALUE)[o]; t = np.clip(np.asarray(x, float), -1, 1) * 127; i = np.clip(np.searchsorted(v, t), 1, 255)
    return bytes(o[np.where(t - v[i - 1] < v[i] - t, i - 1, i)].astype(np.uint8).tolist())
def build(voice=27, brr=0, level=0x40, pan=0x40, cutoff=0, damp=0x50):
    a = h8asm.Asm(0x88, CODE); L = a.label; bit = 1 << (voice & 15)
    chip = lambda reg, v: a.raw(0xED, reg, 0x07, v >> 8, v & 0xFF)                     # MOV.W #v, @(reg, R5), R5 = 0 with EP = A0
    def wait(name, n): a.mov_w_imm(4, n); L(name); a.dec_w(4); a.bne(name)
    a.mov_b_r_abs(SLEEP_SP + 3, 0)                                                     # the event number the kernel handed us belongs in the real frame
    a.mov_b_imm_abs(PAR + P['done'], 0); a.clr_b_abs(PAR + P['errors'])
    a.mov_b_imm_a8(0x8A, 0)                                                            # LEDs dark, the scan stands still
    a.ldc_ep(0xA0); a.clr_w(5); a.clr_w(2)
    a.raw(0xE5, 0x3E, 0x06, voice)                                                     # select the voice
    def mask(off):                                                                     # the stock mask (2A40, inverted) with our voice off or on
        for i in (0, 1):
            a.mov_w_abs_r(1, 0x2A40 + 2 * i); a.raw(0xA9, 0x15)
            if off and i == (voice < 16): a.and_w_imm(1, 0xFFFF & ~bit)
            a.mov_w_r_d8(2 * i, 5, 1)
        a.tst_b_d8(0, 5)                                                               # a read makes it count
    mask(True)
    L('txw')
    a.btst_a8(0xCC, 7); a.beq('txw'); wait('w1', 1200)                                  # the stock byte on its way out leaves first
    for r in (0x05, 0x09, 0x0D): a.raw(0xE5, r, 0x06, 0); chip(r + 1, 0x1000)          # start = loop = end, an empty place (C01000 on this unit)
    chip(0x10, 0); chip(0x12, 0); chip(0x14, 0); chip(0x1E, 0x0C00); chip(0x1C, damp << 8); chip(0x1A, (cutoff >> 7) << 8)
    mask(False); wait('w2', 120)
    chip(0x32, 0); chip(0x34, 0); chip(0x36, cutoff); chip(0x16, level << 9); chip(0x18, 0xFE00); chip(0x12, pan << 8 | pan)
    chip(0x32, level << 8); chip(0x34, 0x7F00)
    a.mov_b_imm_a8(0xC9, brr); a.mov_b_a8_r(0, 0xCD)
    for b in (6, 5, 4, 3): a.bclr_a8(0xCC, b)
    wait('w4', 100); a.mov_b_imm(0, 0xA5); a.mov_b_r_a8(0xCB, 0); a.bclr_a8(0xCC, 7)   # "I'm listening", at the new speed: without it the ESP sends nothing
    a.clr_w(1); a.clr_w(3); a.mov_w_imm(4, 0xFFFF)
    L('poll')
    a.btst_a8(0xCC, 6); a.bne('got')
    a.dec_w(4); a.bne('poll'); a.bra16('end')
    L('got')
    a.mov_b_a8_r(0, 0xCD); a.bclr_a8(0xCC, 6)
    for i in range(3): a.mov_b_r_d8((0x25 if cutoff else 0x29) + i, 5, (0, 0, 1)[i])   # the sample: before the filter, or straight after it (cutoff 0, no treble lost)
    a.inc_w(2); a.bne('g1'); a.inc_w(3)                                                # R3:R2 = how many
    L('g1')
    a.mov_w_imm(4, 8000)
    a.mov_b_a8_r(0, 0xCC); a.and_b_imm(0, 0x38); a.beq('poll')
    a.inc_b_abs(PAR + P['errors'])                                                     # too late, or a damaged byte: note it and go on
    for b in (5, 4, 3): a.bclr_a8(0xCC, b)
    a.bra('poll')
    L('end')
    chip(0x16, 0); chip(0x18, 0); chip(0x32, 0); chip(0x34, 0); chip(0x36, 0)
    for r in (0x25, 0x29, 0x2D): a.raw(0xE5, r, 0x06, 0); chip(r + 1, 0)
    a.mov_b_imm_a8(0xC9, 9); wait('w3', 60); a.mov_b_a8_r(0, 0xCD)
    for b in (6, 5, 4, 3): a.bclr_a8(0xCC, b)
    a.mov_w_r_abs(PAR + P['count'], 3); a.mov_w_r_abs(PAR + P['count'] + 2, 2); a.mov_b_imm_abs(PAR + P['done'], 0xD0)
    a.raw(0x5F, SLEEP_SP >> 8, SLEEP_SP & 0xFF); a.mov_w_r_abs(TCB, 7)                 # the real frame, and back into it the way 0:067C does
    a.raw(0xC7, 0x8B, 0x02, 0x7F, 0xC7, 0x8C, 0xCF, 0x88, 0x11, 0x19)
    code = a.assemble()
    frame = b''.join(w.to_bytes(2, 'big') for w in (0xFE,) + (0,) * 7 + (0x88, 0x0700, 0x88, CODE))      # BR, R0-R6, EP, SR, CP, PC
    return a, {CODE: code, FRAME: frame, PAR: bytes(12)}, (TCB, PAGE)
def listing():
    a, parts, _ = build(); code = parts[CODE]; img = bytearray(0x890000); img[0x880000 + CODE:0x880000 + CODE + len(code)] = code; d = h8500.Dis(bytes(img), 0x88); pc = CODE
    while pc < CODE + len(code): t, n = d.dis(pc); lab = [k for k, v in a.labels.items() if v == pc]; print('%s%04X  %s' % (lab[0] + ':\n' if lab else '', pc, t)); pc += n
    print(len(code), 'bytes of code')
def header():
    import ram_stand; _, parts, (at, v) = build(); parts = {**parts, 'STAND': ram_stand.build()}; o = ['// Made by tools/ram_player.py --header. Our own code for the M-DC1\'s RAM, not Roland\'s.', '#pragma once', '#include <stdint.h>', 'namespace player {']
    for n, k in (('CODE', CODE), ('FRAME', FRAME), ('STAND', 'STAND')): o += ['constexpr uint16_t %s_AT = 0x%04X;' % (n, CODE if k == 'STAND' else k), 'static const uint8_t %s[] = {%s};' % (n, ', '.join('0x%02X' % b for b in parts[k]))]
    o += ['constexpr uint16_t PAR = 0x%04X, SP_AT = 0x%04X, SP_ASLEEP = 0x%04X; constexpr uint8_t SP_OURS = 0x%02X;' % (PAR, at, SLEEP_SP, v), '}  // namespace player', '']
    open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'firmware', 'mdc1_panel', 'player_code.h'), 'w', newline='\n').write('\n'.join(o))
if __name__ == '__main__': header() if '--header' in sys.argv else listing()
