"""Writes firmware/mdc1_panel/patchdef.h: default, lowest and highest value of every patch byte, read from the parameter table in IC10
(0:C904, 3 bytes per parameter: default, min, max; signed ones are sent as value + 40h). python -I tools/gen_patchdef.py"""
import os
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); b = open(R + '/dumps/mdc1_ic10_be.bin', 'rb').read()
PATCH, TONE = (0xEE, 34), (0x110, 117)                                       # first parameter number, count (sizes from the address map at 0:CF66)
def rec(p):
    d, lo, hi = b[0xC904 + 3 * p:0xC904 + 3 * p + 3]
    return [(x + 0x40) & 0x7F for x in (d, lo, hi)] if lo & 0x80 else [d, lo, hi]
def table(name, first, n):
    v = [rec(first + i) for i in range(n)]; assert all(lo <= d <= hi < 128 for d, lo, hi in v), name
    return 'static const uint8_t %s[%d][3] = {\n%s};\n' % (name, n, ''.join('  ' + ' '.join('{%d,%d,%d},' % tuple(x) for x in v[i:i + 12]) + '\n' for i in range(0, n, 12)))
open(R + '/firmware/mdc1_panel/patchdef.h', 'w', newline='\n').write('// Made by tools/gen_patchdef.py. {default, lowest, highest} as sent over MIDI. The M-DC1 IGNORES a value outside its range (the old one stays).\n#pragma once\n#include <stdint.h>\nnamespace patchdef {\n' + table('COMMON', *PATCH) + table('TONE', *TONE) + '}\n')
