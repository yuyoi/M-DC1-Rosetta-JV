"""The ESP firmware and the M-DC1 together, both simulated: the real C++ from firmware/mdc1_panel (built for the PC) talks MIDI with our ROM in h8emu.
  python tools/esp_sim.py [port]     opens the panel's web page on http://127.0.0.1:8099 (no Wi-Fi, no update page)
The wave ROMs are made up, so there is no sound and the built-in patches are empty. MIDI runs at the real 31250 baud, no lost bytes simulated."""
import sys, os, re, ctypes as C, subprocess, shutil, tempfile, threading, itertools
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import test_panel as T
WAIT, TX = C.CFUNCTYPE(None, C.c_uint32), C.CFUNCTYPE(None, C.POINTER(C.c_uint8), C.c_uint32); _n = itertools.count()
CYC_MS = 10_000                                                               # 10 MHz
def build():
    out = os.path.join(tempfile.gettempdir(), 'mdc1_host'); os.makedirs(out, exist_ok=True); dll = os.path.join(out, 'esp%d.dll' % os.getpid())
    # phones.h: quoted includes look beside the including file first, so the firmware is copied and the Wi-Fi part swapped
    src = os.path.join(out, 'src%d' % os.getpid()); shutil.rmtree(src, ignore_errors=True); shutil.copytree(os.path.join(ROOT, 'firmware', 'mdc1_panel'), src); shutil.copytree(os.path.join(HERE, 'host'), src, dirs_exist_ok=True)
    cc = r'C:\Program Files\LLVM\bin\clang++.exe'; lg = os.path.expanduser(r'~\Documents\Arduino\libraries\LovyanGFX\src')
    inc = ['-w', '-D_CRT_SECURE_NO_WARNINGS', '-DLGFX_SDL', '-DLGFX_USE_V1', '-I', src, '-isystem', lg]; objs = []; jobs = []
    U = os.path.join(lg, 'lgfx', 'utility')
    for f in [os.path.join(src, 'lgfx_pc.cpp')] + [os.path.join(U, x) for x in os.listdir(U) if x.endswith('.c')]:          # the drawing library, once
        o = os.path.join(out, os.path.basename(f) + '.obj'); objs.append(o); mine = os.path.join(HERE, 'host', os.path.basename(f)); own = mine if os.path.exists(mine) else f
        if not os.path.exists(o) or os.path.getmtime(o) < os.path.getmtime(own): jobs.append(subprocess.Popen([cc if f.endswith('cpp') else cc.replace('clang++', 'clang')] + (['-std=c++20'] if f.endswith('cpp') else []) + ['-O1', '-c', *inc, f, '-o', o], stderr=subprocess.PIPE, text=True))
    for j in jobs:
        e = j.communicate()[1]
        if j.returncode: raise SystemExit(e[:4000])
    r = subprocess.run([cc, '-std=c++20', '-O1', '-shared', *inc, os.path.join(src, 'host.cpp'), *objs, '-o', dll, '-Wl,/force:unresolved', '-Wl,/errorlimit:0'], capture_output=True, text=True)
    lost = [l for l in r.stderr.splitlines() if 'undefined symbol' in l and not re.search('lgfx_(font|efont)_', l)]          # the big Asian fonts are left out
    shutil.rmtree(src, ignore_errors=True)
    if r.returncode or lost: raise SystemExit('\n'.join(lost) or r.stderr[:6000])
    return dll
class Esp:
    """one ESP on one emulated unit (rig); a new Esp on the same folder = a reboot"""
    def __init__(s, dll, rig, folder, used=0):
        mine = '%s_%d_%d.dll' % (dll[:-4], os.getpid(), next(_n)); shutil.copy(dll, mine); s.d = C.CDLL(mine); s.rig = rig; s.pos = len(rig.e.sci[0].txlog); s.sent = bytearray(); s.mute = False; s.clash = s.late = 0
        s.d.h_body.argtypes = [C.POINTER(C.c_void_p)]; s.d.h_type.restype = s.d.h_disp.restype = C.c_char_p
        s._w, s._t = WAIT(s.wait), TX(s.tx); s.d.h_setup(folder.encode(), s._w, s._t, used)
    def adv(s, cycles):
        e = s.rig.e; end = e.cycles + cycles
        while e.cycles < end: e.step()
        log, brr = e.sci[0].txlog, e.sci[0].txbrr; baud = C.c_uint32.in_dll(s.d, 'h_baud').value
        b = bytes(x if 312500 // (brr[i] + 1) == baud else (x * 29 + 77) & 0xFF for i, (_, x) in enumerate(log[s.pos:], s.pos)); s.pos = len(log)      # wrong speed = garbage
        if b and not s.mute: s.d.h_rx(b, len(b))
    def wait(s, ms): s.adv(ms * CYC_MS)
    def tx(s, p, n):
        b = C.c_uint32.in_dll(s.d, 'h_baud').value
        if b != 31250:                                                        # samples for the player in the M-DC1's RAM (player.h), or a mistake
            brr = s.rig.e.sci[0].brr; s.clash += 312500 // (brr + 1) != b
            if s.mute: return
            for i in range(0, n, 16): s.rig.e.inject_midi(bytes(x if 312500 // (brr + 1) == b else (x * 29 + 77) & 0xFF for x in p[i:min(n, i + 16)])); s.adv(16 * 10_000_000 * 10 // b); s.late = max(s.late, len(s.rig.e.sci[0].rxq))
            return
        for i in range(n):
            s.sent.append(p[i]); s.clash += s.rig.e.sci[0].brr != 9 or C.c_uint32.in_dll(s.d, 'h_baud').value != 31250
            if not s.mute: s.rig.e.inject_midi(bytes([p[i]]))
            s.adv(3200)                                                       # one byte at 31250 baud
    def run(s, ms):
        clock = C.c_uint32.in_dll(s.d, 'h_ms'); end = clock.value + ms                    # what the code itself waits counts too
        while clock.value < end: s.d.h_loop(); s.d_delay(5)
    def d_delay(s, ms): s.wait(ms); C.c_uint32.in_dll(s.d, 'h_ms').value += ms
    def req(s, path, post=0, head=True, file=None, body=None, cut=-1, **a):
        s.d.h_arg(None, None)
        for k, v in a.items(): s.d.h_arg(k.encode(), str(v).encode())
        if post and head: s.d.h_head(b'X-Rosetta', b'1')
        b = file[1] if file else body; c = s.d.h_req(path.encode(), post, file[0].encode() if file else None, b, len(b or b''), cut)
        p = C.c_void_p(); n = s.d.h_body(C.byref(p)); return c, C.string_at(p, n) if n else b''
def main(port=8099):
    import http.server, urllib.parse, email.parser, email.policy
    folder = os.path.join(tempfile.gettempdir(), 'mdc1_host', 'disk'); os.makedirs(folder, exist_ok=True)
    print('starting the unit, about half a minute'); rig = T.Rig('build/mdc1_backend_be.bin'); rig.run(14_500_000); esp = Esp(build(), rig, folder); lock = threading.Lock()
    class H(http.server.BaseHTTPRequestHandler):
        def go(s, post):
            u = urllib.parse.urlparse(s.path); a = {k: v[0] for k, v in urllib.parse.parse_qs(u.query, keep_blank_values=True).items()}; b = s.rfile.read(int(s.headers.get('Content-Length') or 0)); f = None
            if b and 'multipart' in (s.headers.get('Content-Type') or ''):
                m = email.parser.BytesParser(policy=email.policy.HTTP).parsebytes(b'Content-Type: ' + s.headers['Content-Type'].encode() + b'\r\n\r\n' + b); q = next(m.iter_parts()); f = (q.get_filename() or 'x', q.get_payload(decode=True))
            with lock: c, o = esp.req(u.path, post, s.headers.get('X-Rosetta') == '1', f, b or None, **a); t, d = esp.d.h_type(), esp.d.h_disp()
            s.send_response(c); s.send_header('Content-Type', t.decode()); s.send_header('Content-Length', str(len(o)))
            if d: s.send_header('Content-Disposition', d.decode())
            s.end_headers(); s.wfile.write(o)
        def do_GET(s): s.go(0)
        def do_POST(s): s.go(1)
        def log_message(s, *a): pass
    h = http.server.ThreadingHTTPServer(('127.0.0.1', port), H); threading.Thread(target=h.serve_forever, daemon=True).start(); print('http://127.0.0.1:%d' % port, flush=True)
    import time
    while True:
        with lock: esp.run(20)
        time.sleep(.005)
if __name__ == '__main__': main(*map(int, sys.argv[1:2]))
