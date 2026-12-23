"""Backend v2 for the M-DC1 firmware: the ESP32 owns the front panel, reads/writes RAM and reads the wave ROMs, all over the MIDI UART.

  python -I tools/build_backend.py            -> build/mdc1_backend_be.bin (H8 order), build/mdc1_backend_t48.bin (for the T48)

SysEx, manufacturer ID 7D (non-commercial), all data bytes 00-7F. aaaa = 0x88:aaaa sent as 4 nibbles.
  PEEK   F0 7D 02 a3 a2 a1 a0 nn F7            nn <= 30h      reply F0 7D 02 {hi lo}*nn F7     (no reply = queue busy, ask again)
  POKE   F0 7D 03 a3 a2 a1 a0 vh vl F7                        no reply (PEEK it back to check)
  KEY    F0 7D 05 kk F7                        sent by us:    kk = button 0-5 / 8-13, +40h when pressed. Only while the panel is taken over
  WAVE   F0 7D 07 a5 a4 a3 a2 a1 a0 nn F7      nn blocks of 56 wave ROM bytes from a 24-bit address, nn = 0 stops
         reply per block: F0 7D 07 seq {msbs d0..d6}*8 sum F7   (msbs bit i = top bit of d_i, sum = the 64 packed bytes & 7F)
  FAST   F0 7D 08 a5 a4 a3 a2 a1 a0 nn bb F7   (v2) nn blocks of 128 wave ROM bytes, sent as raw 8-bit bytes at 312500 / (bb + 1) baud, bb = 0-F
         block: A5 5A seq {128 bytes} s1 s1 s2 s2   s1 = 16-bit sum of the bytes, s2 = 16-bit sum of the running s1, high byte first.
         The UART goes back to 31250 by itself after nn blocks. Meanwhile (about 4.3 ms per block at bb = 0) every interrupt waits, the panel LEDs are
         dark, and whatever hangs on MIDI IN / OUT hears noise or is not heard. The ESP must be silent until the last block is in, plus 4 ms.
Panel takeover = POKE these (see the MAP below):
  HOLD   non-zero = the ESP has the buttons. Counts down about once per 0.24 s, so the ESP must refresh it: if the ESP dies the stock panel returns.
  INJ0/1 while taken over, the buttons the Roland code sees (bit n = button n / 8+n): lets the ESP press the original buttons
  LEDON  non-zero (with HOLD) = LEDs and digits come from LEDBUF (8 words, same layout as the stock 0x88:248A buffer)
Hooks: 0:0299 boot (clears our RAM, it is battery backed), 0:0823 MIDI in, 0:087C MIDI out empty, 0:0950 panel timer, 0:09EA button scan, 0:0A25 + 0:0A49 LEDs.
Our messages never interleave with the firmware's: we start only between its messages, and it waits for ours (it hands over one byte at a time and
waits for the interrupt). R0-R3 pointers use DP (0x88), R4/R5 use EP.
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h8asm, h8500

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SRC = os.path.join(ROOT, 'dumps', 'mdc1_ic10_be.bin')
OUT = os.path.join(ROOT, 'build')

CODE_PAGE, CODE_ORG = 4, 0x4000
BASE = 0xF800                      # scratch RAM in page 0x88: not touched by the stock firmware in the emulator, NOT yet confirmed on the unit
ST, CMD, ARG = BASE + 0, BASE + 2, BASE + 3
TXLEN, TXPOS, MAGIC, VER = BASE + 0x0B, BASE + 0x0C, BASE + 0x0D, BASE + 0x0E
HOLD, LEDON, INJ, HDIV = BASE + 0x10, BASE + 0x11, BASE + 0x12, BASE + 0x14
KRAW, KCNT, KSTB = BASE + 0x16, BASE + 0x18, BASE + 0x1A         # 2 bytes each, one per button column
STKB, KHEAD, KTAIL = BASE + 0x1C, BASE + 0x1D, BASE + 0x1E       # STKB: the stock firmware is inside a SysEx (counts down as a safety)
SAVE0 = BASE + 0x20
WHI, WLO, WCNT, WFILL, WSEQ, WPTR = BASE + 0x24, BASE + 0x26, BASE + 0x28, BASE + 0x29, BASE + 0x2A, BASE + 0x2C
FCNT, FBRR, FBLOCK, STOCK_BRR = BASE + 0x2E, BASE + 0x2F, 128, 9
KRING = BASE + 0x30                                              # 8 button events
TXBUF, LEDBUF = BASE + 0x40, BASE + 0xC0                         # 80h bytes, 8 words
VERSION, MAXN, IDLE, DEB = 2, 0x30, 0xF9, 4                      # IDLE = "nothing pending" mark in the stock byte slot 0x88:233A


def build():
    a = h8asm.Asm(CODE_PAGE, CODE_ORG)
    L = a.label

    # ------------------------------------------------------------ boot hook: our RAM is battery backed, so start clean every time
    L('init')
    a.push(0); a.push(1)
    a.mov_w_imm(1, BASE)
    a.clr_w(0)
    L('init_l')
    a.mov_b_r_ind(1, 0, inc=True)
    a.cmp_w_imm(1, BASE + 0x100); a.bcs('init_l')
    a.mov_b_imm_abs(VER, VERSION); a.mov_b_imm_abs(MAGIC, 0xA5)
    a.pop(1); a.pop(0)
    a.pjmp(0, 0x5DCE)                                        # the routine the hooked PJSR was calling, it returns to the boot code

    # ------------------------------------------------------------ RX hook
    L('rx')
    a.cmp_b_imm(0, 0xF0); a.bne('rx_nf0')
    a.mov_b_imm_abs(ST, 1); a.bra('rx_done')
    L('rx_nf0')
    a.cmp_b_imm(0, 0xF7); a.beq('rx_end')
    a.cmp_b_imm(0, 0x80); a.bcs('rx_data')
    a.clr_b_abs(ST); a.bra('rx_done')                        # any other status byte aborts
    L('rx_data')
    a.clr_w(1); a.mov_b_abs_r(1, ST)                         # byte loads leave the high byte alone: clear it, R1 is an index
    a.cmp_b_imm(1, 0); a.beq('rx_done')
    a.cmp_b_imm(1, 1); a.bne('rx_n1')
    a.cmp_b_imm(0, 0x7D); a.beq('rx_adv')
    a.clr_b_abs(ST); a.bra('rx_done')
    L('rx_n1')
    a.cmp_b_imm(1, 0x0B); a.bcc('rx_done')                   # more than 9 bytes after 7D: ignore the rest
    a.mov_b_r_idx(BASE, 1, 0)                                # @(BASE+ST) = byte
    L('rx_adv')
    a.inc_b_abs(ST)
    L('rx_done')
    a.mov_w_abs_r(1, 0x2228)                                 # displaced original instruction
    a.pjmp(0, 0x0827)

    L('rx_end')
    a.mov_b_abs_r(1, ST); a.clr_b_abs(ST)
    a.mov_b_abs_r(2, CMD)
    a.cmp_b_imm(2, 2); a.bne('rx_e3')
    a.cmp_b_imm(1, 8); a.bne('rx_done')
    a.bra16('peek')
    L('rx_e3')
    a.cmp_b_imm(2, 3); a.bne('rx_e7')
    a.cmp_b_imm(1, 9); a.bne('rx_done')
    a.bra16('poke')
    L('rx_e7')
    a.cmp_b_imm(2, 7); a.bne('rx_e8')
    a.cmp_b_imm(1, 0x0A); a.bne('rx_no')
    a.bra16('wave')
    L('rx_e8')
    a.cmp_b_imm(2, 8); a.bne('rx_no')
    a.cmp_b_imm(1, 0x0B); a.bne('rx_no')
    a.bra16('wave')
    L('rx_no')
    a.bra16('rx_done')

    def addr_to_r2(first=0):                                 # R2 = (a3<<12)|(a2<<8)|(a1<<4)|a0 ; clobbers R3
        a.clr_w(2)
        for i in range(4):
            if i:
                for _ in range(4): a.shll_w(2)
            a.clr_w(3); a.mov_b_abs_r(3, ARG + first + i); a.and_w_imm(3, 0x000F); a.add_w_r_r(2, 3)

    # ------------------------------------------------------------ POKE
    L('poke')
    a.mov_w_r_abs(SAVE0, 0)                            # keep R0 (the received 0xF7) for the original code
    addr_to_r2()
    a.clr_w(3); a.mov_b_abs_r(3, ARG + 4); a.and_w_imm(3, 0x000F)
    for _ in range(4): a.shll_w(3)
    a.clr_w(4); a.mov_b_abs_r(4, ARG + 5); a.and_w_imm(4, 0x000F); a.add_w_r_r(3, 4)
    a.mov_b_r_ind(2, 3)                                      # @R2 = R3 (R2 is a DP pointer)
    a.mov_w_abs_r(0, SAVE0)
    a.bra16('rx_done')

    # ------------------------------------------------------------ WAVE and FAST: remember what to read, the pump does the work
    L('wave')
    a.mov_w_r_abs(SAVE0, 0)
    a.clr_b_abs(WCNT); a.clr_b_abs(FCNT)
    a.mov_b_abs_r(1, ARG); a.and_b_imm(1, 0x0F)
    for _ in range(4): a.shll_b(1)
    a.mov_b_abs_r(2, ARG + 1); a.and_b_imm(2, 0x0F); a.or_b_r_r(1, 2)
    a.mov_b_r_abs(WHI, 1)
    addr_to_r2(2)
    a.mov_w_r_abs(WLO, 2)
    a.clr_b_abs(WSEQ)
    a.mov_b_abs_r(1, ARG + 6)
    a.cmp_b_imm_abs(CMD, 8); a.beq('wave_f')
    a.mov_b_r_abs(WCNT, 1); a.bra('wave_x')
    L('wave_f')
    a.mov_b_abs_r(2, ARG + 7); a.and_b_imm(2, 0x0F); a.mov_b_r_abs(FBRR, 2)
    a.mov_b_r_abs(FCNT, 1)
    L('wave_x')
    a.mov_w_abs_r(0, SAVE0)
    a.bra16('rx_done')

    # ------------------------------------------------------------ PEEK
    L('peek')
    a.mov_w_r_abs(SAVE0, 0)
    a.tst_b_abs(WFILL); a.bne('peek_no')                     # the buffer is being filled with a wave block
    a.mov_b_abs_r(1, TXPOS); a.mov_b_abs_r(4, TXLEN); a.cmp_b_r_r(1, 4)   # busy while pos < len
    a.bcc('peek_go')
    L('peek_no')
    a.bra16('peek_bye')
    L('peek_go')
    addr_to_r2()
    a.mov_b_abs_r(4, ARG + 4)                                # R4 = byte count (R3 = output pointer: R0-R3 use DP, R4/R5 would use EP)
    a.cmp_b_imm(4, MAXN + 1); a.bcs('peek_n')
    a.mov_b_imm(4, MAXN)
    L('peek_n')
    a.mov_w_imm(3, TXBUF)
    for v in (0xF0, 0x7D, 0x02):
        a.mov_b_imm(1, v); a.mov_b_r_ind(3, 1, inc=True)
    L('peek_loop')
    a.cmp_b_imm(4, 0); a.beq('peek_end')
    a.mov_b_ind_r(1, 2, inc=True)                            # R1 = @R2+
    a.mov_b_r_r(5, 1)
    for _ in range(4): a.shlr_b(5)
    a.mov_b_r_ind(3, 5, inc=True)
    a.and_b_imm(1, 0x0F); a.mov_b_r_ind(3, 1, inc=True)
    a.sub_b_imm(4, 1)
    a.bra('peek_loop')
    L('peek_end')
    a.mov_b_imm(1, 0xF7); a.mov_b_r_ind(3, 1, inc=True)
    a.sub_w_imm(3, TXBUF)
    a.mov_b_r_abs(TXLEN, 3)                                  # low byte of R3 = length (< 0x80)
    a.clr_b_abs(TXPOS)
    L('peek_bye')
    a.mov_w_abs_r(0, SAVE0)
    a.bra16('rx_done')

    # ------------------------------------------------------------ pump (panel timer, about 1100 times a second, BR = 0xFE)
    L('pump')
    a.cmp_b_imm_abs(MAGIC, 0xA5); a.beq('pump_on'); a.bra16('pump_out')
    L('pump_on')
    a.inc_b_abs(HDIV); a.bne('pump_h')                       # every 256 passes
    a.tst_b_abs(HOLD); a.beq('pump_h')
    a.dec_b_abs(HOLD)
    L('pump_h')
    a.tst_b_abs(STKB); a.beq('pump_s')
    a.dec_b_abs(STKB)
    L('pump_s')
    a.mov_b_abs_r(1, TXPOS); a.mov_b_abs_r(2, TXLEN); a.cmp_b_r_r(1, 2); a.bcc('pump_free')
    a.bra16('pump_kick')
    L('pump_free')
    a.tst_b_abs(WFILL); a.beq('pump_key'); a.bra16('pump_fill')
    L('pump_key')
    a.tst_b_abs(FCNT); a.beq('pump_k'); a.bra16('fast')
    L('pump_k')
    a.clr_w(1); a.mov_b_abs_r(1, KTAIL); a.mov_b_abs_r(2, KHEAD); a.cmp_b_r_r(1, 2); a.beq('pump_wave')
    a.mov_b_idx_r(2, KRING, 1); a.inc_w(1); a.and_b_imm(1, 7); a.mov_b_r_abs(KTAIL, 1)
    a.mov_w_imm(3, TXBUF)
    for v in (0xF0, 0x7D, 0x05): a.mov_b_imm(1, v); a.mov_b_r_ind(3, 1, inc=True)
    a.mov_b_r_ind(3, 2, inc=True); a.mov_b_imm(1, 0xF7); a.mov_b_r_ind(3, 1, inc=True)
    a.clr_b_abs(TXPOS); a.mov_b_imm_abs(TXLEN, 5)
    a.bra16('pump_kick')
    L('pump_wave')
    a.tst_b_abs(WCNT); a.bne('pump_w1'); a.bra16('pump_out')
    L('pump_w1')
    a.dec_b_abs(WCNT)
    a.mov_w_imm(3, TXBUF)
    for v in (0xF0, 0x7D, 0x07): a.mov_b_imm(1, v); a.mov_b_r_ind(3, 1, inc=True)
    a.mov_b_abs_r(1, WSEQ); a.and_b_imm(1, 0x7F); a.mov_b_r_ind(3, 1, inc=True); a.inc_b_abs(WSEQ)
    a.mov_w_r_abs(WPTR, 3); a.mov_b_imm_abs(WFILL, 8)
    a.bra16('pump_out')

    L('pump_fill')                                           # one group of 7 wave bytes per pass, read the way the stock 0:BEC4 does
    a.ldc_ep(0xA0); a.clr_w(5)                               # EP is restored by the interrupt's own exit code
    a.mov_w_abs_r(3, WPTR); a.inc_w(3)
    a.mov_w_abs_r(1, WLO); a.clr_w(2); a.mov_b_imm(4, 7)
    L('wf_byte')
    a.mov_b_abs_r(0, WHI); a.mov_b_r_d8(0x21, 5, 0); a.mov_w_r_d8(0x22, 5, 1)
    a.mov_b_imm(0, 0x40)
    L('wf_poll')
    a.tst_b_d8(0x3C, 5); a.bpl('wf_rdy')
    a.sub_b_imm(0, 1); a.bne('wf_poll')
    L('wf_rdy')
    a.mov_b_d8_r(0, 0x3F, 5)
    a.shlr_b(2)
    a.tst_b(0); a.bpl('wf_low')
    a.or_b_imm(2, 0x40); a.and_b_imm(0, 0x7F)
    L('wf_low')
    a.mov_b_r_ind(3, 0, inc=True)
    a.inc_w(1); a.bne('wf_nc'); a.inc_b_abs(WHI)
    L('wf_nc')
    a.sub_b_imm(4, 1); a.bne('wf_byte')
    a.mov_w_r_abs(WLO, 1)
    a.mov_w_abs_r(1, WPTR); a.mov_b_r_ind(1, 2)              # the 7 top bits go in front of the group
    a.mov_w_r_abs(WPTR, 3)
    a.dec_b_abs(WFILL); a.beq('wf_done'); a.bra16('pump_out')
    L('wf_done')
    a.mov_w_imm(1, TXBUF + 4); a.clr_w(2)
    L('wf_sum')
    a.mov_b_ind_r(0, 1, inc=True); a.add_b_r_r(2, 0)
    a.cmp_w_imm(1, TXBUF + 68); a.bcs('wf_sum')
    a.and_b_imm(2, 0x7F); a.mov_b_r_ind(1, 2, inc=True)
    a.mov_b_imm(0, 0xF7); a.mov_b_r_ind(1, 0, inc=True)
    a.clr_b_abs(TXPOS); a.mov_b_imm_abs(TXLEN, 70)

    L('pump_kick')                                           # a message is waiting: start it if the stock transmitter is between messages
    a.tst_b_abs(STKB); a.bne('pump_out')
    a.mov_b_a8_r(1, 0xCA); a.btst_b(1, 7); a.bne('pump_out')            # SCR.TIE set: ours is running, or a stock byte is on its way
    a.mov_b_abs_r(1, 0x233A)
    a.cmp_b_imm(1, IDLE); a.beq('pump_start')
    a.cmp_b_imm(1, 0); a.bne('pump_out')                     # 0 = the value the stock task leaves at boot
    L('pump_start')
    a.mov_b_imm_abs(0x233A, IDLE); a.clr_b_abs(0x2338)       # the stock running status is void after our SysEx
    a.bset_a8(0xCA, 7)
    L('pump_out')
    a.mov_b_abs_r(0, 0x24BF)                                 # displaced original instruction
    a.pjmp(0, 0x0954)

    # ------------------------------------------------------------ FAST: the whole burst in one go, interrupts are off in here (timer interrupt, BR = 0xFE)
    def wait(name, n):                                       # n * about 11 CPU states (1.1 us each at 10 MHz), more with a slow ROM
        a.mov_w_imm(0, n); L(name); a.dec_w(0); a.bne(name)
    L('fast_no')
    a.bra16('pump_out')
    L('fast')
    a.tst_b_abs(STKB); a.bne('fast_no')                      # the stock firmware is inside a message: next pass
    a.btst_a8(0xCA, 7); a.bne('fast_no')                     # its byte is still waiting
    a.btst_a8(0xCC, 6); a.bne('fast_no')                     # a received byte has not been picked up
    a.mov_b_imm_a8(0x8A, 0)                                  # LEDs dark: the scan stands still, one column must not stay lit
    a.ldc_ep(0xA0); a.clr_w(5)
    wait('f_w1', 1200)                                       # the last slow byte leaves (0.32 ms), the ESP changes speed
    a.mov_b_abs_r(0, FBRR); a.mov_b_r_a8(0xC9, 0)
    wait('f_w2', 60)
    a.mov_b_abs_r(4, WHI); a.mov_w_abs_r(1, WLO)             # R4:R1 = wave address
    L('f_block')
    a.mov_b_imm(0, 0xA5); a.jsr('f_tx'); a.mov_b_imm(0, 0x5A); a.jsr('f_tx'); a.mov_b_abs_r(0, WSEQ); a.jsr('f_tx'); a.inc_b_abs(WSEQ)
    a.clr_w(2); a.clr_w(3); a.mov_w_imm(6, FBLOCK)
    L('f_byte')
    a.mov_b_r_d8(0x21, 5, 4); a.mov_w_r_d8(0x22, 5, 1)
    a.mov_w_imm(0, 0x40)
    L('f_poll')
    a.tst_b_d8(0x3C, 5); a.bpl('f_rdy')
    a.dec_w(0); a.bne('f_poll')
    L('f_rdy')
    a.clr_w(0); a.mov_b_d8_r(0, 0x3F, 5)
    a.add_w_r_r(2, 0); a.add_w_r_r(3, 2)
    a.jsr('f_tx')
    a.inc_w(1); a.bne('f_nc'); a.add_b_imm(4, 1)
    L('f_nc')
    a.dec_w(6); a.bne('f_byte')
    a.mov_w_r_abs(TXBUF, 2); a.mov_w_r_abs(TXBUF + 2, 3)
    for i in range(4): a.mov_b_abs_r(0, TXBUF + i); a.jsr('f_tx')
    a.dec_b_abs(FCNT); a.beq('f_end'); a.bra16('f_block')
    L('f_end')
    a.btst_a8(0xCC, 7); a.beq('f_end')
    wait('f_w3', 700)                                        # the last byte leaves the shift register (0.51 ms at bb = F, there is no flag for it)
    a.mov_b_imm_a8(0xC9, STOCK_BRR)
    wait('f_w4', 60)
    a.mov_b_a8_r(0, 0xCD)                                    # forget what came in at the wrong speed
    for bit in (6, 5, 4, 3): a.bclr_a8(0xCC, bit)
    a.bra16('pump_out')
    L('f_tx')
    a.btst_a8(0xCC, 7); a.beq('f_tx')
    a.mov_b_r_a8(0xCB, 0); a.bclr_a8(0xCC, 7)
    a.rts()

    # ------------------------------------------------------------ MIDI out empty (TXI): our queue first, unless the stock firmware is mid-message
    L('txi')
    a.clr_w(1); a.mov_b_abs_r(1, TXPOS); a.mov_b_abs_r(2, TXLEN)
    a.cmp_b_r_r(1, 2); a.bcc('txi_stock')
    a.cmp_b_imm(1, 0); a.bne('txi_ours')
    a.tst_b_abs(STKB); a.bne('txi_stock')
    L('txi_ours')
    a.mov_b_idx_r(0, TXBUF, 1); a.inc_b_abs(TXPOS)
    a.mov_b_r_a8(0xCB, 0); a.bclr_a8(0xCC, 7)                # TDR, then clear TDRE: the byte goes out
    a.pjmp(0, 0x08B1)
    L('txi_stock')
    a.mov_b_abs_r(0, 0x233A)
    a.cmp_b_imm(0, IDLE); a.beq('txi_none')
    a.mov_b_imm_abs(0x233A, IDLE)
    a.cmp_b_imm(0, 0xFE); a.beq('txi_go')                    # active sensing may sit anywhere
    a.cmp_b_imm(0, 0xF7); a.bne('txi_n7')
    a.clr_b_abs(STKB); a.bra('txi_go')
    L('txi_n7')
    a.cmp_b_imm(0, 0xF0); a.beq('txi_in')
    a.tst_b_abs(STKB); a.beq('txi_go')
    L('txi_in')
    a.mov_b_imm_abs(STKB, 0xFF)
    L('txi_go')
    a.tst_b(0)                                               # the original code tests the sign next
    a.pjmp(0, 0x0880)
    L('txi_none')
    a.bclr_a8(0xCA, 7)                                       # nothing left: TIE off
    a.pjmp(0, 0x08B1)

    # ------------------------------------------------------------ button scan: R0 = column 0/1, R2 = the 6 buttons, 1 = pressed. R1 must survive
    L('keys')
    a.push(1); a.push(2)
    a.mov_b_idx_r(3, KRAW, 0); a.cmp_b_r_r(3, 2); a.beq('k_same')
    a.mov_b_r_idx(KRAW, 0, 2); a.clr_w(3); a.mov_b_r_idx(KCNT, 0, 3)
    a.bra16('k_out')
    L('k_same')
    a.mov_b_idx_r(3, KCNT, 0); a.cmp_b_imm(3, DEB); a.bcs('k_cnt'); a.bra16('k_out')
    L('k_cnt')
    a.add_b_imm(3, 1); a.mov_b_r_idx(KCNT, 0, 3)
    a.cmp_b_imm(3, DEB); a.beq('k_new'); a.bra16('k_out')
    L('k_new')                                               # steady for DEB scans
    a.mov_b_idx_r(5, KSTB, 0); a.xor_b_r_r(5, 2)             # R5 = what changed
    a.mov_b_r_idx(KSTB, 0, 2)
    a.tst_b_abs(HOLD); a.beq('k_out')
    a.mov_b_r_r(4, 2)                                        # R4 = the new state
    a.mov_b_r_r(3, 0)
    for _ in range(3): a.shll_b(3)                           # R3 = button number
    L('k_loop')
    a.tst_b(5); a.beq('k_out')
    a.btst_b(5, 0); a.beq('k_next')
    a.mov_b_r_r(2, 3)
    a.btst_b(4, 0); a.beq('k_up')
    a.or_b_imm(2, 0x40)
    L('k_up')
    a.clr_w(1); a.mov_b_abs_r(1, KHEAD); a.mov_b_r_idx(KRING, 1, 2)
    a.inc_w(1); a.and_b_imm(1, 7); a.mov_b_r_abs(KHEAD, 1)
    L('k_next')
    a.shlr_b(5); a.shlr_b(4); a.add_b_imm(3, 1)
    a.bra('k_loop')
    L('k_out')
    a.pop(2); a.pop(1)
    a.tst_b_abs(HOLD); a.beq('k_store')
    a.mov_b_idx_r(2, INJ, 0)                                 # taken over: the Roland code sees only what the ESP injects
    L('k_store')
    a.mov_b_r_idx(0x24BA, 0, 2)                              # displaced original instruction
    a.pjmp(0, 0x09EE)

    # ------------------------------------------------------------ LEDs: R0 = 2 * column, wants R2
    for name, stock_back, our_back in (('led1', 0x0A29, 0x0A2D), ('led2', 0x0A4D, 0x0A4D)):      # led1 skips the stock blink mask for ours
        L(name)
        a.tst_b_abs(HOLD); a.beq(name + '_s')
        a.tst_b_abs(LEDON); a.beq(name + '_s')
        a.mov_w_idx_r(2, LEDBUF, 0); a.pjmp(0, our_back)
        L(name + '_s')
        a.mov_w_idx_r(2, 0x248A, 0); a.pjmp(0, stock_back)

    return a


def main():
    img = bytearray(open(SRC, 'rb').read())
    a = build()
    code = a.assemble()
    base = CODE_PAGE * 0x10000 + CODE_ORG
    assert all(x == 0xFF for x in img[base:base + len(code)]), 'target area not free'
    img[base:base + len(code)] = code
    # hooks: replace one 4-byte instruction each (13 = PJMP, 03 = PJSR)
    hooks = [(at, bytes.fromhex(old), a.labels[k]) for at, old, k in (
        (0x0299, '03005DCE', 'init'), (0x0823, '1D222881', 'rx'), (0x087C, '15233A80', 'txi'), (0x0950, '1524BF80', 'pump'),
        (0x09EA, 'F024BA92', 'keys'), (0x0A25, 'F8248A82', 'led1'), (0x0A49, 'F8248A82', 'led2'))]
    for at, old, tgt in hooks:
        assert bytes(img[at:at + 4]) == old, 'unexpected bytes at %04X: %s' % (at, bytes(img[at:at + 4]).hex())
        img[at:at + 4] = bytes([0x03 if at == 0x0299 else 0x13, CODE_PAGE, tgt >> 8, tgt & 0xFF])
    os.makedirs(OUT, exist_ok=True)
    open(os.path.join(OUT, 'mdc1_backend_be.bin'), 'wb').write(img)
    sw = bytearray(img)
    sw[0::2], sw[1::2] = img[1::2], img[0::2]
    open(os.path.join(OUT, 'mdc1_backend_t48.bin'), 'wb').write(sw)
    print('code %d bytes at %d:%04X-%04X' % (len(code), CODE_PAGE, CODE_ORG, CODE_ORG + len(code) - 1))
    for k, v in sorted(a.labels.items(), key=lambda x: x[1]): print('  %-10s %04X' % (k, v))
    print()
    d = h8500.Dis(bytes(img), CODE_PAGE)
    pc = CODE_ORG
    while pc < CODE_ORG + len(code):
        t, n = d.dis(pc)
        lab = [k for k, v in a.labels.items() if v == pc]
        print('%s%d:%04X  %-12s %s' % (('%s:\n' % lab[0]) if lab else '', CODE_PAGE, pc, bytes(img[base + pc - CODE_ORG:base + pc - CODE_ORG + n]).hex(' '), t))
        pc += n
    for at, _, _ in hooks:
        print('hook 0:%04X ->' % at, h8500.Dis(bytes(img), 0).dis(at))


if __name__ == '__main__':
    main()
