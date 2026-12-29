"""The PC's hands on the M-DC1 with backend v3 (tools/build_backend.py 3, on the chip from revision 5): the same calls work on the emulator and on the real unit.

  link = Link(Emu(rig))                       the emulator (fx_lab/keys_rig.Rig)
  link = Link(Http())                         the real unit through the ESP's /sx door (http://mdc1.local, or env UNIT)
  link = Link(Midi('Focusrite', 'Focusrite')) the real unit through a MIDI interface on the PC (names: part of the port name)

  link.version()                              3 = backend v3
  link.read(page, addr, n)                    any memory: ROM pages 0-7, RAM 88, the sound chip A0
  link.load(addr, data)                       bytes into RAM, checked by the backend's running sum
  link.call(page, addr, value)                run code (ends with PRTS), -> its R0
  link.chip_read(voice, reg)                  -> (the register's byte, 39, 3A, 3B)    the read latches, as Roland's and our code do it
  link.chip_word(voice, reg, word) / chip_byte(voice, reg, byte)
  link.midi(0x91, 60, 100)                    any MIDI to Roland's input, through our own message
  link.engine(sounds, DIAG=1, PJPAD=9 ...)    build the SAM engine for RAM with these values, load it, switch the three hooks to it. link.rom_engine() switches back
  link.notes_clear() / link.notes()           the DIAG engine's notes: bytes too far per piece, where in the sample the stop fell, the last 128 pieces
  record(seconds)                             the PC's audio input (sounddevice) -> float array

Nothing here burns anything. On the real unit every call is a live test."""
import sys, os, time; sys.path[:0] = ['tools', 'fx_lab']
BASE = 0xF800; VER, WRS, CALLR, CALLN = BASE + 0x0E, BASE + 0xD4, BASE + 0xDA, BASE + 0xDC
_unit = None
def UNIT():
    """address of the panel: env UNIT, else mdc1.local (looked up once, a .local name is slow to ask for every time)"""
    global _unit
    if _unit is None:
        import socket
        try: _unit = os.environ.get('UNIT') or 'http://' + socket.gethostbyname('mdc1.local')
        except OSError: raise SystemExit('mdc1.local does not answer: set UNIT=http://ADDRESS')
    return _unit
WS = lambda: 'ws' + UNIT()[4:] + ':81/'          # the panel's socket
nib = lambda v, n: [(v >> 4 * i) & 15 for i in range(n - 1, -1, -1)]
unnib = lambda d: bytes(d[i] << 4 | d[i + 1] for i in range(0, len(d) - 1, 2))


class Emu:
    """the emulator: bytes go in as fast as the CPU takes them (harder than the real 31250 baud)"""
    def __init__(s, rig): s.r = rig
    def sx(s, msg, wait=0.004):
        e = s.r.e; n0 = len(e.sci[0].txlog); e.inject_midi(bytes(msg)); s.r.run(int(len(msg) * 3200 + wait * 1e7))
        for _ in range(40):          # an answer on its way out: let it finish
            tx = bytes(b for _, b in e.sci[0].txlog[n0:])
            if not tx or tx[-1] == 0xF7: break
            s.r.run(40_000)
        out, cur = [], None
        for b in tx:
            if b == 0xF0: cur = bytearray([b])
            elif cur is not None:
                cur.append(b)
                if b == 0xF7: out.append(bytes(cur)); cur = None
        return out
    def raw(s, msg): s.r.e.inject_midi(bytes(msg)); s.r.run(len(msg) * 3200 + 20_000)


class Http:
    """the real unit through the ESP (firmware/mdc1_panel/web.h: POST /sx = hex of one SysEx, answers come back as hex lines)"""
    def __init__(s, host=None): s.h = host or UNIT()      # env UNIT = another address
    def sx(s, msg, wait=0.12):
        import urllib.request
        q = urllib.request.Request('%s/sx?wait=%d' % (s.h, int(wait * 1000)), bytes(msg).hex().encode(), {'Content-Type': 'text/plain'})
        for k in range(4):          # a Wi-Fi hiccup: wait and ask again (a CALL sent twice runs twice: the tests that use it can take that)
            try: t = urllib.request.urlopen(q, timeout=10).read().decode(); break
            except OSError as err:
                if k == 3: raise
                print('   (the ESP did not answer: %s. Again in 2 s)' % err); time.sleep(2)
        return [bytes.fromhex(l) for l in t.split('\n') if l.strip()]
    def raw(s, msg): raise SystemExit('the ESP door takes SysEx only: use link.midi()')


class Midi:
    """a MIDI interface on the PC (mido + rtmidi)"""
    def __init__(s, out_name, in_name):
        import mido
        o = [n for n in mido.get_output_names() if out_name.lower() in n.lower()]; i = [n for n in mido.get_input_names() if in_name.lower() in n.lower()]
        if not o or not i: raise SystemExit('MIDI ports: out %s, in %s' % (mido.get_output_names(), mido.get_input_names()))
        s.o, s.i, s.m = mido.open_output(o[0]), mido.open_input(i[0]), mido
    def sx(s, msg, wait=0.12):
        for _ in s.i.iter_pending(): pass
        s.o.send(s.m.Message.from_bytes(list(msg))); out = []; t = time.time()
        while time.time() - t < wait + len(msg) * 0.00033:
            for m in s.i.iter_pending():
                if m.type == 'sysex': out.append(bytes(m.bytes()))
            time.sleep(0.002)
        return out
    def raw(s, msg): s.o.send(s.m.Message.from_bytes(list(msg)))


class Link:
    def __init__(s, t): s.t = t
    def _ask(s, msg, cmd, tries=6, wait=None):
        for k in range(tries):
            for a in (s.t.sx(msg) if wait is None else s.t.sx(msg, wait)):
                if len(a) > 4 and a[1] == 0x7D and a[2] == cmd: return unnib(a[3:-1])
            time.sleep(0 if isinstance(s.t, Emu) else 0.05)
        raise SystemExit('no answer to %s' % bytes(msg).hex(' '))
    # ---- memory
    def peek(s, addr, n): return s._ask([0xF0, 0x7D, 2, *nib(addr, 4), n, 0xF7], 2)[:n]
    def poke(s, addr, v): s.t.sx([0xF0, 0x7D, 3, *nib(addr, 4), *nib(v, 2), 0xF7], 0.002)
    def version(s): return s.peek(VER, 1)[0]
    def read(s, page, addr, n):
        out = b''
        while len(out) < n:
            k = min(0x30, n - len(out)); a = addr + len(out)
            out += s.peek(a, k) if page == 0x88 else s._ask([0xF0, 0x7D, 0x0A, *nib(page, 2), *nib(a, 4), k, 0xF7], 0x0A)[:k]
        return out
    def load(s, addr, data, chunk=128, tries=3):
        for at in range(0, len(data), chunk):
            b = data[at:at + chunk]
            for k in range(tries):
                s.poke(WRS, 0); s.poke(WRS + 1, 0)
                s.t.sx([0xF0, 0x7D, 4, *nib(addr + at, 4), *[h for x in b for h in nib(x, 2)], 0xF7], 0.002)
                if int.from_bytes(s.peek(WRS, 2), 'big') == sum(b) & 0xFFFF: break
            else: raise SystemExit('LOAD at %04X did not arrive' % (addr + at))
        return len(data)
    def call(s, page, addr, value=0):
        n0 = s.peek(CALLN, 1)[0]; s.t.sx([0xF0, 0x7D, 9, *nib(page, 2), *nib(addr, 4), *nib(value, 2), 0xF7], 0.004); p = s.peek(CALLR, 3)
        if p[2] != (n0 + 1) & 255: raise SystemExit('CALL %02X:%04X did not run (count %d -> %d)' % (page, addr, n0, p[2]))
        return p[0] << 8 | p[1]
    # ---- sound chip
    def chip_read(s, voice, reg): return tuple(s._ask([0xF0, 0x7D, 0x0B, *nib(voice, 2), *nib(reg, 2), 0xF7], 0x0B)[:4])
    def chip_word(s, voice, reg, w): s.t.sx([0xF0, 0x7D, 0x0C, *nib(voice, 2), *nib(reg, 2), *nib(w, 4), 0xF7], 0.002)
    def chip_byte(s, voice, reg, b): s.t.sx([0xF0, 0x7D, 0x0D, *nib(voice, 2), *nib(reg, 2), *nib(b, 2), 0xF7], 0.002)
    def voice_at(s, voice): r = s.chip_read(voice, 5); return (r[1] << 16 | r[2] << 8 | r[3]) & 0xFFFFF          # where the voice stands in the wave ROM
    # ---- MIDI to Roland's input
    def midi(s, *b): s.t.sx([0xF0, 0x7D, 0x0E, *[h for x in b for h in nib(x, 2)], 0xF7], 0.002)
    def dt1(s, ad, *v): cs = (128 - sum(list(ad) + list(v)) % 128) & 127; s.midi(0xF0, 0x41, 0x10, 0x46, 0x12, *ad, *v, cs, 0xF7)
    # ---- the SAM engine from RAM
    def engine(s, sounds, org=0xE400, **kw):
        import build_sam as B
        code, lab = B.ram_engine(sounds, org, **kw); s.rom_engine(); s.load(org + 0x80, code)
        if s.read(0x88, org + 0x80, len(code)) != code: raise SystemExit('the engine in RAM does not read back')
        for at, v in B.stub_pokes(lab): s.poke(at, v)
        s.lab = lab; return lab
    def ram_rows(s, pfac=1.0, at=0xF060, card=0):
        """the piece sound's row table from RAM with another pitch factor (the piece LIST stays in the ROM, page 6), and the sound's card pointed at it. No burn."""
        import build_sam as B, make_r4 as M4
        tab = M4.pieces(os.environ.get('ONCE', 'fx_lab/gull/once.pkl'), pfac=pfac)[0]; s.load(at, tab)
        if s.read(0x88, at, len(tab)) != tab: raise SystemExit('the row table in RAM does not read back')
        D = B.DESC + 16 * card; s.old_card = (D, s.peek(D, 16))
        for o, v in ((5, 0x88), (8, at >> 8), (9, at & 255)): s.poke(D + o, v)
        return tab
    def rom_rows(s):
        if getattr(s, 'old_card', None):
            D, c = s.old_card
            for o in (9, 8, 5): s.poke(D + o, c[o])
            s.old_card = None
    def rom_engine(s):
        import build_sam as B
        for at, v in B.stub_pokes({k: 0 for k in B.HOOKS}, on=False): s.poke(at, v)
    def notes_clear(s):
        import build_sam as B
        s.load(B.RING, bytes(256)); s.load(B.HOV, bytes(48)); s.load(B.DOV, bytes(16)); s.load(B.IRQR, bytes(64))
    def notes(s):
        import build_sam as B
        w = lambda b: [b[i] << 8 | b[i + 1] for i in range(0, len(b), 2)]; h = w(s.read(0x88, B.HOV, 32)); p = w(s.read(0x88, B.HPH, 16)); m = s.read(0x88, B.DOV, 10); ring = s.read(0x88, B.RING, 256); i = m[4]
        last = [(ring[(i + 2 * k) & 255] - 256 * (ring[(i + 2 * k) & 255] > 127), ring[(i + 2 * k + 1) & 255]) for k in range(128)]
        m2 = s.read(0x88, B.DOV + 12, 4); vl = s.read(0x88, B.VLOG, 64)          # SYNC build: jumps that did not land (count, and the first 16 as end-of-piece / read)
        return dict(too_far={k - 4: h[k] for k in range(16) if h[k]}, stop_in_sample=p, late_walked=m[6] << 8 | m[7], late_cut=m[8] << 8 | m[9], last=last, jump_miss=m2[2] << 8 | m2[3], vlog=['%04X/%04X' % (vl[i] << 8 | vl[i + 1], vl[i + 2] << 8 | vl[i + 3]) for i in range(0, min(64, m2[0]), 4)])


def rack_input(name='Focusrite'):
    """index of the rack's audio interface BY NAME (indices move when another interface is plugged in). DEV=number overrides. Input 2 = channel index 1 of it."""
    import sounddevice as sd
    if os.environ.get('DEV'): return int(os.environ['DEV'])
    d = [i for i, x in enumerate(sd.query_devices()) if name.lower() in x['name'].lower() and x['max_input_channels'] >= 2]
    if not d: raise SystemExit('no %s input found: %s' % (name, [x['name'] for x in sd.query_devices() if x['max_input_channels']]))
    return d[0]

def record(seconds, device=None, rate=44100, channels=2):
    """the PC's audio input. device: part of its name (None = the default input)"""
    import sounddevice as sd
    if isinstance(device, str):
        d = [i for i, x in enumerate(sd.query_devices()) if device.lower() in x['name'].lower() and x['max_input_channels'] >= channels]
        if not d: raise SystemExit('audio inputs: %s' % [x['name'] for x in sd.query_devices() if x['max_input_channels']])
        device = d[0]
    a = sd.rec(int(seconds * rate), samplerate=rate, channels=channels, device=device, dtype='float32'); sd.wait(); return a


if __name__ == '__main__':          # unit_link.py http | midi <out> <in> : say hello to the real unit (reads only)
    t = Http() if sys.argv[1] == 'http' else Midi(sys.argv[2], sys.argv[3]); l = Link(t); v = l.version(); print('backend version', v)
    if v >= 3: print('ROM 4:5000', l.read(4, 0x5000, 16).hex(' '), '| SAM values E200', l.read(0x88, 0xE200, 32).hex(' '))
