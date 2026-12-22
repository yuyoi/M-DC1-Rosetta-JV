import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h8emu
for name in ('dumps/mdc1_ic10_be.bin','build/mdc1_backend_be.bin'):
    emu = h8emu.H8(open(name,'rb').read()); emu.enable_chip_id_spoof()
    h8emu.run(emu, 14_500_000, 0, [])
    nz=[i for i in range(0xE000,0x10000) if emu.ram[i]]
    print(name,'nonzero RAM in E000-FFFF after boot:',len(nz), [hex(i) for i in nz[:6]])
    if 'backend' in name:
        emu.inject_midi(bytes([0xF0,0x7D,0x03, 0x0,0x2,0x0,0x0, 0x0A,0x05, 0xF7]))   # poke 0x88:0200 = A5? no: addr nibbles 0 2 0 0 = 0x0200
        h8emu.run(emu, 300_000, 0, [])
        print('poke 0x0200 <- A5 :', hex(emu.ram[0x0200]))
        emu.inject_midi(bytes([0xF0,0x7D,0x02, 0x0,0x2,0x0,0x0, 0x01, 0xF7])); h8emu.run(emu, 300_000, 0, [])
        print('TX after peek:', ' '.join('%02X'%b for _,b in emu.sci[0].txlog))
        # normal MIDI still reaches the firmware: note-on + check ring/inputs untouched
        print('SCI0 rx queue left', len(emu.sci[0].rxq), 'F800 state', emu.ram[0xF800])
