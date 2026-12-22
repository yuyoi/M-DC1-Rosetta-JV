"""Recursive-descent disassembly of the M-DC1 firmware (mdc1_ic10_be.bin, big-endian H8/510, max mode).
Starts from every vector in the table at 0x0000, follows branches, JSR/BSR and PJSR/PJMP (page changes), writes docs/disasm.txt.
Jump tables and indirect jumps (JMP @Rn) are NOT followed: those spots are marked '; indirect' for a later pass.
Usage: python -I tools/analyze.py [rom] [out]
"""
import re, sys
sys.path.insert(0, __file__.rsplit("tools", 1)[0] + "tools")
from h8500 import Dis

rom = open(sys.argv[1] if len(sys.argv) > 1 else "dumps/mdc1_ic10_be.bin", "rb").read()
out = sys.argv[2] if len(sys.argv) > 2 else "docs/disasm.txt"
HEX = re.compile(r"H'([0-9A-F]+)")

def vec_targets():
    t = set()
    for i in range(0, 0x100, 4):
        v = int.from_bytes(rom[i:i + 4], "big")
        if v in (0, 0xFFFFFFFF): continue
        t.add((v >> 16 & 0xFF, v & 0xFFFF))
    return t

code = {}          # (page, pc) -> (text, length)
calls = {}         # (page, pc) -> set of callers
work = [(p, a, None) for p, a in sorted(vec_targets())]
for p, a, _ in work: calls.setdefault((p, a), set()).add((-1, 0))
indirect = set()

def push(p, a, frm):
    calls.setdefault((p, a), set()).add(frm)
    work.append((p, a, frm))

while work:
    page, pc, frm = work.pop()
    while True:
        if (page << 16) + pc >= len(rom) or (page, pc) in code: break
        d = Dis(rom, page); text, n = d.dis(pc)
        code[(page, pc)] = (text, n)
        mn = text.split()[0]
        if text.startswith(".DATA"): break
        m = HEX.findall(text)
        nxt = (pc + n) & 0xFFFF
        if mn in ("RTS", "RTE", "PRTS", "RTD", "PRTD", "SLEEP"): break
        if mn == "BRA":
            push(page, int(m[-1], 16), (page, pc)); break
        if re.match(r"B(RN|HI|LS|CC|CS|NE|EQ|VC|VS|PL|MI|GE|LT|GT|LE)$", mn) or mn.startswith("SCB/"):
            push(page, int(m[-1], 16), (page, pc))
        elif mn == "BSR": push(page, int(m[-1], 16), (page, pc))
        elif mn in ("JMP", "JSR"):
            mm = re.match(r"(JMP|JSR)\s+@H'([0-9A-F]{4})$", text)
            if mm: push(page, int(mm.group(2), 16), (page, pc))
            else: indirect.add((page, pc))
            if mn == "JMP": break
        elif mn in ("PJMP", "PJSR"):
            mm = re.match(r"(PJMP|PJSR)\s+@H'([0-9A-F]{2})([0-9A-F]{4})$", text)
            if mm: push(int(mm.group(2), 16), int(mm.group(3), 16), (page, pc))
            else: indirect.add((page, pc))
            if mn == "PJMP": break
        pc = nxt

keys = sorted(code)
with open(out, "w") as f:
    f.write("; M-DC1 firmware IC10, recursive descent. %d instructions, %d entry points\n" % (len(code), len(calls)))
    last = None
    for k in keys:
        page, pc = k; text, n = code[k]
        if last is not None and (last[0] != page or last[1] != pc):
            f.write("\n")
        if k in calls and any(c[0] != -1 or True for c in calls[k]):
            kind = "vec" if (-1, 0) in calls[k] else "sub"
            f.write("; ---- %s_%d%04X  (from %d)\n" % (kind, page, pc, len([c for c in calls[k] if c[0] != -1])))
        raw = " ".join("%02X" % rom[(page << 16) + ((pc + i) & 0xFFFF)] for i in range(n))
        f.write("%d:%04X  %-14s %s%s\n" % (page, pc, raw, text, "   ; indirect" if k in indirect else ""))
        last = (page, (pc + n) & 0xFFFF)
print("instructions", len(code), "entries", len(calls), "indirect", len(indirect), "->", out)
