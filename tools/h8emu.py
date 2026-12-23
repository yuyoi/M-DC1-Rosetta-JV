"""Hitachi H8/510 (H8/500 family, maximum mode) emulator for the Roland M-DC1 firmware.

Instruction semantics follow MAME's h8500.lst / h8500.cpp (BSD-3-Clause); peripheral behaviour follows MAME's
h8500_intc / h8_timer8 / h8_sci / h8500_frt but is a simplified, level-triggered, cycle-approximate model.
Run `python -I tools/h8emu.py dumps/mdc1_ic10_be.bin --steps 2000000` or `--selftest`.  See docs/EMU_NOTES.md.
"""
import os, sys, argparse
from collections import deque, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from h8500 import Dis  # noqa: E402  (disassembler, used for --trace-first and error reports)

M = 0xFFFF
C_, V_, Z_, N_ = 1, 2, 4, 8
SR_MASK = 0x870F
IO_LO, IO_HI = 0xFE80, 0xFF1F
CYC_PER_INSN = 7                 # rough average states per instruction (NOT cycle exact)
SCI_BYTE_CYC = 1600              # ~320 us @ 5 MHz-ish: one MIDI byte time in our (approximate) cycle units


class Unimpl(Exception):
    def __init__(self, pc, data, why=""):
        self.pc, self.data, self.why = pc, data, why
        super().__init__("unimplemented/illegal opcode at %06X bytes %s %s" % (pc, " ".join("%02X" % b for b in data), why))


def s8(v): return v - 256 if v & 0x80 else v
def s16(v): return v - 65536 if v & 0x8000 else v


# ----------------------------------------------------------------------------- peripherals
class SCI:
    def __init__(self, emu, idx, base_vec):
        self.emu, self.idx, self.vec = emu, idx, base_vec
        self.smr = self.brr = self.scr = self.tdr = self.rdr = 0
        self.ssr = 0x84
        self.tx_until = 0
        self.rxq = deque()
        self.rx_at = 0
        self.txlog = []           # (step, byte)
        self.txbrr = []           # the speed setting each of those went out at

    def write(self, reg, v):
        e = self.emu
        if reg == 0: self.smr = v
        elif reg == 1: self.brr = v
        elif reg == 2: self.scr = v
        elif reg == 3:
            self.tdr = v
            self.txlog.append((e.steps, v)); self.txbrr.append(self.brr)
        elif reg == 4:
            # flags 7..3 can only be cleared by writing 0 (lenient: no prior-read requirement)
            if not (v & 0x80) and (self.ssr & 0x80):
                self.ssr &= ~0x84               # TDRE and TEND drop: a transmission starts
                self.tx_until = e.cycles + (320 * (self.brr + 1) if self.brr < 9 else SCI_BYTE_CYC)      # faster than MIDI: the real time at 10 MHz
            self.ssr &= (v | 0x87)
        e.irq_dirty = True

    def read(self, reg):
        return (self.smr, self.brr, self.scr, self.tdr, self.ssr, self.rdr)[reg] if reg < 6 else 0

    def tick(self, now):
        if self.tx_until and now >= self.tx_until:
            self.ssr |= 0x84
            self.tx_until = 0
            self.emu.irq_dirty = True
        if self.rxq and (self.scr & 0x10) and not (self.ssr & 0x40) and now >= self.rx_at:
            self.rdr = self.rxq.popleft()
            self.ssr |= 0x40
            self.rx_at = now + (320 * (self.brr + 1) if self.brr < 9 else SCI_BYTE_CYC)
            self.emu.irq_dirty = True

    def sources(self):
        out = []
        if (self.scr & 0x40) and (self.ssr & 0x40): out.append(self.vec + 1)      # RXI
        if (self.scr & 0x40) and (self.ssr & 0x38): out.append(self.vec)          # ERI
        if (self.scr & 0x80) and (self.ssr & 0x80): out.append(self.vec + 2)      # TXI
        return out


class Timer8:
    DIV = (0, 8, 64, 1024)    # CKS=1..3 (H8/510: 8, 8, 64, 64, 1024, 1024 table -> o/8, o/64, o/1024)

    def __init__(self, emu):
        self.emu = emu
        self.tcr = 0
        self.tcsr = 0x10
        self.tcor = [0xFF, 0xFF]
        self.tcnt = 0
        self.acc = 0

    def tick(self, delta):
        cks = self.tcr & 7
        if cks == 0 or cks > 3: return
        div = self.DIV[cks]
        self.acc += delta
        n, self.acc = divmod(self.acc, div)
        if not n: return
        clr = self.tcr & 0x18
        for _ in range(min(n, 4096)):
            cnt = self.tcnt
            if cnt == self.tcor[0]:
                self.tcsr |= 0x40
                if clr == 0x08: self.tcnt = 0; self.emu.irq_dirty = True; continue
            if cnt == self.tcor[1]:
                self.tcsr |= 0x80
                if clr == 0x10: self.tcnt = 0; self.emu.irq_dirty = True; continue
            cnt = (cnt + 1) & 0xFF
            if cnt == 0: self.tcsr |= 0x20
            self.tcnt = cnt
        self.emu.irq_dirty = True

    def write(self, reg, v):
        if reg == 0: self.tcr = v
        elif reg == 1:
            self.tcsr = (self.tcsr & v & 0xE0) | (v & 0x1F)    # flags 7..5 only clear (write 0), low bits stored
        elif reg == 2: self.tcor[0] = v
        elif reg == 3: self.tcor[1] = v
        elif reg == 4: self.tcnt = v
        self.emu.irq_dirty = True

    def read(self, reg):
        return (self.tcr, self.tcsr, self.tcor[0], self.tcor[1], self.tcnt)[reg] if reg < 5 else 0

    def sources(self):
        out = []
        if (self.tcr & 0x40) and (self.tcsr & 0x40): out.append(48)   # CMIA
        if (self.tcr & 0x80) and (self.tcsr & 0x80): out.append(49)   # CMIB
        if (self.tcr & 0x20) and (self.tcsr & 0x20): out.append(50)   # OVI
        return out


class FRT:
    DIVS = (4, 8, 32, 0)

    def __init__(self, emu, base_vec):
        self.emu, self.vec = emu, base_vec
        self.tcr = 0
        self.flags = 0           # bits 7..4: ICF OCFB OCFA OVF
        self.low = 0             # TSR bits 3..0 (CCLRA is bit 0)
        self.tcnt = 0
        self.ocra = self.ocrb = 0xFFFF
        self.icr = 0
        self.temp = 0
        self.acc = 0

    def tick(self, delta):
        div = self.DIVS[self.tcr & 3]
        if not div: return
        self.acc += delta
        n, self.acc = divmod(self.acc, div)
        if not n: return
        old = self.tcnt
        for name, mask in (("a", 0x20), ("b", 0x40)):
            tgt = self.ocra if name == "a" else self.ocrb
            if ((tgt - old - 1) & M) < n:
                self.flags |= mask
                if name == "a" and (self.low & 1):
                    self.tcnt = (old + n - tgt - 1) & M
                    self.emu.irq_dirty = True
                    n = -1
        if n >= 0:
            new = old + n
            if new > M: self.flags |= 0x10
            self.tcnt = new & M
        self.emu.irq_dirty = True

    def write(self, reg, v):
        if reg == 0: self.tcr = v
        elif reg == 1:
            self.flags &= (v & 0xF0)
            self.low = v & 0x0F
        elif reg == 2: self.temp = v
        elif reg == 3: self.tcnt = (self.temp << 8) | v
        elif reg == 4: self.temp = v
        elif reg == 5: self.ocra = (self.temp << 8) | v
        elif reg == 6: self.temp = v
        elif reg == 7: self.ocrb = (self.temp << 8) | v
        self.emu.irq_dirty = True

    def read(self, reg):
        if reg == 0: return self.tcr
        if reg == 1: return self.flags | self.low
        if reg == 2: self.temp = self.tcnt & 0xFF; return self.tcnt >> 8
        if reg == 3: return self.temp
        if reg == 4: return self.ocra >> 8
        if reg == 5: return self.ocra & 0xFF
        if reg == 6: return self.ocrb >> 8
        if reg == 7: return self.ocrb & 0xFF
        if reg == 8: self.temp = self.icr & 0xFF; return self.icr >> 8
        if reg == 9: return self.temp
        return 0

    def sources(self):
        out = []
        if (self.tcr & 0x80) and (self.flags & 0x80): out.append(self.vec)       # ICI
        if (self.tcr & 0x20) and (self.flags & 0x20): out.append(self.vec + 1)   # OCIA
        if (self.tcr & 0x40) and (self.flags & 0x40): out.append(self.vec + 2)   # OCIB
        if (self.tcr & 0x10) and (self.flags & 0x10): out.append(self.vec + 3)   # FOVI
        return out


# vector -> IPR slot (H8/510, from MAME h8500_intc.cpp); even slot = bits 6-4 of IPR[slot>>1], odd = bits 2-0
VEC_SLOT = {40: 2, 41: 2, 42: 2, 43: 2, 44: 3, 45: 3, 46: 3, 47: 3, 48: 4, 49: 4, 50: 4,
            52: 5, 53: 5, 54: 5, 56: 6, 57: 6, 58: 6, 60: 7}


# ----------------------------------------------------------------------------- CPU + machine
class H8:
    def __init__(self, rom, adc_value=0xFFC0):
        self.rom = bytes(rom)
        self.ram = bytearray(0x10000)           # page 0x88
        self.io = bytearray(0xA0)               # FE80..FF1F
        self.adc_value = adc_value
        self.chip_sig = None                     # optional TC6116 ID-read spoof: {index: byte} (see enable_chip_id_spoof)
        self.chip_idx = 0
        self.keys = set()                        # optional pressed keys (col, row): col = P4DR bit low (0 or 1, the panel scan at 0:0940 strobes P4DR bit 0 / bit 1), row = P6 bit 0..5
        self.R = [0] * 8
        self.sr = 0x0700
        self.cp = self.dp = self.ep = self.tp = self.br = 0
        self.pc = 0
        self.steps = 0
        self.cycles = 0
        self.noirq = False
        self.sleeping = False
        self.irq_dirty = True
        self.irq_best = None
        self.irq_taken = defaultdict(int)
        self.irq_entry = {}
        self.last_periph = 0
        self.ipr = [0, 0, 0, 0]
        self.ddr = {}                            # io offset -> value
        self.dr = {}
        self.tmr = Timer8(self)
        self.frt = [FRT(self, 40), FRT(self, 44)]
        self.sci = [SCI(self, 0, 52), SCI(self, 1, 56)]
        self.port_log = []                       # (step, name, value) for P3/P4/P5 DR
        self.port_last = {}
        self.port_count = defaultdict(int)
        self.sound_writes = deque(maxlen=20000)      # last 20000 (step, offset, value)
        self.sound_write_count = 0
        self.c7_writes = 0
        self.sound_poll = {}
        self.sound_assist = 0
        self.unmapped = defaultdict(int)
        self.pc_hits = defaultdict(int)
        self.reset()

    # -- reset
    def reset(self):
        self.R = [0] * 8
        self.cp = self.rd16(0) & 0xFF
        self.pc = self.rd16(2)
        self.dp = self.ep = self.tp = self.br = 0
        self.sr = 0x0700
        self.irq_dirty = True

    # -- memory
    def rd8(self, a):
        p = a >> 16
        o = a & M
        if p < 8:
            if p == 0 and IO_LO <= o <= IO_HI: return self.io_r(o)
            return self.rom[a]
        if p == 0x88: return self.ram[o]
        if p == 0xA0: return self.sound_r(o)
        if p == 0xC7: return 0xFF
        self.unmapped[a] += 1
        return 0xFF

    def wr8(self, a, v):
        v &= 0xFF
        p = a >> 16
        o = a & M
        if p == 0x88: self.ram[o] = v
        elif p == 0:
            if IO_LO <= o <= IO_HI: self.io_w(o, v)
        elif p == 0xA0:
            if o == 0x23: self.chip_idx = v
            self.sound_poll.clear()
            self.sound_write_count += 1
            self.sound_writes.append((self.steps, o, v))
        elif p == 0xC7: self.c7_writes += 1
        elif p >= 8: self.unmapped[a] += 1

    def rd16(self, a):
        return (self.rd8(a) << 8) | self.rd8((a + 1) & 0xFFFFFF)

    def wr16(self, a, v):
        self.wr8(a, v >> 8)
        self.wr8((a + 1) & 0xFFFFFF, v & 0xFF)

    def enable_chip_id_spoof(self, tab_exp=0xD724, tab_idx=0xD734, n=16):
        """M-DC1 specific: the boot code at 0:7826..7839 reads 32 'ID' values from the sound chip (write value to A0:21,
        index to A0:22/23, read result at A0:3F via 0:BEC4) and compares the first 16 with the ROM table at 0:D724 (zero = don't care).
        With plain stub reads (0) that check fails, so this feeds the expected bytes back.  A guess at the real chip behaviour."""
        self.chip_sig = {self.rom[tab_idx + i]: self.rom[tab_exp + i] for i in range(n)}

    def sound_r(self, o):
        if self.chip_sig is not None and o == 0x3F:
            return self.chip_sig.get(self.chip_idx, 0)
        # TC6116AF stub: returns 0; if the same address is polled 64x in a row return 0xFF once so waits terminate.
        n = self.sound_poll.get(o, 0) + 1
        if n >= 64:
            self.sound_poll[o] = 0
            self.sound_assist += 1
            return 0xFF
        self.sound_poll[o] = n
        return 0

    # -- on-chip registers
    PORTS = {0xFE82: "P1", 0xFE83: "P2", 0xFE86: "P3", 0xFE87: "P4", 0xFE8A: "P5", 0xFE8B: "P6", 0xFE8E: "P7", 0xFE8F: "P8"}
    DDRS = {0xFE80: 0xFE82, 0xFE81: 0xFE83, 0xFE84: 0xFE86, 0xFE85: 0xFE87, 0xFE88: 0xFE8A, 0xFE89: 0xFE8B, 0xFE8D: 0xFE8F}

    DR2DDR = {v: k for k, v in DDRS.items()}

    def io_r(self, o):
        if o == 0xFE8B and self.keys:
            p4 = self.dr.get(0xFE87, 0xFF)
            v = 0xFF
            for col, row in self.keys:
                if not (p4 >> col) & 1: v &= ~(1 << row)
            return v
        if o in self.PORTS:
            ddr = self.ddr.get(self.DR2DDR.get(o), 0)
            return (self.dr.get(o, 0) & ddr) | (0xFF & ~ddr & 0xFF)
        if o in self.DDRS: return 0xFF
        if 0xFE90 <= o <= 0xFE97:
            ch = (o - 0xFE90) >> 1
            return (self.adc_value >> 8) & 0xFF if not (o & 1) else self.adc_value & 0xFF
        if o == 0xFE98: return self.io[o - IO_LO] | 0x80                 # ADCSR: conversion always done
        if 0xFEA0 <= o <= 0xFEA9: return self.frt[0].read(o - 0xFEA0)
        if 0xFEB0 <= o <= 0xFEB9: return self.frt[1].read(o - 0xFEB0)
        if 0xFEC0 <= o <= 0xFEC4:
            if o == 0xFEC4: self.periph()
            return self.tmr.read(o - 0xFEC0)
        if 0xFEC8 <= o <= 0xFECD: return self.sci[0].read(o - 0xFEC8)
        if 0xFED0 <= o <= 0xFED5: return self.sci[1].read(o - 0xFED0)
        if 0xFF00 <= o <= 0xFF03: return self.ipr[o - 0xFF00] & 0x77
        return self.io[o - IO_LO]

    def io_w(self, o, v):
        if o in self.PORTS:
            self.dr[o] = v
            nm = self.PORTS[o]
            self.port_count[nm] += 1
            self.port_last[nm] = v
            if nm in ("P3", "P4", "P5") and len(self.port_log) < 300000:
                self.port_log.append((self.steps, nm, v))
            return
        if o in self.DDRS:
            self.ddr[self.DDRS[o]] = v
            return
        if 0xFEA0 <= o <= 0xFEA9: self.frt[0].write(o - 0xFEA0, v); return
        if 0xFEB0 <= o <= 0xFEB9: self.frt[1].write(o - 0xFEB0, v); return
        if 0xFEC0 <= o <= 0xFEC4:
            self.periph()
            self.tmr.write(o - 0xFEC0, v); return
        if 0xFEC8 <= o <= 0xFECD: self.sci[0].write(o - 0xFEC8, v); return
        if 0xFED0 <= o <= 0xFED5: self.sci[1].write(o - 0xFED0, v); return
        if 0xFF00 <= o <= 0xFF03:
            self.ipr[o - 0xFF00] = v & 0x77
            self.irq_dirty = True
            return
        self.io[o - IO_LO] = v

    # -- timing / interrupts
    def periph(self):
        d = self.cycles - self.last_periph
        if d <= 0: return
        self.last_periph = self.cycles
        self.tmr.tick(d)
        self.frt[0].tick(d)
        self.frt[1].tick(d)
        self.sci[0].tick(self.cycles)
        self.sci[1].tick(self.cycles)

    def ipr_level(self, vec):
        slot = VEC_SLOT.get(vec)
        if slot is None: return 0
        return (self.ipr[slot >> 1] >> (0 if slot & 1 else 4)) & 7

    def update_irq(self):
        self.irq_dirty = False
        best = None
        for vec in self.tmr.sources() + self.frt[0].sources() + self.frt[1].sources() + self.sci[0].sources() + self.sci[1].sources():
            lvl = self.ipr_level(vec)
            if lvl and (best is None or lvl > best[1] or (lvl == best[1] and vec < best[0])):
                best = (vec, lvl)
        self.irq_best = best

    def inject_midi(self, data):
        """Queue bytes for SCI0 RX; each is delivered (RDR set, RDRF set, RXI raised if enabled) when RE is on and RDRF is clear."""
        self.sci[0].rxq.extend(data)
        self.irq_dirty = True

    def push16(self, v):
        sp = (self.R[7] - 2) & M
        self.wr16((self.tp << 16) | sp, v)
        self.R[7] = sp

    def pop16(self):
        sp = self.R[7]
        v = self.rd16((self.tp << 16) | sp)
        self.R[7] = (sp + 2) & M
        return v

    def enter_vector(self, vec, level=None):
        self.push16(self.pc)
        self.push16(self.cp)
        self.push16(self.sr)
        self.sr &= ~0x8000
        self.cp = self.rd16(vec * 4) & 0xFF
        self.pc = self.rd16(vec * 4 + 2)
        if level is not None:
            self.sr = (self.sr & ~0x0700) | (min(level, 7) << 8)
        self.cycles += 20

    # -- fetch helpers
    def f8(self):
        pc = self.pc
        self.pc = (pc + 1) & M
        if self.cp < 8: return self.rom[(self.cp << 16) | pc]
        return self.rd8((self.cp << 16) | pc)

    def f16(self):
        return (self.f8() << 8) | self.f8()

    # -- flag helpers
    def fl_nz8(self, v):
        self.sr = (self.sr & ~(N_ | Z_ | V_)) | (N_ if v & 0x80 else 0) | (Z_ if (v & 0xFF) == 0 else 0)

    def fl_nz16(self, v):
        self.sr = (self.sr & ~(N_ | Z_ | V_)) | (N_ if v & 0x8000 else 0) | (Z_ if (v & M) == 0 else 0)

    def add(self, a, b, w):
        m, sb = (0xFFFF, 0x8000) if w else (0xFF, 0x80)
        a &= m; b &= m
        r = a + b
        sr = self.sr & ~(N_ | V_ | Z_ | C_)
        if (r & m) == 0: sr |= Z_
        elif r & sb: sr |= N_
        if ~(a ^ b) & (a ^ r) & sb: sr |= V_
        if r > m: sr |= C_
        self.sr = sr
        return r & m

    def sub(self, a, b, w):
        m, sb = (0xFFFF, 0x8000) if w else (0xFF, 0x80)
        a &= m; b &= m
        r = a - b
        sr = self.sr & ~(N_ | V_ | Z_ | C_)
        if (r & m) == 0: sr |= Z_
        elif r & sb: sr |= N_
        if (a ^ b) & (a ^ r) & sb: sr |= V_
        if r < 0: sr |= C_
        self.sr = sr
        return r & m

    def addx(self, a, b, w):
        m, sb = (0xFFFF, 0x8000) if w else (0xFF, 0x80)
        a &= m; b &= m
        r = a + b + (1 if self.sr & C_ else 0)
        sr = self.sr & ~(N_ | V_ | C_)
        if r & m: sr &= ~Z_
        if r & sb: sr |= N_
        if ~(a ^ b) & (a ^ r) & sb: sr |= V_
        if r > m: sr |= C_
        self.sr = sr
        return r & m

    def subx(self, a, b, w):
        m, sb = (0xFFFF, 0x8000) if w else (0xFF, 0x80)
        a &= m; b &= m
        r = a - b - (1 if self.sr & C_ else 0)
        sr = self.sr & ~(N_ | V_ | C_)
        if r & m: sr &= ~Z_
        if r & sb: sr |= N_
        if (a ^ b) & (a ^ r) & sb: sr |= V_
        if r < 0: sr |= C_
        self.sr = sr
        return r & m

    def shift(self, kind, v, w):
        m, sb = (0xFFFF, 0x8000) if w else (0xFF, 0x80)
        top = 16 if w else 8
        c = 1 if self.sr & C_ else 0
        sr = self.sr & ~(N_ | V_ | Z_ | C_)
        vflag = False
        if kind == 0x18:    # SHAL
            if v & sb: sr |= C_
            if (v & (sb | (sb >> 1))) in (sb >> 1, sb): vflag = True
            r = (v << 1) & m
        elif kind == 0x19:  # SHAR
            if v & 1: sr |= C_
            r = (v >> 1) | (v & sb)
        elif kind == 0x1A:  # SHLL
            if v & sb: sr |= C_
            r = (v << 1) & m
        elif kind == 0x1B:  # SHLR
            if v & 1: sr |= C_
            r = v >> 1
        elif kind == 0x1C:  # ROTL
            if v & sb: sr |= C_
            r = ((v << 1) | (v >> (top - 1))) & m
        elif kind == 0x1D:  # ROTR
            if v & 1: sr |= C_
            r = (v >> 1) | ((v & 1) << (top - 1))
        elif kind == 0x1E:  # ROTXL
            if v & sb: sr |= C_
            r = ((v << 1) | c) & m
        else:               # ROTXR
            if v & 1: sr |= C_
            r = (v >> 1) | (c << (top - 1))
        if r == 0: sr |= Z_
        elif r & sb: sr |= N_
        if vflag: sr |= V_
        self.sr = sr
        return r

    # -- EA decode
    def decode_ea(self, ea):
        self.ea = ea
        self.w = w = (ea >> 3) & 1
        self.sw = w
        self.pend = None
        R = self.R
        if ea >= 0xA0:
            n = ea & 7
            hi = ea & 0xF0
            if hi == 0xA0:
                self.k = 0; self.a = n
                return
            page = (self.dp if n < 4 else self.ep if n < 6 else self.tp) << 16
            step = 2 if (w or ea == 0xB7 or ea == 0xC7) else 1
            if ea == 0xB7 or ea == 0xC7: self.sw = 1
            if hi == 0xB0:
                self.a = ((R[n] - step) & M) | page; self.pend = (n, -step)
            elif hi == 0xC0:
                self.a = R[n] | page; self.pend = (n, step)
            elif hi == 0xD0:
                self.a = R[n] | page
            elif hi == 0xE0:
                self.a = ((R[n] + s8(self.f8())) & M) | page
            else:
                self.a = ((R[n] + s16(self.f16())) & M) | page
            self.k = 2
        elif ea == 0x04:
            self.k = 1; self.a = self.f8(); self.w = 0
        elif ea == 0x0C:
            self.k = 1; self.a = self.f16(); self.w = 1
        elif (ea & 0xF7) == 0x05:
            self.k = 2; self.a = (self.br << 8) | self.f8()
        else:
            self.k = 2; self.a = self.f16() | (self.dp << 16)

    def commit(self):
        p = self.pend
        if p:
            self.R[p[0]] = (self.R[p[0]] + p[1]) & M
            self.pend = None

    def ea_rd(self, raw=False):
        k = self.k
        if k == 0:
            return self.R[self.a] if self.w else self.R[self.a] & 0xFF
        if k == 1: return self.a
        if self.sw:
            v = self.rd16(self.a)
            if not self.w and not raw: v &= 0xFF
        else:
            v = self.rd8(self.a)
        if self.pend: self.commit()
        return v

    def ea_wr(self, v):
        k = self.k
        if k == 0:
            n = self.a
            if self.w: self.R[n] = v & M
            else: self.R[n] = (self.R[n] & 0xFF00) | (v & 0xFF)
            return
        if k == 2:
            if self.sw: self.wr16(self.a, v)
            else: self.wr8(self.a, v)
            if self.pend: self.commit()

    # -- bit ops
    def bitop(self, kind, bit, w):
        bit &= 0xF if w else 7
        v = self.ea_rd()
        if v & (1 << bit): self.sr &= ~Z_
        else: self.sr |= Z_
        if kind == 0: v |= 1 << bit          # BSET
        elif kind == 1: v &= ~(1 << bit)     # BCLR
        elif kind == 2: v ^= 1 << bit        # BNOT
        else: return                         # BTST
        self.ea_wr(v)

    def cond(self, c):
        sr = self.sr
        if c == 0: return True
        if c == 1: return False
        if c == 2: return not (sr & (C_ | Z_))
        if c == 3: return bool(sr & (C_ | Z_))
        if c == 4: return not (sr & C_)
        if c == 5: return bool(sr & C_)
        if c == 6: return not (sr & Z_)
        if c == 7: return bool(sr & Z_)
        if c == 8: return not (sr & V_)
        if c == 9: return bool(sr & V_)
        if c == 10: return not (sr & N_)
        if c == 11: return bool(sr & N_)
        nv = bool(sr & N_) != bool(sr & V_)
        if c == 12: return not nv
        if c == 13: return nv
        if c == 14: return not ((sr & Z_) or nv)
        return bool((sr & Z_) or nv)

    # -- one instruction
    def step(self):
        self.steps += 1
        if self.irq_dirty: self.update_irq()
        b = self.irq_best
        if b and not self.noirq and b[1] > ((self.sr >> 8) & 7):
            self.sleeping = False
            self.irq_taken[b[0]] += 1
            self.enter_vector(b[0], b[1])
            self.irq_entry[b[0]] = (self.cp, self.pc)
            return
        self.noirq = False
        if self.sleeping:
            self.cycles += 64
            if (self.steps & 7) == 0: self.periph()
            return
        self.cycles += CYC_PER_INSN
        if (self.steps & 15) == 0: self.periph()
        start = ((self.cp << 16) | self.pc)
        op = self.f8()
        try:
            self.exec_op(op, start)
        except Unimpl:
            raise

    def bad(self, start, why=""):
        n = (self.pc - start) & M
        data = [self.rd8(start + i) for i in range(max(n, 1))]
        self.pc = start & M
        raise Unimpl(start, data, why)

    def exec_op(self, op, start):
        R = self.R
        if op >= 0xA0 or (op & 0xE7) == 5 or op == 4 or op == 0x0C:
            return self.exec_ea(op, start)
        if 0x20 <= op < 0x40:
            if op < 0x30: d = s8(self.f8())
            else: d = s16(self.f16())
            if self.cond(op & 15): self.pc = (self.pc + d) & M
            return
        if op >= 0x60:
            w = (op >> 3) & 1
            d = s8(self.f8())
            if op < 0x80:
                a = (self.br << 8) | (d & 0xFF)
                if op & 0x10:
                    if w: v = R[op & 7]; self.wr16(a, v); self.fl_nz16(v)
                    else: v = R[op & 7] & 0xFF; self.wr8(a, v); self.fl_nz8(v)
                else:
                    if w: v = self.rd16(a); R[op & 7] = v; self.fl_nz16(v)
                    else: v = self.rd8(a); R[op & 7] = (R[op & 7] & 0xFF00) | v; self.fl_nz8(v)
            else:
                a = (((R[6] + d) & M) | (self.tp << 16))
                if op & 0x10:
                    if w: v = R[op & 7]; self.wr16(a, v); self.fl_nz16(v)
                    else: v = R[op & 7] & 0xFF; self.wr8(a, v); self.fl_nz8(v)
                else:
                    if w: v = self.rd16(a); R[op & 7] = v; self.fl_nz16(v)
                    else: v = self.rd8(a); R[op & 7] = (R[op & 7] & 0xFF00) | v; self.fl_nz8(v)
            return
        if op >= 0x40:
            n = op & 7
            if op < 0x48: self.sub(R[n] & 0xFF, self.f8(), 0)
            elif op < 0x50: self.sub(R[n], self.f16(), 1)
            elif op < 0x58:
                v = self.f8(); R[n] = (R[n] & 0xFF00) | v; self.fl_nz8(v)
            else:
                v = self.f16(); R[n] = v; self.fl_nz16(v)
            return
        # standalone 0x00..0x1F
        if op == 0x00: return
        if op == 0x0E or op == 0x1E:
            d = s8(self.f8()) if op == 0x0E else s16(self.f16())
            self.push16(self.pc)
            self.pc = (self.pc + d) & M
            return
        if op == 0x19: self.pc = self.pop16(); return
        if op == 0x10: self.pc = self.f16(); return
        if op == 0x18:
            t = self.f16(); self.push16(self.pc); self.pc = t; return
        if op == 0x03 or op == 0x13:
            page = self.f8(); t = self.f16()
            if op == 0x03:
                self.push16(self.pc); self.push16(self.cp)
            self.cp = page; self.pc = t
            return
        if op == 0x0A:
            self.sr = self.pop16() & SR_MASK
            self.cp = self.pop16() & 0xFF
            self.pc = self.pop16()
            return
        if op == 0x01 or op == 0x06 or op == 0x07:
            b2 = self.f8()
            if (b2 & 0xF8) != 0xB8: self.bad(start)
            d = s8(self.f8())
            n = b2 & 7
            z = bool(self.sr & Z_)
            dec = True if op == 0x01 else (z if op == 0x06 else not z)
            if dec:
                R[n] = (R[n] - 1) & M
                if R[n] != 0xFFFF: self.pc = (self.pc + d) & M
            return
        if op == 0x02:
            m = self.f8()
            for i in range(8):
                if m & (1 << i):
                    v = self.pop16()
                    if i != 7: R[i] = v
            return
        if op == 0x12:
            m = self.f8()
            for i in range(7, -1, -1):
                if m & (1 << i):
                    v = R[i]
                    if i == 7: v = (v - 2) & M
                    self.push16(v)
            return
        if op == 0x08:
            b2 = self.f8()
            if (b2 & 0xF0) != 0x10: self.bad(start)
            self.enter_vector(16 + (b2 & 15)); return
        if op == 0x09:
            if self.sr & V_: self.enter_vector(4)
            return
        if op == 0x0F:
            R[7] = R[6]; R[6] = self.pop16(); return
        if op == 0x14 or op == 0x1C:
            d = s8(self.f8()) if op == 0x14 else s16(self.f16())
            self.pc = self.pop16(); R[7] = (R[7] + d) & M; return
        if op == 0x17 or op == 0x1F:
            d = s8(self.f8()) if op == 0x17 else s16(self.f16())
            self.push16(R[6]); R[6] = R[7]; R[7] = (R[7] + d) & M; return
        if op == 0x1A:
            self.sleeping = True; return
        if op == 0x11:
            b2 = self.f8()
            if b2 >= 0xD0:
                if b2 >= 0xF0: d = self.f16(); base = R[b2 & 7]; t = (base + d) & M
                elif b2 >= 0xE0: d = s8(self.f8()); t = (R[b2 & 7] + d) & M
                else: t = R[b2 & 7]
                if b2 & 8: self.push16(self.pc)
                self.pc = t
                return
            if b2 >= 0xC0:
                n = b2 & 7
                page = R[n] & 0xFF; t = R[(n + 1) & 7]
                if b2 & 8: self.push16(self.pc); self.push16(self.cp)
                self.cp = page; self.pc = t
                return
            if b2 == 0x14 or b2 == 0x1C:
                d = s8(self.f8()) if b2 == 0x14 else s16(self.f16())
                self.cp = self.pop16() & 0xFF; self.pc = self.pop16(); R[7] = (R[7] + d) & M; return
            if b2 == 0x19:
                self.cp = self.pop16() & 0xFF; self.pc = self.pop16(); return
        self.bad(start)

    def exec_ea(self, ea, start):
        R = self.R
        self.decode_ea(ea)
        op = self.f8()
        w = self.w
        g = op >> 3
        if op < 0x20:
            if op == 0x00:
                b2 = self.f8()
                if (b2 & 0xE8) == 0xA0 and (ea & 0xF0) == 0xA0 and not (b2 & 0x10):
                    src = R[ea & 7] & 0xFF; dst = R[b2 & 7] & 0xFF
                    c = 1 if self.sr & C_ else 0
                    r = (dst & 0xF) + (src & 0xF) + c
                    if r >= 0x0A: r += 6
                    r += (dst & 0xF0) + (src & 0xF0)
                    if r >= 0xA0: r += 0x60
                    sr = self.sr & ~C_
                    if r & 0xFF: sr &= ~Z_
                    if r & 0x100: sr |= C_
                    self.sr = sr
                    R[b2 & 7] = (R[b2 & 7] & 0xFF00) | (r & 0xFF)
                    return
                self.bad(start, "MOVTPE/MOVFPE/DSUB not implemented")
            if op == 0x04:
                if w: self.sub(self.ea_rd(), s8(self.f8()) & M, 1)
                else:
                    imm = self.f8(); self.sub(self.ea_rd(), imm, 0)
                return
            if op == 0x05:
                imm = self.f16()
                if w: self.sub(self.ea_rd(), imm, 1)
                else: self.sub(self.ea_rd(), imm & 0xFF, 0)
                return
            if op == 0x06:
                if w:
                    v = s8(self.f8()) & M; self.ea_wr(v); self.fl_nz16(v)
                else:
                    v = self.f8(); self.ea_wr(v); self.fl_nz8(v)
                return
            if op == 0x07:
                imm = self.f16()
                if w: self.ea_wr(imm); self.fl_nz16(imm)
                else: self.ea_wr(imm & 0xFF); self.fl_nz8(imm & 0xFF)
                return
            if 0x08 <= op < 0x10:
                if op & 4: q = -2 if op & 1 else -1
                else: q = 2 if op & 1 else 1
                v = self.ea_rd()
                self.ea_wr(self.add(v, q, w))
                return
            # 0x10..0x1F unary
            if op == 0x10:
                v = R[ea & 7]; r = ((v & 0xFF) << 8) | (v >> 8); R[ea & 7] = r; self.fl_nz16(r); return
            if op == 0x11:
                r = s8(R[ea & 7] & 0xFF) & M; R[ea & 7] = r; self.fl_nz16(r); self.sr &= ~C_; return
            if op == 0x12:
                r = R[ea & 7] & 0xFF; R[ea & 7] = r; self.fl_nz16(r); self.sr &= ~C_; return
            if op == 0x13:
                self.ea_wr(0); self.sr = (self.sr & ~(N_ | V_ | C_)) | Z_; return
            if op == 0x14:
                v = self.ea_rd(); self.ea_wr(self.sub(0, v, w)); return
            if op == 0x15:
                v = self.ea_rd() ^ (0xFFFF if w else 0xFF); self.ea_wr(v)
                self.fl_nz16(v) if w else self.fl_nz8(v); return
            if op == 0x16:
                v = self.ea_rd(); self.sub(v, 0, w); self.sr &= ~(V_ | C_); return
            if op == 0x17:
                v = self.ea_rd(); self.sub(v, 0, 0); self.sr &= ~(V_ | C_); self.ea_wr(v | 0x80); return
            v = self.ea_rd()
            self.ea_wr(self.shift(op, v, w))
            return
        n = op & 7
        if g == 4:      # ADD ea,Rn
            v = self.ea_rd()
            if w: R[n] = self.add(R[n], v, 1)
            else: R[n] = (R[n] & 0xFF00) | self.add(R[n] & 0xFF, v, 0)
            return
        if g == 5:      # ADDS
            v = self.ea_rd()
            if not w: v = s8(v) & M
            R[n] = (R[n] + v) & M; return
        if g == 6:      # SUB
            v = self.ea_rd()
            if w: R[n] = self.sub(R[n], v, 1)
            else: R[n] = (R[n] & 0xFF00) | self.sub(R[n] & 0xFF, v, 0)
            return
        if g == 7:      # SUBS
            v = self.ea_rd()
            if not w: v = s8(v) & M
            R[n] = (R[n] - v) & M; return
        if g == 8 or g == 10 or g == 12:   # OR AND XOR
            v = self.ea_rd()
            d = R[n] if w else R[n] & 0xFF
            r = (d | v) if g == 8 else (d & v) if g == 10 else (d ^ v)
            if w: R[n] = r; self.fl_nz16(r)
            else: R[n] = (R[n] & 0xFF00) | r; self.fl_nz8(r)
            return
        if g == 9 or g == 11 or g == 13:   # BSET/BCLR/BNOT Rn,EA   or ORC/ANDC/XORC with #imm EA
            if self.k == 1:
                v = self.ea_rd()
                kind = (g - 9) >> 1   # 0 or, 1 and, 2 xor
                if w:
                    if n == 0:
                        self.sr = ((self.sr | v) if kind == 0 else (self.sr & v) if kind == 1 else (self.sr ^ v)) & SR_MASK
                else:
                    if n == 1:
                        if kind == 0: self.sr |= v & 0x0F
                        elif kind == 1: self.sr &= 0xFF00 | (v & 0x0F)
                        else: self.sr ^= v & 0x0F
                    elif n in (3, 4, 5, 7):
                        nm = {3: "br", 4: "ep", 5: "dp", 7: "tp"}[n]
                        cur = getattr(self, nm)
                        cur = (cur | v) if kind == 0 else (cur & v) if kind == 1 else (cur ^ v)
                        setattr(self, nm, cur & 0xFF)
                        self.fl_nz8(cur)
                self.noirq = True
                return
            self.bitop((g - 9) >> 1, R[n], w)
            return
        if g == 14:     # CMP ea,Rn
            v = self.ea_rd()
            self.sub(R[n] if w else R[n] & 0xFF, v, w); return
        if g == 15:     # BTST Rn,EA
            self.bitop(3, R[n], w); return
        if g == 16:     # MOV ea,Rn
            v = self.ea_rd()
            if w: R[n] = v; self.fl_nz16(v)
            else: R[n] = (R[n] & 0xFF00) | v; self.fl_nz8(v)
            return
        if g == 17:     # LDC
            self.noirq = True
            if w:
                v = self.ea_rd()
                if n == 0: self.sr = v & SR_MASK
                elif n == 3: self.br = v & 0xFF
                elif n == 4: self.ep = (v >> 8) & 0xFF; self.dp = v & 0xFF
                elif n == 5: self.dp = v & 0xFF
                else: self.bad(start, "word LDC to CR%d" % n)
            elif n == 4 and (ea == 0xB7 or ea == 0xC7):
                v = self.ea_rd(raw=True)
                self.ep = (v >> 8) & 0xFF; self.dp = v & 0xFF
            else:
                v = self.ea_rd()
                if n == 1: self.sr = (self.sr & 0xFF00) | (v & 0x0F)
                elif n == 3: self.br = v & 0xFF
                elif n == 4: self.ep = v & 0xFF
                elif n == 5: self.dp = v & 0xFF
                elif n == 7: self.tp = v & 0xFF
                else: self.bad(start, "LDC to CR%d" % n)
            return
        if g == 18:     # MOV Rn,EA  /  XCH
            if (ea & 0xF8) == 0xA8 and op < 0x98 and n >= 0 and (op & 0xF8) == 0x90:
                a, b = ea & 7, op & 7
                R[a], R[b] = R[b], R[a]
                return
            if w:
                v = R[n]
                if (ea & 0xF0) == 0xB0 and not ((ea ^ op) & 7): v = (v - 2) & M
                self.ea_wr(v); self.fl_nz16(v)
            else:
                v = R[n] & 0xFF; self.ea_wr(v); self.fl_nz8(v)
            return
        if g == 19:     # STC
            if w:
                if n == 0: self.ea_wr(self.sr)
                elif n == 3: self.ea_wr((self.br << 8) | self.br)
                elif n == 4: self.ea_wr((self.ep << 8) | self.dp)
                elif n == 5: self.ea_wr((self.dp << 8) | self.dp)
                else: self.bad(start, "word STC from CR%d" % n)
            elif n == 4 and (ea == 0xB7 or ea == 0xC7):
                self.ea_wr((self.ep << 8) | self.dp)
            else:
                v = {1: self.sr & 0xFF, 3: self.br, 4: self.ep, 5: self.dp, 7: self.tp}.get(n)
                if v is None: self.bad(start, "STC from CR%d" % n)
                self.ea_wr(v)
            return
        if g == 20:     # ADDX
            v = self.ea_rd()
            if w: R[n] = self.addx(R[n], v, 1)
            else: R[n] = (R[n] & 0xFF00) | self.addx(R[n] & 0xFF, v, 0)
            return
        if g == 22:     # SUBX
            v = self.ea_rd()
            if w: R[n] = self.subx(R[n], v, 1)
            else: R[n] = (R[n] & 0xFF00) | self.subx(R[n] & 0xFF, v, 0)
            return
        if g == 21:     # MULXU
            v = self.ea_rd()
            self.cycles += 20
            if w:
                r = R[n] * v
                R[n] = (r >> 16) & M; R[(n + 1) & 7] = r & M
                self.sr &= ~(C_ | N_ | V_ | Z_)
                self.sr |= (N_ if r & 0x80000000 else 0) | (Z_ if r == 0 else 0)
            else:
                r = (R[n] & 0xFF) * v
                R[n] = r & M
                self.sr &= ~(C_ | N_ | V_ | Z_)
                self.sr |= (N_ if r & 0x8000 else 0) | (Z_ if r == 0 else 0)
            return
        if g == 23:     # DIVXU
            v = self.ea_rd()
            self.cycles += 20
            if w:
                dvd = (R[n] << 16) | R[(n + 1) & 7]
                if v == 0:
                    self.sr = (self.sr & ~(N_ | V_ | C_)) | Z_
                    self.enter_vector(3)
                elif (dvd >> 16) >= v:
                    self.sr = (self.sr & ~(N_ | Z_ | C_)) | V_
                else:
                    q, r = divmod(dvd, v)
                    R[n] = r & M; R[(n + 1) & 7] = q & M
                    self.sr &= ~(C_ | N_ | V_ | Z_)
                    self.fl_nz16(q)
            else:
                dvd = R[n]
                if v == 0:
                    self.sr = (self.sr & ~(N_ | V_ | C_)) | Z_
                    self.enter_vector(3)
                elif (dvd >> 8) >= v:
                    self.sr = (self.sr & ~(N_ | Z_ | C_)) | V_
                else:
                    q, r = divmod(dvd, v)
                    R[n] = ((r & 0xFF) << 8) | (q & 0xFF)
                    self.sr &= ~(C_ | N_ | V_ | Z_)
                    self.fl_nz8(q)
            return
        if op >= 0xC0:  # BSET/BCLR/BNOT/BTST #imm4,EA
            self.bitop((op >> 4) - 0xC, op & 0xF, w)
            return
        self.bad(start)


# ----------------------------------------------------------------------------- driver
def disasm_at(emu, cp, pc):
    d = Dis(emu.rom, cp)
    try:
        t, n = d.dis(pc)
        return t, n
    except Exception:
        return "?", 1


def run(emu, steps, trace=0, injects=(), sample=True):
    """Run up to `steps` instructions. Returns (reason, info). Collects idle-loop info."""
    injects = sorted(injects, key=lambda x: x[0])
    idle = defaultdict(int)
    disp_change = 0
    disp_prev = bytes(emu.ram[0x248A:0x24BA])
    end = emu.steps + steps
    reason = "steps"
    info = None
    next_sample = emu.steps + 2048
    sampling = 0
    pcs = set()
    main_steps = 0
    try:
        while emu.steps < end:
            while injects and emu.steps >= injects[0][0]:
                pl = injects.pop(0)[1]
                if callable(pl): pl(emu)
                else: emu.inject_midi(pl)
            if trace > 0:
                t, n = disasm_at(emu, emu.cp, emu.pc)
                print("%7d %d:%04X  %-26s SR=%04X R=%s DP=%02X EP=%02X TP=%02X BR=%02X" % (
                    emu.steps, emu.cp, emu.pc, t, emu.sr, " ".join("%04X" % r for r in emu.R), emu.dp, emu.ep, emu.tp, emu.br))
                trace -= 1
            if sampling:
                pcs.add(("sleep", emu.pc) if emu.sleeping else (emu.cp, emu.pc)); main_steps += 1
                sampling -= 1
                if sampling == 0:
                    if main_steps >= 24 and len(pcs) <= 24:
                        idle[tuple(sorted(pcs, key=str))] += 1
                    pcs = set(); main_steps = 0
                    nb = bytes(emu.ram[0x248A:0x24BA])
                    if nb != disp_prev: disp_change = emu.steps; disp_prev = nb
            elif emu.steps >= next_sample:
                sampling = 160; next_sample = emu.steps + 2048
            emu.step()
    except Unimpl as u:
        reason, info = "unimpl", u
    return reason, info, idle, disp_change


def fmt_pc_set(s):
    out = []
    for x in s:
        out.append("sleep@%04X" % x[1] if x[0] == "sleep" else "%d:%04X" % x)
    return " ".join(out)


# ----------------------------------------------------------------------------- self tests
def mk(code, at=0x100, extra=None):
    rom = bytearray(0x80000)
    rom[0:4] = bytes([0, 0, at >> 8, at & 0xFF])
    for i in range(0x20, 0x28): rom[i * 4:i * 4 + 4] = bytes([0, 0, 0x7F, 0xF0])   # unused vectors -> trap loop
    rom[at:at + len(code)] = bytes(code)
    rom[0x7FF0:0x7FF2] = bytes([0x20, 0xFE])      # BRA .
    if extra:
        for a, b in extra.items(): rom[a:a + len(b)] = bytes(b)
    return H8(rom)


def selftest(rom_path=None):
    res = []

    def chk(name, cond, detail=""):
        res.append(cond)
        print("  [%s] %s %s" % ("PASS" if cond else "FAIL", name, detail))

    print("self-tests")
    # 1: arithmetic + flags + branch loop: MOV.W #5,R0 ; MOV.W #0,R1 ; loop: ADD.W #1,R1(imm via 04/0C? use ADD q) ; CMP.W ; BNE
    e = mk([0x58, 0x00, 0x05,        # MOV.W #5, R0
            0x59, 0x00, 0x00,        # MOV.W #0, R1
            0xA9, 0x08,              # ADD.W #1, R1   (ea=A9 reg word, op 08)
            0xA8, 0x0C,              # ADD.W #-1, R0
            0x26, 0xFA,              # BNE back to ADD.W #1,R1
            0x20, 0xFE])             # BRA .
    for _ in range(40): e.step()
    chk("add/branch loop", e.R[1] == 5 and e.R[0] == 0, "R0=%d R1=%d" % (e.R[0], e.R[1]))
    # 2: carry/overflow flags
    e = mk([0x58, 0xFF, 0xFF, 0xA8, 0x08, 0x20, 0xFE])     # MOV.W #FFFF,R0 ; ADD.W #1,R0
    for _ in range(3): e.step()
    chk("ADD.W FFFF+1 -> 0 sets Z,C", e.R[0] == 0 and (e.sr & Z_) and (e.sr & C_), "SR=%04X" % e.sr)
    # 3: stack, BSR/RTS, STM/LDM
    e = mk([0x5F, 0x40, 0x00,                 # MOV.W #4000,SP
            0x04, 0x88, 0x8F,                 # LDC.B #88,TP
            0x58, 0x12, 0x34,                 # MOV.W #1234,R0
            0x0E, 0x04,                       # BSR +4 -> sub
            0x20, 0xFE, 0x00,                 # BRA .  (return lands here, pc+0)  ; pad
            0x12, 0x01, 0xAB, 0x00 ,          # (unused)
            ])
    # place a subroutine at 0x110: STM R0 ; MOV.W #0,R0 ; LDM R0 ; RTS
    e.rom = bytearray(e.rom)
    e.rom[0x110:0x118] = bytes([0x12, 0x01, 0x58, 0x00, 0x00, 0x02, 0x01, 0x19])
    e.rom[0x100 + 9:0x100 + 11] = bytes([0x0E, 0x05])   # BSR to 0x110 (0x100+11+5)
    e.rom = bytes(e.rom)
    for _ in range(12): e.step()
    chk("BSR/STM/LDM/RTS preserves R0 and SP", e.R[0] == 0x1234 and e.R[7] == 0x4000, "R0=%04X SP=%04X PC=%04X" % (e.R[0], e.R[7], e.pc))
    # 4: MULXU / DIVXU
    e = mk([0x50, 0x0A,                       # MOV.B #10,R0
            0x51, 0x0C,                       # MOV.B #12,R1  (R1 low byte)
            0xA1, 0xA8,                       # MULXU.B R1,R0  -> R0 = 120
            0x20, 0xFE])
    for _ in range(3): e.step()
    chk("MULXU.B 10*12", e.R[0] == 120, "R0=%d" % e.R[0])
    e = mk([0x58, 0x00, 0x7B,                 # MOV.W #123,R0
            0x51, 0x0A,                       # MOV.B #10,R1
            0xA1, 0xB8,                       # DIVXU.B R1,R0 -> q=12 r=3
            0x20, 0xFE])
    for _ in range(3): e.step()
    chk("DIVXU.B 123/10", (e.R[0] & 0xFF) == 12 and (e.R[0] >> 8) == 3, "R0=%04X" % e.R[0])
    # 5: bit ops on RAM
    e = mk([0x04, 0x88, 0x8D,                 # LDC.B #88,DP
            0x15, 0x20, 0x00, 0x06, 0x00,     # MOV.B #0,@2000:16
            0x15, 0x20, 0x00, 0xC3,           # BSET.B #3,@2000
            0x15, 0x20, 0x00, 0xF3,           # BTST.B #3
            0x20, 0xFE])
    for _ in range(4): e.step()
    chk("BSET/BTST byte in RAM", e.ram[0x2000] == 0x08 and not (e.sr & Z_), "RAM=%02X SR=%04X" % (e.ram[0x2000], e.sr))
    # 6: timer8 compare-match interrupt + RTE
    vec = {48 * 4: [0, 0, 0x02, 0x00]}
    isr = [0x15, 0x20, 0x01, 0x08, 0x20, 0xFE]
    e = mk([0x58, 0x1F, 0x14, 0x04, 0x88, 0x8F,  # (MOV.W #1F14 into R0 only, harmless)
            0x04, 0x88, 0x8D,
            0x5F, 0x40, 0x00,                    # SP=4000
            0x04, 0xFF, 0x8B,                    # BR=FF
            0x05, 0x02, 0x06, 0x40,              # IPRC? (FF02) = 0x40 -> level 4 for timer8
            0x04, 0xFE, 0x8B,                    # BR=FE
            0x05, 0xC2, 0x06, 0x10,              # TCORA = 0x10
            0x05, 0xC0, 0x06, 0x49,              # TCR = CMIEA | CCLR=A | CKS=1
            0x0C, 0x00, 0x00, 0x58,              # ANDC.W #0000,SR -> open interrupts (I=0)
            0x20, 0xFE],
           extra={48 * 4: [0, 0, 0x02, 0x00]})
    # ISR at 0x200: DP=88; ADD.B #1,@2001 ; RTE   (08 = ADD #1)
    e.rom = bytearray(e.rom); e.rom[0x200:0x210] = bytes([0x04, 0x88, 0x8D, 0x15, 0x20, 0x01, 0x08, 0x04, 0xFE, 0x8B, 0x05, 0xC1, 0x06, 0x00, 0x0A]); e.rom = bytes(e.rom)
    for _ in range(3000): e.step()
    chk("timer8 CMIA interrupt fires repeatedly and RTE returns", e.ram[0x2001] >= 3 and e.irq_taken[48] >= 3, "count=%d irq=%d SR=%04X" % (e.ram[0x2001], e.irq_taken[48], e.sr))
    # 7: real ROM reset code
    if rom_path:
        rom = open(rom_path, "rb").read()
        e = H8(rom)
        chk("reset vector -> 0:01F6", (e.cp, e.pc) == (0, 0x01F6), "%d:%04X" % (e.cp, e.pc))
        e = H8(rom)
        n = 0
        while (e.cp, e.pc) != (0, 0x02BE) and n < 200000: e.step(); n += 1
        chk("reset code 0:01F6..02BE sets SP=1F14, DP=EP=TP=88", (e.cp, e.pc) == (0, 0x02BE) and e.R[7] == 0x1F14 and e.dp == e.ep == e.tp == 0x88,
            "after %d insns: PC=%d:%04X SP=%04X DP=%02X EP=%02X TP=%02X" % (n, e.cp, e.pc, e.R[7], e.dp, e.ep, e.tp))
        e = H8(rom)
        e = H8(rom)
        e.step(); e.step()
        chk("first insns: TP=88 then SP=1F14", e.tp == 0x88 and e.R[7] == 0x1F14, "TP=%02X SP=%04X" % (e.tp, e.R[7]))
    ok = all(res)
    print("self-tests: %d/%d passed" % (sum(res), len(res)))
    return ok


def main():
    ap = argparse.ArgumentParser(description="H8/510 emulator for the M-DC1 firmware")
    ap.add_argument("rom", nargs="?", default=None)
    ap.add_argument("--steps", type=int, default=2000000)
    ap.add_argument("--trace-first", type=int, default=0)
    ap.add_argument("--inject-midi", nargs="+", action="append", default=[], metavar="HEX [at STEP]",
                    help='e.g. --inject-midi 903C7F at 1500000 (also HEX@STEP)')
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--spoof-chip-id", action="store_true", help="answer the boot-time TC6116 ID reads (0:BEC4) with the expected signature")
    ap.add_argument("--press", action="append", default=[], metavar="COL,ROW[,FROM[,TO]]",
                    help="hold panel key (COL 0/1 = P4DR strobe bit, ROW 0-5 = P6 bit) from step FROM to TO")
    ap.add_argument("--adc", type=lambda x: int(x, 0), default=0xFFC0, help="value returned by all ADC data registers")
    a = ap.parse_args()
    if a.selftest or a.rom is None:
        ok = selftest(a.rom)
        sys.exit(0 if ok else 1)
    rom = open(a.rom, "rb").read()
    emu = H8(rom, adc_value=a.adc)
    if a.spoof_chip_id: emu.enable_chip_id_spoof()
    injects = []
    for toks in a.inject_midi:
        toks = list(toks)
        step = 0
        if "at" in toks:
            i = toks.index("at"); step = int(toks[i + 1], 0); toks = toks[:i]
        hexs = "".join(toks)
        if "@" in hexs: hexs, st = hexs.split("@"); step = int(st, 0)
        injects.append((step, bytes.fromhex(hexs)))
    for spec in a.press:
        f = [int(x, 0) for x in spec.split(",")]
        col, row = f[0], f[1]
        t0 = f[2] if len(f) > 2 else 0
        injects.append((t0, lambda m, k=(col, row): m.keys.add(k)))
        if len(f) > 3: injects.append((f[3], lambda m, k=(col, row): m.keys.discard(k)))
    reason, info, idle, disp_change = run(emu, a.steps, a.trace_first, injects)
    print("== H8/510 emulation of %s" % a.rom)
    print("instructions executed: %d (cycles ~%d, rough)" % (emu.steps, emu.cycles))
    if reason == "unimpl":
        print("STOPPED: unimplemented/illegal opcode at %d:%04X bytes %s %s" % (info.pc >> 16, info.pc & M, " ".join("%02X" % b for b in info.data), info.why))
    else:
        print("no unimplemented opcode hit")
    print("final PC %d:%04X  SR=%04X  SP=%04X  DP=%02X EP=%02X TP=%02X BR=%02X%s" % (
        emu.cp, emu.pc, emu.sr, emu.R[7], emu.dp, emu.ep, emu.tp, emu.br, "  [SLEEPING]" if emu.sleeping else ""))
    print("interrupts taken (vector: count, entry): " + ", ".join(
        "%d: %d (%d:%04X)" % (v, c, *emu.irq_entry.get(v, (0, 0))) for v, c in sorted(emu.irq_taken.items())) if emu.irq_taken else "interrupts taken: none")
    print("idle loops (windows of 160 consecutive steps, sampled every 2048, that touched <=24 distinct PCs; ISRs inside a window would add PCs):")
    if idle:
        for k, c in sorted(idle.items(), key=lambda kv: -kv[1])[:8]:
            print("  x%-4d %s" % (c, fmt_pc_set(k)))
    else:
        print("  none detected")
    tx = emu.sci[0].txlog
    print("SCI0 TX bytes (%d): %s" % (len(tx), " ".join("%02X" % b for _, b in tx[:200]) + (" ..." if len(tx) > 200 else "")))
    tx1 = emu.sci[1].txlog
    print("SCI1 TX bytes (%d): %s" % (len(tx1), " ".join("%02X" % b for _, b in tx1[:100])))
    r = emu.ram
    print("display buffer 88:24AA..24B9: " + " ".join("%02X" % b for b in r[0x24AA:0x24BA]))
    print("                88:248A..2499: " + " ".join("%02X" % b for b in r[0x248A:0x249A]))
    print("                88:249A..24A9: " + " ".join("%02X" % b for b in r[0x249A:0x24AA]))
    print("display RAM 248A..24B9 last changed at step %d" % disp_change)
    for nm in ("P3", "P4", "P5"):
        c = emu.port_count[nm]
        print("%sDR writes: %d, last value %s" % (nm, c, "%02X" % emu.port_last[nm] if nm in emu.port_last else "-"))
    print("last 12 P3/P4/P5DR writes (step,port,val): " + " ".join("%d:%s=%02X" % x for x in emu.port_log[-12:]))
    exp = rom[0xD724:0xD734]
    ok = all(x == 0 or x == emu.ram[0x2B03 + i] for i, x in enumerate(exp)) if len(rom) > 0xD734 else None
    print("M-DC1 boot sound-chip ID check (0:C044: 88:2B03.. vs ROM 0:D724): %s; 88:256A flags=%04X; 88:1F14 init barrier=%04X" % (
        "PASS" if ok else "FAIL", emu.rd16(0x88256A), emu.rd16(0x881F14)))
    print("sound chip (page A0): %d writes, %d poll-assists (read 64x same addr -> FF once); C7 writes %d" % (
        emu.sound_write_count, emu.sound_assist, emu.c7_writes))
    if emu.unmapped:
        print("unmapped accesses: " + ", ".join("%06X x%d" % kv for kv in list(emu.unmapped.items())[:10]))
    if injects or emu.sci[0].rxq:
        print("SCI0 RX queue left: %d" % len(emu.sci[0].rxq))


if __name__ == "__main__":
    main()
