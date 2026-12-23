"""Tiny H8/500 (max mode) assembler: only the forms the M-DC1 patches need. Encodings are taken from the
firmware itself and checked by decoding the output with tools/h8500.py (see build_backend.py, which prints the listing).

Usage: a = Asm(page, org); a.mov_b_imm(0,0x7D); a.bne('lbl'); a.label('lbl'); code = a.assemble()
Registers are numbers 0-7 (R0..R5, FP=6, SP=7). abs16 data accesses are DP-relative (DP = 0x88 for RAM),
@Rn / @(d,Rn) accesses use EP.
"""
import struct


class Asm:
    def __init__(self, page, org):
        self.page, self.org = page, org
        self.items = []          # (kind, payload)
        self.labels = {}
        self.size = 0

    # --- plumbing -----------------------------------------------------
    def raw(self, *b):
        self.items.append(('raw', bytes(b))); self.size += len(b)

    def label(self, name):
        assert name not in self.labels, name
        self.labels[name] = self.org + self.size

    def _br(self, opc, name):
        self.items.append(('br8', (opc, name, self.org + self.size))); self.size += 2

    def _br16(self, opc, name):
        self.items.append(('br16', (opc, name, self.org + self.size))); self.size += 3

    def _abs(self, opc, name):
        self.items.append(('abs', (opc, name))); self.size += 3

    # --- moves ----------------------------------------------------------
    def mov_b_imm(self, r, v): self.raw(0x50 + r, v & 0xFF)
    def mov_w_imm(self, r, v): self.raw(0x58 + r, v >> 8, v & 0xFF)
    def mov_b_abs_r(self, r, a): self.raw(0x15, a >> 8, a & 0xFF, 0x80 + r)      # r = @a
    def mov_b_r_abs(self, a, r): self.raw(0x15, a >> 8, a & 0xFF, 0x90 + r)      # @a = r
    def mov_w_abs_r(self, r, a): self.raw(0x1D, a >> 8, a & 0xFF, 0x80 + r)
    def mov_w_r_abs(self, a, r): self.raw(0x1D, a >> 8, a & 0xFF, 0x90 + r)
    def mov_b_imm_abs(self, a, v): self.raw(0x15, a >> 8, a & 0xFF, 0x06, v & 0xFF)
    def clr_b_abs(self, a): self.raw(0x15, a >> 8, a & 0xFF, 0x13)
    def inc_b_abs(self, a): self.raw(0x15, a >> 8, a & 0xFF, 0x08)               # ADD.B #1,@a
    def mov_b_r_r(self, d, s): self.raw(0xA0 + s, 0x80 + d)                      # MOV.B Rs,Rd
    def mov_w_r_r(self, d, s): self.raw(0xA8 + s, 0x80 + d)
    def clr_w(self, r): self.raw(0xA8 + r, 0x13)
    def mov_b_ind_r(self, r, n, inc=False): self.raw((0xC0 if inc else 0xD0) + n, 0x80 + r)   # r = @Rn / @Rn+
    def mov_b_r_ind(self, n, r, inc=False): self.raw((0xC0 if inc else 0xD0) + n, 0x90 + r)   # @Rn = r
    def mov_b_idx_r(self, r, d, n): self.raw(0xF0 + n, d >> 8, d & 0xFF, 0x80 + r)            # r = @(d,Rn)
    def mov_b_r_idx(self, d, n, r): self.raw(0xF0 + n, d >> 8, d & 0xFF, 0x90 + r)            # @(d,Rn) = r
    def mov_b_a8_r(self, r, a): self.raw(0x60 + r, a)                            # r = @a:8 (BR page)
    def mov_b_r_a8(self, a, r): self.raw(0x70 + r, a)
    def bclr_a8(self, a, bit): self.raw(0x05, a, 0xD0 + bit)                    # BCLR.B #bit,@a:8
    # --- alu ------------------------------------------------------------
    def cmp_b_imm(self, r, v): self.raw(0x40 + r, v & 0xFF)
    def cmp_b_imm_abs(self, a, v): self.raw(0x15, a >> 8, a & 0xFF, 0x04, v & 0xFF)
    def cmp_b_r_r(self, d, s): self.raw(0xA0 + s, 0x70 + d)                      # CMP.B Rs,Rd
    def add_b_imm(self, r, v): self.raw(0x04, v & 0xFF, 0x20 + r)
    def sub_b_imm(self, r, v): self.raw(0x04, v & 0xFF, 0x30 + r)
    def and_b_imm(self, r, v): self.raw(0x04, v & 0xFF, 0x50 + r)
    def or_b_imm(self, r, v): self.raw(0x04, v & 0xFF, 0x40 + r)
    def cmp_w_imm(self, r, v): self.raw(0x48 + r, v >> 8, v & 0xFF)
    def and_w_imm(self, r, v): self.raw(0x0C, v >> 8, v & 0xFF, 0x50 + r)
    def add_w_imm(self, r, v): self.raw(0x0C, v >> 8, v & 0xFF, 0x20 + r)
    def sub_w_imm(self, r, v): self.raw(0x0C, v >> 8, v & 0xFF, 0x30 + r)
    def add_w_r_r(self, d, s): self.raw(0xA8 + s, 0x20 + d)                      # ADD.W Rs,Rd
    def shll_b(self, r): self.raw(0xA0 + r, 0x1A)
    def shlr_b(self, r): self.raw(0xA0 + r, 0x1B)
    def shll_w(self, r): self.raw(0xA8 + r, 0x1A)
    def btst_b(self, r, bit): self.raw(0xA0 + r, 0xF0 + bit)
    def xor_b_r_r(self, d, s): self.raw(0xA0 + s, 0x60 + d)                      # XOR.B Rs,Rd
    def or_b_r_r(self, d, s): self.raw(0xA0 + s, 0x40 + d)                       # OR.B Rs,Rd
    def add_b_r_r(self, d, s): self.raw(0xA0 + s, 0x20 + d)                      # ADD.B Rs,Rd
    def dec_b_abs(self, a): self.raw(0x15, a >> 8, a & 0xFF, 0x0C)               # ADD.B #-1,@a
    def tst_b(self, r): self.raw(0xA0 + r, 0x16)
    def tst_b_abs(self, a): self.raw(0x15, a >> 8, a & 0xFF, 0x16)
    def inc_w(self, r): self.raw(0xA8 + r, 0x08)
    def push(self, r): self.raw(0xBF, 0x90 + r)
    def pop(self, r): self.raw(0xCF, 0x80 + r)
    def btst_a8(self, a, bit): self.raw(0x05, a, 0xF0 + bit)                    # Z = the bit is 0
    def mov_b_imm_a8(self, a, v): self.raw(0x05, a, 0x06, v & 0xFF)
    def dec_w(self, r): self.raw(0xA8 + r, 0x0C)                                 # ADD.W #-1,Rd
    def bset_a8(self, a, bit): self.raw(0x05, a, 0xC0 + bit)
    def mov_w_idx_r(self, r, d, n): self.raw(0xF8 + n, d >> 8, d & 0xFF, 0x80 + r)            # r = @(d,Rn).W
    # @(d8,Rn) forms: R4/R5 go through EP
    def mov_b_r_d8(self, d, n, r): self.raw(0xE0 + n, d, 0x90 + r)
    def mov_w_r_d8(self, d, n, r): self.raw(0xE8 + n, d, 0x90 + r)
    def mov_b_d8_r(self, r, d, n): self.raw(0xE0 + n, d, 0x80 + r)
    def tst_b_d8(self, d, n): self.raw(0xE0 + n, d, 0x16)
    def ldc_ep(self, v): self.raw(0x04, v, 0x8C)
    def bpl(self, n): self._br(0x2A, n)
    # --- flow -----------------------------------------------------------
    def bra(self, n): self._br(0x20, n)
    def bcc(self, n): self._br(0x24, n)      # carry clear: unsigned >=
    def bcs(self, n): self._br(0x25, n)      # carry set:   unsigned <
    def bne(self, n): self._br(0x26, n)
    def beq(self, n): self._br(0x27, n)
    def bra16(self, n): self._br16(0x30, n)
    def jmp(self, n): self._abs(0x10, n)
    def jsr(self, n): self._abs(0x18, n)
    def rts(self): self.raw(0x19)
    def pjmp(self, page, off): self.raw(0x13, page, off >> 8, off & 0xFF)

    # --- finish ---------------------------------------------------------
    def assemble(self):
        out = bytearray()
        for kind, p in self.items:
            if kind == 'raw':
                out += p
            elif kind == 'br8':
                opc, name, at = p
                d = self.labels[name] - (at + 2)
                assert -128 <= d <= 127, 'branch to %s out of range (%d) at %04X' % (name, d, at)
                out += bytes([opc, d & 0xFF])
            elif kind == 'br16':
                opc, name, at = p
                d = self.labels[name] - (at + 3)
                out += bytes([opc, (d >> 8) & 0xFF, d & 0xFF])
            elif kind == 'abs':
                opc, name = p
                a = self.labels[name]
                out += bytes([opc, a >> 8, a & 0xFF])
        assert len(out) == self.size
        return bytes(out)
