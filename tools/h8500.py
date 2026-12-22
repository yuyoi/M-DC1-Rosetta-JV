"""Hitachi H8/500 disassembler (max mode, 16-bit pages), a Python port of MAME's h8500dasm.cpp (BSD-3-Clause, AJR).

dis(buf, pc, page=0) -> (text, length). buf is the ROM in the H8's own (big-endian) byte order, so use mdc1_ic10_be.bin.
pc is the 16-bit address inside the page; page is the code page (0-7 for a 512 KB ROM). Reads wrap inside the page.
"""

S_GENERAL = [None, None, None, None, "ADD", "ADDS", "SUB", "SUBS", "OR", None, "AND", None, "XOR", None, "CMP", None,
             "MOV", "LDC", "MOV", "STC", "ADDX", "MULXU", "SUBX", "DIVXU"] + [None] * 8
S_BIT = ["BSET", "BCLR", "BNOT", "BTST"]
S_UNARY = ["SWAP", "EXTS", "EXTU", "CLR", "NEG", "NOT", "TST", "TAS", "SHAL", "SHAR", "SHLL", "SHLR", "ROTL", "ROTR", "ROTXL", "ROTXR"]
S_BRANCH = ["BRA", "BRN", "BHI", "BLS", "BCC", "BCS", "BNE", "BEQ", "BVC", "BVS", "BPL", "BMI", "BGE", "BLT", "BGT", "BLE"]


def s8(x): return x - 256 if x & 0x80 else x
def s16(x): return x - 65536 if x & 0x8000 else x
def bit(x, n): return (x >> n) & 1


def reg(n, w=True): return "FP" if n == 6 else "SP" if n == 7 else "R%d" % n


def creg(n, w):
    if n == 0 and w: return "SR"
    return {1: "CCR", 3: "BR", 4: "EP", 5: "DP", 7: "TP"}.get(n, "CR%d" % n)


def reglist(x):
    out, start = [], -1
    for n in range(9):
        b = bit(x, n) if n < 8 else 0
        if start == -1 and b: start = n
        elif start != -1 and not b:
            out.append(reg(start) + ("" if n - 1 == start else "-" + reg(n - 1))); start = -1
    return "(" + ",".join(out) + ")"


class Dis:
    def __init__(self, buf, page=0):
        self.buf, self.page = buf, page

    def r8(self, a): return self.buf[(self.page << 16) + (a & 0xFFFF)]
    def r16(self, a): return self.r8(a) << 8 | self.r8(a + 1)

    @staticmethod
    def ea_str(ea, disp):                         # disp is the 16-bit pattern
        if ea >= 0xE0:
            if ea >= 0xF0: d = "@(H'%04X, " % disp
            elif -9 <= s16(disp) <= 9: d = "@(%d, " % s16(disp)
            elif s16(disp) < 0: d = "@(-H'%02X, " % ((-s16(disp)) & 0xFFFF)
            else: d = "@(H'%02X, " % disp
            return d + reg(ea & 7) + ")"
        if ea >= 0xB0:
            return "@" + ("-" if (ea & 0xF0) == 0xB0 else "") + reg(ea & 7) + ("+" if (ea & 0xF0) == 0xC0 else "")
        if ea >= 0xA0: return reg(ea & 7)
        return "@H'%04X:16" % disp if bit(ea, 4) else "@H'%02X:8" % (disp & 0xFF)

    def illegal(self, op): return (".DATA.B  H'%02X" % op, 1)

    def general(self, pc, ea):
        eab, disp = 1, 0
        if ea >= 0xE0 or (ea & 0xE7) == 0x05:
            if bit(ea, 4): eab, disp = 3, self.r16(pc + 1)
            else: eab, disp = 2, s8(self.r8(pc + 1)) & 0xFFFF
        w = bool(bit(ea, 3)); op = self.r8(pc + eab); E = lambda: self.ea_str(ea, disp)
        sfx = ".W" if w else ".B"
        if (ea & 0xF8) == 0xA8 and (op & 0xF8) == 0x90:
            return ("%-9s%s, %s" % ("XCH", reg(ea & 7), reg(op & 7)), eab + 1)
        if S_GENERAL[op >> 3]:
            t = "%-9s" % (S_GENERAL[op >> 3] + sfx)
            if (op & 0xF0) == 0x90: t += (creg(op & 7, w) if bit(op, 3) else reg(op & 7)) + ", "
            t += E()
            if (op & 0xF8) == 0x88: t += ", " + creg(op & 7, w)
            elif (op & 0xF0) != 0x90: t += ", " + reg(op & 7)
            return (t, eab + 1)
        if bit(op, 6):
            t = "%-9s" % (S_BIT[(op >> 4) & 3] + sfx)
            t += "#%d" % (op & 0x0F) if bit(op, 7) else reg(op & 7)
            return (t + ", " + E(), eab + 1)
        if (op & 0xF0) == 0x10 and ((ea & 0xF8) == 0xA0 or op >= 0x13):
            return ("%-9s%s" % (S_UNARY[op & 15] + sfx, E()), eab + 1)
        if (op & 0xFC) == 0x04 and (ea & 0xF0) != 0xA0:
            t = "%-9s" % (("MOV" if bit(op, 1) else "CMP") + sfx)
            if bit(op, 0): t += "#H'%04X" % self.r16(pc + eab + 1)
            else: t += "#H'%02X" % self.r8(pc + eab + 1)
            return (t + ", " + E(), eab + (3 if bit(op, 0) else 2))
        if (op & 0xFA) == 0x08:
            return ("%-9s#%s%d, %s" % ("ADD" + sfx, "-" if bit(op, 2) else "", 2 if bit(op, 0) else 1, E()), eab + 1)
        if op == 0x00:
            op2 = self.r8(pc + eab + 1)
            if (op2 & 0xA8) == 0x80 and (ea & 0xF0) != 0xA0:
                t = "%-9s" % (("MOVTPE" if bit(op2, 4) else "MOVFPE") + sfx)
                t += (reg(op2 & 7) + ", " + E()) if bit(op2, 4) else (E() + ", " + reg(op2 & 7))
                return (t, eab + 2)
            if (op2 & 0xE8) == 0xA0 and (ea & 0xF8) == 0xA0:
                return ("%-9s%s, %s" % ("DSUB.B" if bit(op2, 4) else "DADD.B", reg(ea & 7), reg(op2 & 7)), eab + 2)
        return self.illegal(ea)

    def misc(self, pc, ea):
        op = self.r8(pc + 1)
        if ea == 0x11 and op >= 0xD0:
            eab, disp = 1, 0
            if op >= 0xE0:
                if bit(op, 4): eab, disp = 3, self.r16(pc + 2)
                else: eab, disp = 2, s8(self.r8(pc + 2)) & 0xFFFF
            return ("%-9s%s" % ("JSR" if bit(op, 3) else "JMP", self.ea_str(op, disp)), eab + 1)
        if ea == 0x11 and op >= 0xC0:
            return ("%-9s@%s" % ("PJSR" if bit(op, 3) else "PJMP", reg(op & 7)), 2)
        if (op & 0xF8) == 0xB8:
            c = {0x01: "F", 0x06: "NE", 0x07: "EQ"}.get(ea, "?")
            return ("%-9s%s, H'%04X" % ("SCB/" + c, reg(op & 7), (pc + 3 + s8(self.r8(pc + 2))) & 0xFFFF), 3)
        if ea == 0x11 and (op & 0xF7) == 0x14:
            if bit(op, 3): return ("%-9s#H'%04X" % ("PRTD", self.r16(pc + 2)), 4)
            return ("%-9s#H'%02X" % ("PRTD", self.r8(pc + 2)), 3)
        if ea == 0x11 and op == 0x19: return ("PRTS", 2)
        return self.illegal(ea)

    def immop(self, pc, w):
        imm = self.r16(pc + 1) if w else self.r8(pc + 1); op = self.r8(pc + (3 if w else 2))
        ok = (op & 0xF0) != 0x90 if S_GENERAL[op >> 3] else ((op & 0xC8) == 0x48 and op < 0x70)
        if ok:
            sfx = ".W" if w else ".B"
            if (op & 0xC8) == 0x48: t = "%-9s" % ((S_GENERAL[(op & 0xF0) >> 3] or "?") + "C" + sfx)
            else: t = "%-9s" % (S_GENERAL[op >> 3] + sfx)
            t += ("#H'%04X" if w else "#H'%02X") % imm + ", "
            t += creg(op & 7, w) if (bit(op, 3) and 0x48 <= op < 0x90) else reg(op & 7)
            return (t, 4 if w else 3)
        return self.illegal(0x0C if w else 0x04)

    def dis(self, pc):
        op = self.r8(pc)
        if op >= 0xA0 or (op & 0xE7) == 0x05: return self.general(pc, op)
        if op >= 0x60:
            w = bool(bit(op, 3)); disp = s8(self.r8(pc + 1)) & 0xFFFF
            ea = self.ea_str((0xE6 if op >= 0x80 else 0x05) | (op & 8), disp)
            sfx = ".W" if w else ".B"
            t = "%-9s" % ("MOV" + sfx)
            return (t + (reg(op & 7) + ", " + ea if bit(op, 4) else ea + ", " + reg(op & 7)), 2)
        if op >= 0x40:
            w = bool(bit(op, 3)); n = "MOV" if bit(op, 4) else "CMP"
            imm = "#H'%04X" % self.r16(pc + 1) if w else "#H'%02X" % self.r8(pc + 1)
            return ("%-9s%s, %s" % (n + (".W" if w else ".B"), imm, reg(op & 7)), 3 if w else 2)
        if op >= 0x20:
            if bit(op, 4): return ("%-9sH'%04X" % (S_BRANCH[op & 15], (pc + 3 + s16(self.r16(pc + 1))) & 0xFFFF), 3)
            return ("%-9sH'%04X" % (S_BRANCH[op & 15], (pc + 2 + s8(self.r8(pc + 1))) & 0xFFFF), 2)
        if op == 0x00: return ("NOP", 1)
        if op in (0x03, 0x13): return ("%-9s@H'%02X%04X" % ("PJMP" if bit(op, 4) else "PJSR", self.r8(pc + 1), self.r16(pc + 2)), 4)
        if op in (0x01, 0x06, 0x07, 0x11): return self.misc(pc, op)
        if op == 0x02: return ("%-9s@SP+, %s" % ("LDM.W", reglist(self.r8(pc + 1))), 2)
        if op in (0x04, 0x0C): return self.immop(pc, bool(bit(op, 3)))
        if op == 0x08:
            v = self.r8(pc + 1); return ("%-9s%s" % ("TRAPA", "#H'%02X" % (v & 15) if (v & 0xF0) == 0x10 else "illegal"), 2)
        if op == 0x09: return ("TRAP/VS", 1)
        if op == 0x0A: return ("RTE", 1)
        if op in (0x0E, 0x1E):
            if bit(op, 4): return ("%-9sH'%04X" % ("BSR", (pc + 3 + s16(self.r16(pc + 1))) & 0xFFFF), 3)
            return ("%-9sH'%04X" % ("BSR", (pc + 2 + s8(self.r8(pc + 1))) & 0xFFFF), 2)
        if op == 0x0F: return ("%-9sFP" % "UNLK", 1)
        if op in (0x10, 0x18): return ("%-9s@H'%04X" % ("JSR" if bit(op, 3) else "JMP", self.r16(pc + 1)), 3)
        if op == 0x12: return ("%-9s%s, @-SP" % ("STM.W", reglist(self.r8(pc + 1))), 2)
        if op in (0x14, 0x1C):
            return ("%-9s%s" % ("RTD", "#H'%04X" % self.r16(pc + 1) if bit(op, 3) else "#H'%02X" % self.r8(pc + 1)), 3 if bit(op, 3) else 2)
        if op in (0x17, 0x1F):
            return ("%-9sFP, %s" % ("LINK", "#H'%04X" % self.r16(pc + 1) if bit(op, 3) else "#H'%02X" % self.r8(pc + 1)), 3 if bit(op, 3) else 2)
        if op == 0x19: return ("RTS", 1)
        if op == 0x1A: return ("SLEEP", 1)
        return self.illegal(op)


def listing(buf, page, start, end):
    d = Dis(buf, page); pc = start; out = []
    while pc < end:
        t, n = d.dis(pc)
        out.append("%d:%04X  %-12s %s" % (page, pc, " ".join("%02X" % d.r8(pc + i) for i in range(n)), t)); pc += n
    return out


if __name__ == "__main__":
    import sys
    buf = open(sys.argv[1], "rb").read(); page = int(sys.argv[2]); a = int(sys.argv[3], 16); b = int(sys.argv[4], 16)
    print("\n".join(listing(buf, page, a, b)))
