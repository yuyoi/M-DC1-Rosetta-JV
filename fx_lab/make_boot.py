"""The boot list for the ESP (firmware/mdc1_panel/boot.h): what the M-DC1's RAM must hold after every power-up so the step-synchronised SAM engine
plays with NO burn. Chip 3 (ROM version 3) has the older engine in ROM; this list puts the new one in RAM and points the hooks at it.
  python fx_lab/make_boot.py            build build/sam_boot.bin, show what is in it
  python fx_lab/make_boot.py send       ... and leave it on the ESP (it stores it, sends it to the M-DC1 if its RAM differs, and again at every power-up)
  python fx_lab/make_boot.py status | run | forget
env: PJK (3), PFAC (16/17.5), DIAG (0), UNIT (http://mdc1.local)
The list is made by running the very same steps live_r5_sound.py uses (Link.engine, Link.ram_rows) against a recorder instead of the unit."""
import sys, os, uuid, urllib.request, urllib.error; sys.path[:0] = ['tools', 'fx_lab']
import unit_link as U, build_sam as B, make_r5 as M

class Rec(U.Link):
    """a Link that writes to a list instead of the unit"""
    def __init__(s): s.out = []; s.mem = {}
    def poke(s, addr, v): s.out.append(('P', addr, v & 255)); s.mem[addr] = v & 255
    def load(s, addr, data, chunk=128, tries=3):
        s.out.append(('L', addr, bytes(data)))
        for i, v in enumerate(data): s.mem[addr + i] = v
        return len(data)
    def read(s, page, addr, n): return bytes(s.mem.get(addr + i, 0) for i in range(n))
    def peek(s, addr, n): return s.read(0x88, addr, n)

def build():
    pjk = int(os.environ.get('PJK', 3)); pf = float(os.environ.get('PFAC', 16 / 17.5)); kw = dict(SYNC=1)
    if int(os.environ.get('DIAG', 0)): kw['DIAG'] = int(os.environ['DIAG'])
    r = Rec(); snd = M.image()[2]
    r.rom_engine()                      # hooks to the ROM engine first, so nothing runs through half-loaded code
    code, lab = B.ram_engine(snd, 0xE400, **kw); r.load(0xE480, code)
    r.ram_rows(pf)                      # the piece sound's row table (the list itself stays in the ROM), card pointed at it
    r.poke(B.PJKP + 1, pjk)
    for at, v in B.stub_pokes(lab): r.poke(at, v)          # last: hooks to the engine in RAM
    out = bytearray(b'RBT1' + bytes([3]))
    for rec in r.out:
        if rec[0] == 'P': out += b'P' + rec[1].to_bytes(2, 'big') + bytes([rec[2]])
        else: out += b'L' + rec[1].to_bytes(2, 'big') + len(rec[2]).to_bytes(2, 'big') + rec[2]
    return bytes(out), r, kw, pjk, pf

OURS = lambda a, n: n and ((a >= 0xE000 and a + n <= 0xF800) or (a >= 0xF900 and a + n <= 0xFE80))          # the same rule as boot.h: one record outside and the ESP refuses the whole list
def blob_of(r):
    out = bytearray(b'RBT1' + bytes([3]))
    for rec in r.out:
        if not OURS(rec[1], 1 if rec[0] == 'P' else len(rec[2])) or rec[1] == 0xF900: continue          # the chain engine's counters (F8E0) and timing notes (F900): they change while it plays, stale numbers do no harm. The voice records (E000) stay in: zeroed at every power-up
        if rec[0] == 'P': out += b'P' + rec[1].to_bytes(2, 'big') + bytes([rec[2]])
        else: out += b'L' + rec[1].to_bytes(2, 'big') + len(rec[2]).to_bytes(2, 'big') + rec[2]
    return bytes(out)
def patch_msgs(part=3):
    """the whole patch a sample plays through, as Roland parameter messages for one part: common, tone 1, tones 2-4 off (fx_lab/sam_patch.json). Whatever patch the part was on, after these it plays the sample"""
    import json; p = json.load(open('fx_lab/sam_patch.json')); out = []
    for block, data in ((0x20, bytes.fromhex(p['common'])), (0x28, bytes.fromhex(p['tone1']))): out.append(((0, part - 1, block, 0), data))
    out += [((0, part - 1, t, 3), b'\0') for t in (0x29, 0x2A, 0x2B)]
    return [bytes([0xF0, 0x41, 0x10, 0x46, 0x12, *ad, *d, -(sum(ad) + sum(d)) & 127, 0xF7]) for ad, d in out]
def chain_blob(plan, root=60, tpm=0, chop=1):
    """the boot list for the CHAIN engine + one planned sample (fx_lab/build_chain.py): exactly what build_chain.install puts into the unit, so the ESP's list and the RAM never disagree.
    (12-27: the unit hung after an ESP restart put the 12-25 engine back over a loaded chain engine. Whatever is loaded must also be the ESP's list.)"""
    import build_chain as C; r = Rec(); card = C.install(r, plan, root, tpm, chop=chop)[0]; return blob_of(r) + b''.join(b'M' + bytes([len(m)]) + m for m in patch_msgs()), r, card
def send(blob):
    b = uuid.uuid4().hex; body = ('--%s\r\nContent-Disposition: form-data; name="f"; filename="boot.bin"\r\nContent-Type: application/octet-stream\r\n\r\n' % b).encode() + blob + ('\r\n--%s--\r\n' % b).encode()
    return http('/boot', body, {'Content-Type': 'multipart/form-data; boundary=' + b, 'X-Rosetta': '1'})

def http(path, body=None, hdr=None, timeout=90):
    host = U.UNIT()
    try: return urllib.request.urlopen(urllib.request.Request(host + path, body, hdr or {}), timeout=timeout).read().decode()
    except urllib.error.HTTPError as e: return 'HTTP %d: %s' % (e.code, e.read().decode())

if __name__ == '__main__':
    what = sys.argv[1] if len(sys.argv) > 1 else ''
    if what in ('status', 'run', 'forget'): print(http('/boot' + {'status': '', 'run': '?run=1', 'forget': '?forget=1'}[what])); sys.exit()
    if what == 'chain':          # python fx_lab/make_boot.py chain plan.pkl [send]     env CHOP (1), ROOT (60), TPM (4)
        import pickle; plan = pickle.load(open(sys.argv[2], 'rb')); blob, r, card = chain_blob(plan, int(os.environ.get('ROOT', 60)), int(os.environ.get('TPM', 0)), int(os.environ.get('CHOP', 1))); os.makedirs('build', exist_ok=True); open('build/chain_boot.bin', 'wb').write(blob)
        print('build/chain_boot.bin: %d bytes, %d pieces%s' % (len(blob), card['count'], ', chop pads' if card.get('chops') else ''))
        for rec in r.out: print(('   poke %04X = %02X' % rec[1:] if rec[0] == 'P' else '   load %04X-%04X (%d bytes)' % (rec[1], rec[1] + len(rec[2]) - 1, len(rec[2]))) + ('' if OURS(rec[1], 1 if rec[0] == 'P' else len(rec[2])) and rec[1] != 0xF900 else '   (left out of the list)'))
        if len(sys.argv) > 3 and sys.argv[3] == 'send': print(send(blob))
        sys.exit()
    blob, r, kw, pjk, pf = build(); os.makedirs('build', exist_ok=True); open('build/sam_boot.bin', 'wb').write(blob)
    print('build/sam_boot.bin: %d bytes. Engine %s, PJK %d, pitch factor %.4f' % (len(blob), kw, pjk, pf))
    for rec in r.out: print('   poke %04X = %02X' % rec[1:] if rec[0] == 'P' else '   load %04X-%04X (%d bytes)' % (rec[1], rec[1] + len(rec[2]) - 1, len(rec[2])))
    if what == 'send':
        b = uuid.uuid4().hex; body = ('--%s\r\nContent-Disposition: form-data; name="f"; filename="boot.bin"\r\nContent-Type: application/octet-stream\r\n\r\n' % b).encode() + blob + ('\r\n--%s--\r\n' % b).encode()
        print(http('/boot', body, {'Content-Type': 'multipart/form-data; boundary=' + b, 'X-Rosetta': '1'}))
