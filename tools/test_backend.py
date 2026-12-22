"""Boots a ROM image in the emulator, sends a backend PEEK over the MIDI input and shows what comes out of MIDI out.
python -I tools/test_backend.py build/mdc1_backend_be.bin [peekaddr_hex count]"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h8emu
rom = open(sys.argv[1], 'rb').read()
addr = int(sys.argv[2], 16) if len(sys.argv) > 2 else 0x248A
n = int(sys.argv[3]) if len(sys.argv) > 3 else 8
emu = h8emu.H8(rom); emu.enable_chip_id_spoof()
nib = [(addr >> s) & 15 for s in (12, 8, 4, 0)]
msg = bytes([0xF0, 0x7D, 0x02] + nib + [n, 0xF7])
BOOT = 14_500_000
h8emu.run(emu, BOOT, 0, [(BOOT - 1, msg)] if False else [])
print('booted, display', emu.ram[0x248A:0x2492].hex(' '))
emu.inject_midi(msg)
h8emu.run(emu, 600_000, 0, [])
tx = [b for _, b in emu.sci[0].txlog]
print('scratch RAM F800:', emu.ram[0xF800:0xF810].hex(' '))
print('TX:', ' '.join('%02X' % b for b in tx))
if len(tx) > 4 and tx[:3] == [0xF0, 0x7D, 0x02] and tx[-1] == 0xF7:
    d = tx[3:-1]; got = bytes((d[i] << 4) | d[i + 1] for i in range(0, len(d) - 1, 2))
    print('decoded', got.hex(' '), '| ram', emu.ram[addr:addr + n].hex(' '), '| MATCH' if got == bytes(emu.ram[addr:addr + n]) else '| MISMATCH')
