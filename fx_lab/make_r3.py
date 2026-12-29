"""The chip 3 image: backend ROM (what is in the unit now) + the SAM engine + the gull, two tables:
5:0000 NEW gull table = the default, the card in RAM points here after start-up. Short loops, a FILTER PER STEP, only loops whose end sums to zero and that keep the chip's block rule. Every step the tail way.
       Made for a patch with FILTER TYPE OFF (then the rows' filter is used as it is).
5:2000 old gull table (long loops), steps down by looks = the fallback that needs no signal from inside a loop. Its 16-byte card is at 5:1FF0: copy it to E220 (other bank, other first loop). Clean only with few keys at or under the root.
Writes build/mdc1_sam_r3_be.bin (H8 order) and build/mdc1_sam_r3_t48.bin (for the T48).   make_r3.py"""
import sys, pickle, hashlib; sys.path[:0] = ['tools', 'fx_lab']; import build_sam as B, ram_gull as G
def image(pkl='fx_lab/gull/long.pkl', verbose=False, pkl3=None):
    """-> image, assembler, sounds, the default table, its info, its (steps up, down), the old table.  image.new = (old table, its sound entry, info, steps)"""
    import os; pkl3 = pkl3 or os.environ.get('PKL3', 'fx_lab/gull/short.pkl')
    d = pickle.load(open(pkl, 'rb')); steps, banks = d['steps'][1]; t12, first, info = G.rows(steps, d['P'], d['NP'], banks[0]); tab, t0, ud = B.table(t12, first, filt=G.rows.filt); sndo = [(4, 0x3D040, banks[0], first[0], first[1], 5, 0x2000, t0)]
    d3 = pickle.load(open(pkl3, 'rb')); steps, banks = d3['steps'][1]; t12, first3, info3 = G.rows(steps, d3['P'], d3['NP'], banks[0]); tab3, t03, ud3 = B.table(t12, first3, True, True, filt=G.rows.filt, bank=banks[0]); image.k3 = dict(B.table.info); assert len(tab3) <= 0x1FF0 and len(tab) <= 0x2000, (len(tab3), len(tab)); snd = [(4, 0x3D040, banks[0], first3[0], first3[1], 5, 0, t03)]
    assert image.k3['over'] == 0 and image.k3['block'] == 0 and image.k3['looks'] == 0 and image.k3['upk'] == image.k3['up'], image.k3          # every step of the default table has a zero-sum end and keeps the block rule
    img, a = B.build(snd, {0x50000: tab3, 0x52000: tab, 0x51FF0: B.defaults(sndo, 1, a_labels(snd))[32:48]}, verbose=verbose); image.new = (tab, sndo, info, ud); return img, a, snd, tab3, info3, ud3, tab
def a_labels(snd): return B.engine(snd, 1).labels
if __name__ == '__main__':
    img, a, snd, tab, info, ud, tabo = image(verbose=True); tabo, sndo, infoo, udo = image.new; old = open('build/mdc1_backend_be.bin', 'rb').read(); ch = [i for i in range(len(img)) if img[i] != old[i]]
    sw = bytearray(img); sw[0::2], sw[1::2] = img[1::2], img[0::2]; open('build/mdc1_sam_r3_be.bin', 'wb').write(img); open('build/mdc1_sam_r3_t48.bin', 'wb').write(sw)
    print('default table:', info, 'steps up %d, down %d, %d bytes at 5:0000' % (*ud, len(tab)), '| steps by kind:', image.k3); print('old table:', infoo, 'steps up %d, down %d, %d bytes at 5:2000, card at 5:1FF0 %s' % (*udo, len(tabo), img[0x51FF0:0x52000].hex())); print('%d bytes differ from the ROM in the unit, in %05X..%05X' % (len(ch), ch[0], ch[-1])); print('be  sha1', hashlib.sha1(img).hexdigest()); print('t48 sha1', hashlib.sha1(sw).hexdigest(), len(sw), 'bytes')
