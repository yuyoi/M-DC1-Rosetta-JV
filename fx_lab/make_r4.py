"""The chip 3 image, revision 4: backend ROM (what is in the unit now) + the SAM engine with the no-loop mode + the gull twice, on ONE patch (the marker patch):
keys up to 72 (marker wave 4:3D040) : the gull as PIECES PLAYED ONCE. Row table 5:4000, piece list from 6:0000 (8 bytes a piece).
keys 73 to 84 (marker wave 5:BEE82)  : the gull on LOOPS (the table of make_r3, 5:0000), for comparing on the unit. Its root lies an octave higher, so it sounds an octave lower on those keys.
5:2000 old loop table, its 16-byte card at 5:1FF0 (as in make_r3). The piece sound's card is also at 5:4040, the loop sound's (with the first marker) at 5:4050: POKE one to E220 to change what keys up to 72 play.
Writes build/mdc1_sam_r4_be.bin (H8 order) and build/mdc1_sam_r4_t48.bin (for the T48).   make_r4.py [once.pkl]"""
import sys, os, pickle, hashlib; sys.path[:0] = ['tools', 'fx_lab']; import numpy as np, build_sam as B, ram_gull as G, make_r3 as M
MARK, MARK2 = (4, 0x3D040), (5, 0xBEE82)
def pieces(pkl, lead=1, npc=10 ** 9, lvb=170, pfac=1.0):
    """-> row table, piece list, the silent place the voice starts on (bank 2), the plan"""
    from loops_fit import W as WV; po = pickle.load(open(pkl, 'rb')); lst = bytearray()
    PC = lambda bk, ad, s0, fl=0: bytes([fl, ad >> 16, ad >> 8 & 255, ad & 255, s0 >> 16 & 15, int(B.nibs(bk)[ad >> 4]) << 4 | bk, s0 >> 8 & 255, s0 & 255])          # 8 bytes: 80 = end | address high | address low | running sum high digit | exponent + bank | running sum low word
    for (bk, ad), s0 in zip(po['where'][:npc], po['sum0']): lst += PC(int(bk), int(ad), int(s0) & 0xFFFFF)
    z = np.flatnonzero(np.convolve(WV[2 << 20:3 << 20] == 0, np.ones(64), 'valid') == 64); z = int(z[z > 0x1000][0]); lst = bytearray(PC(2, z + 40, 0) * lead) + lst + PC(2, z + 40, 0, 0x80); fac = int(round(0x8000 * B.CAL * pfac))
    tab = bytes([0, 2, 0xFD, 6, 0, 0, po['N'], 0, fac >> 8, fac & 255, lvb, 0, 0, 0x80]) + bytes([0, 0, 0xFE]) + bytes(11) + bytes(B.ROWN); return tab, bytes(lst), z, po
def image(once=None, verbose=False):
    once = once or os.environ.get('ONCE', 'fx_lab/gull/once.pkl'); tab, lst, z, po = pieces(once); assert len(tab) <= 0x40 and 0x60000 + len(lst) <= 0x80000, len(lst)
    d = pickle.load(open('fx_lab/gull/long.pkl', 'rb')); steps, banks = d['steps'][1]; t12, first, info = G.rows(steps, d['P'], d['NP'], banks[0]); tabo, t0, ud = B.table(t12, first, filt=G.rows.filt); sndo = [(*MARK, banks[0], first[0], first[1], 5, 0x2000, t0)]
    d3 = pickle.load(open(os.environ.get('PKL3', 'fx_lab/gull/short.pkl'), 'rb')); steps, banks = d3['steps'][1]; t12, first3, info3 = G.rows(steps, d3['P'], d3['NP'], banks[0]); tab3, t03, ud3 = B.table(t12, first3, True, True, filt=G.rows.filt, bank=banks[0]); k3 = dict(B.table.info)
    assert len(tab3) <= 0x1FF0 and len(tabo) <= 0x2000 and k3['over'] == 0 and k3['block'] == 0 and k3['looks'] == 0 and k3['upk'] == k3['up'], k3
    sp, sl = (*MARK, 2, z, 32, 5, 0x4000, 2), (banks[0], first3[0], first3[1], 5, 0, t03); snd = [sp, (*MARK2, *sl)]; lab = B.engine(snd, 1).labels; card = lambda s: bytes(B.defaults([s], 1, lab)[32:48])
    img, a = B.build(snd, {0x50000: tab3, 0x52000: tabo, 0x51FF0: card(sndo[0]), 0x54000: tab, 0x54040: card(sp), 0x54050: card((*MARK, *sl)), 0x60000: lst}, verbose=verbose)
    image.info = dict(pieces=len(po['where']), list=len(lst), z=z, loops=info3, k3=k3, once=once); return img, a, snd, po
if __name__ == '__main__':
    img, a, snd, po = image(sys.argv[1] if len(sys.argv) > 1 else None, verbose=True); old = open('build/mdc1_backend_be.bin', 'rb').read(); ch = [i for i in range(len(img)) if img[i] != old[i]]
    sw = bytearray(img); sw[0::2], sw[1::2] = img[1::2], img[0::2]; open('build/mdc1_sam_r4_be.bin', 'wb').write(img); open('build/mdc1_sam_r4_t48.bin', 'wb').write(sw)
    print(image.info); print('%d bytes differ from the ROM in the unit, in %05X..%05X; in page 0: %s' % (len(ch), ch[0], ch[-1], ['%04X' % i for i in ch if i < 0x10000][:40])); print('be  sha1', hashlib.sha1(img).hexdigest()); print('t48 sha1', hashlib.sha1(sw).hexdigest(), len(sw), 'bytes')
