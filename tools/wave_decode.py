"""Turns raw M-DC1 wave ROM data into 16-bit audio, the way the sound chip does (tools/ref_nuked/pcm.cpp): every byte is a step, signed, shifted
left by a 4-bit exponent that is shared by 16 bytes. The exponents of a 1 MB bank sit at its start: address (offset >> 5), low nibble first."""
import numpy as np
def steps(rom, a, n):
    a = np.arange(a, a + n); d = np.frombuffer(rom, np.uint8); e = d[(a & ~0xFFFFF) | (a & 0xFFFFF) >> 5]
    return d[a].astype(np.int8).astype(np.int64) << np.where(a & 16, e >> 4, e & 15)
def pcm(rom, a, n):
    """n samples from a, as the running sum in the chip's 20-bit scale -> float -1..1"""
    return np.cumsum(steps(rom, a, n)) / 2 ** 19
u = lambda b: int.from_bytes(b, 'big')
def tables(rom):
    """(patch names, waves [(name, [sample numbers])], samples [(start, loop, end, root key)]) from the pointers in the header"""
    n, sa, wa, pa = u(rom[0x60:0x62]), u(rom[0x80:0x84]), u(rom[0x84:0x88]), u(rom[0x8C:0x90]); name = lambda a: rom[a:a + 12].decode('latin1').strip()
    waves = [(name(a), [x for x in (u(rom[a + 28 + 2 * i:a + 30 + 2 * i]) for i in range(16)) if x != 0xFFFF]) for a in range(wa, wa + 256 * 0x3C, 0x3C)]
    return [name(pa + i * 0x16A) for i in range(255)], waves, [(u(r[1:4]), u(r[4:7]), u(r[7:10]), r[13]) for r in (rom[sa + 18 * i:sa + 18 * i + 18] for i in range(n))]
