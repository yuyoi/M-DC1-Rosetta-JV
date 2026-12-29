"""The chip 3 image, revision 5 = revision 4 (make_r4: the SAM engine with the no-loop mode, both gulls on one patch) on top of BACKEND v3 (tools/build_backend.py 3):
LOAD blocks into RAM, CALL code, PEEKX any page, read and write the sound chip, MIDI through our own message. With those the real unit can be tested and tuned from the PC with no further burn
(fx_lab/unit_link.py): a changed engine goes into RAM and the three hooks are switched to it.
Writes build/mdc1_sam_r5_be.bin (H8 order) and build/mdc1_sam_r5_t48.bin (for the T48).   make_r5.py [once.pkl]"""
import sys, os, hashlib, subprocess; sys.path[:0] = ['tools', 'fx_lab']; import build_sam as B, make_r4 as M4
BASE3 = 'build/mdc1_backend3_be.bin'
def image(once=None, verbose=False):
    if not os.path.exists(BASE3): subprocess.check_call([sys.executable, '-I', 'tools/build_backend.py', '3'], stdout=subprocess.DEVNULL)
    old = B.BASEIMG; B.BASEIMG = BASE3
    try: out = M4.image(once, verbose)
    finally: B.BASEIMG = old
    image.info = M4.image.info; return out
if __name__ == '__main__':
    subprocess.check_call([sys.executable, '-I', 'tools/build_backend.py', '3'], stdout=subprocess.DEVNULL)
    img, a, snd, po = image(sys.argv[1] if len(sys.argv) > 1 else None, verbose=True); old = open('build/mdc1_backend_be.bin', 'rb').read()
    sw = bytearray(img); sw[0::2], sw[1::2] = img[1::2], img[0::2]; open('build/mdc1_sam_r5_be.bin', 'wb').write(img); open('build/mdc1_sam_r5_t48.bin', 'wb').write(sw)
    print(image.info); print(' '.join('page %d: %d' % (p, sum(1 for i in range(p << 16, (p + 1) << 16) if img[i] != old[i])) for p in range(8)), 'bytes differ from chip 2'); print('be  sha1', hashlib.sha1(img).hexdigest()); print('t48 sha1', hashlib.sha1(sw).hexdigest(), len(sw), 'bytes')
