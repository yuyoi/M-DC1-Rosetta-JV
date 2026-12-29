"""One voice stands still on one address of a wave ROM slot, silent, so the chip reads that slot 32000 times a second (half one of the one-byte wave ROM, docs/wiring_one_byte.png).
Loaded and started like ram_player.py, but it is over at once: the Roland keeps running and only voice 27 is busy, until the firmware needs that voice for a note.
  python tools/ram_stand.py      prints the code (ram_player.py --header writes it for the ESP)"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h8asm, ram_player as R
WHERE, DONE, ADDR = R.PAR + 4, R.PAR + R.P['done'], 0x1000               # WHERE = bank (address bits 20-23) in the high byte, voice number in the low byte (= it follows its own pitch); 0 = stop
def build(voice=27, pitch=0x4000):
    a = h8asm.Asm(0x88, R.CODE); L = a.label; bit = 1 << (voice & 15)
    chip = lambda reg, v: a.raw(0xED, reg, 0x07, v >> 8, v & 0xFF)
    def wait(name, n): a.mov_w_imm(4, n); L(name); a.dec_w(4); a.bne(name)
    a.mov_b_r_abs(R.SLEEP_SP + 3, 0); a.mov_b_imm_abs(DONE, 0)
    a.ldc_ep(0xA0); a.clr_w(5); a.raw(0xE5, 0x3E, 0x06, voice)
    def mask(off):
        for i in (0, 1):
            a.mov_w_abs_r(1, 0x2A40 + 2 * i); a.raw(0xA9, 0x15)
            if off and i == (voice < 16): a.and_w_imm(1, 0xFFFF & ~bit)
            a.mov_w_r_d8(2 * i, 5, 1)
        a.tst_b_d8(0, 5)
    mask(True)
    for r in (0x16, 0x18, 0x32, 0x34, 0x36, 0x10, 0x12, 0x14, 0x1A): chip(r, 0)                # no volume at all
    for r in (0x05, 0x09, 0x0D): a.raw(0xE5, r, 0x06, 0); chip(r + 1, ADDR)                    # start = loop = end
    chip(0x1C, 0x5000)
    a.mov_w_abs_r(1, WHERE); a.mov_w_r_d8(0x1E, 5, 1); a.cmp_w_imm(1, 0); a.beq('stop')
    chip(0x10, pitch)
    L('stop')
    mask(False); wait('w2', 120)
    for r in (0x25, 0x29, 0x2D): a.raw(0xE5, r, 0x06, 0); chip(r + 1, 0)
    a.mov_b_imm_abs(DONE, 0xD0)
    a.raw(0x5F, R.SLEEP_SP >> 8, R.SLEEP_SP & 0xFF); a.mov_w_r_abs(R.TCB, 7)
    a.raw(0xC7, 0x8B, 0x02, 0x7F, 0xC7, 0x8C, 0xCF, 0x88, 0x11, 0x19)
    return a.assemble()
if __name__ == '__main__':
    import h8500; code = build(); img = bytearray(0x890000); img[0x880000 + R.CODE:0x880000 + R.CODE + len(code)] = code; d = h8500.Dis(bytes(img), 0x88); pc = R.CODE
    while pc < R.CODE + len(code): t, n = d.dis(pc); print('%04X  %s' % (pc, t)); pc += n
    print(len(code), 'bytes')
