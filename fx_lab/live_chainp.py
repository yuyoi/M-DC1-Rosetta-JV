"""The CHAIN engine on the REAL unit (fx_lab/build_chain.py), from RAM, no burn.
  python fx_lab/live_chainp.py silent            channel 3 at volume 0: exact checks (a cut-short list must leave the PC's level in the voice), one whole note, chords; prints the engine's notes and the real CPU time of the tick
  python fx_lab/live_chainp.py play score        loads the engine and plays a score (fx_lab/chain_score.py) on channel 3, audible. REC=file.wav records input 2 (Focusrite, second channel only)
  python fx_lab/live_chainp.py load              only loads engine + sample and sets the patch (tone 1 alone, filter open, pitch still): the keys on channel 3 then play it
env: PLAN (fx_lab/out/chainp/ep_9000.pkl), ROOT (60), TPM (4), CHOP (load: 1 = keys 36-51 are 16 chop pads, each starts the sample at its own point at the sample's own pitch; 0 = every key plays the whole sample)"""
import sys, os, time, pickle, wave; sys.path[:0] = ['tools', 'fx_lab']; import numpy as np, unit_link as U, build_sam as B, build_chain as C
plan = pickle.load(open(os.environ.get('PLAN', 'fx_lab/out/chainp/ep_9000.pkl'), 'rb')); root = int(os.environ.get('ROOT', 60)); tpm = int(os.environ.get('TPM', 0)); l = U.Link(U.Http()); N = plan['N']
def patch():          # the whole sample patch (fx_lab/sam_patch.json), so it does not matter which patch part 3 was on
    import make_boot as MB
    for m in MB.patch_msgs(): l.midi(*m); time.sleep(0.08)
def patch_old():
    for tone in (0x29, 0x2A, 0x2B): l.dt1((0, 2, tone, 3), 0); time.sleep(0.05)
    for o, v in {0x49: 0, 0x71: 0, 0x72: 0, 0x69: 0, 0x6A: 127, 0x6C: 127, 0x6E: 127, 0x65: 64, 0x2A: 64, 0x35: 64, 0x40: 64}.items(): l.dt1((0, 2, 0x28, o), v); time.sleep(0.05)
    l.dt1((0, 2, 0x20, 0x17), 0)
def rd20(v, reg):
    last = None
    for k in range(8):
        r = l.chip_read(v, reg); x = (r[1] << 16 | r[2] << 8 | r[3]) & 0xFFFFF
        if x == last: return x
        last = x
    return last
def voices():
    rec = l.read(0x88, C.REC, 28 * 16); out = []
    for v in range(28):
        if rec[16 * v]: sm = rd20(v, 0x25); out.append((v, rec[16 * v], rd20(v, 5), sm - (1 << 20) if sm & 0x80000 else sm))
    return out
def run(keys, hold, tail=1.0, vel=100):
    t0 = time.time(); l.midi(*[b for k in keys for b in (0x92, k, vel)]); time.sleep(hold); l.midi(*[b for k in keys for b in (0x82, k, 0)]); time.sleep(tail); return time.time() - t0
what = sys.argv[1]; print('unit alive:', l.version() == 3, flush=True)
if what == 'silent':
    l.midi(0xB2, 7, 0); patch()
    try:
        for K in (300, 1100):
            p2 = dict(plan, starts=plan['starts'][:K]); want = int(round(plan['y'][K * N])); C.install(l, p2, root, tpm); el = run([60], K * N / 16000.0 + 0.3); nt = C.notes(l); vs = voices()
            print('list cut to %d pieces, key 60: %s | voices: %s | the PC says the level must be %+d -> %s' % (K, nt, ['voice %d state %d at %05X level %+d' % q for q in vs], want, 'EXACT' if len(vs) == 1 and vs[0][3] == want and nt['ended'] == 1 and nt['lost'] == 0 else 'NOT the same'), flush=True)
        C.install(l, plan, root, tpm)
        for keys, hold in (([60], 2.3), ([72], 1.3), ([48], 1.0), ([48, 55, 60, 64], 2.3), ([36, 48, 55, 60, 64, 67, 72], 2.3), ([60, 62, 64, 65, 67, 69, 71, 72], 2.3)):
            C.install(l, plan, root, tpm); el = run(keys, hold, 1.2); nt = C.notes(l); vs = voices(); cpu = 100.0 * nt['in_ticks_s'] / max(0.05, hold)
            print('keys %s held %.1f s: %s | CPU inside the tick while the notes ran: about %.0f %% | voices: %s' % (keys, hold, nt, cpu, ['%d: state %d at %05X level %+d' % q for q in vs]), flush=True)
    finally:
        l.midi(0xB2, 123, 0); time.sleep(0.3); l.midi(0xB2, 7, 100); print('channel 3 volume 100 again | unit alive: %s' % (l.version() == 3), flush=True)
elif what in ('play', 'load'):
    sil = os.environ.get('SILENT'); sil and l.midi(0xB2, 7, 0); patch(); card = C.install(l, plan, root, tpm, chop=int(os.environ.get('CHOP', 1 if what == 'load' else 0)))[0]; card.get('chops') and print('chop pads on keys %d-%d, start points (s): %s' % (C.CHOPKEY, C.CHOPKEY + 15, ' '.join('%.2f' % (k * N / float(plan['rate'])) for k in card['chops']))); print('engine + sample in RAM, patch set%s' % (' | SILENT: channel 3 volume 0' if sil else ''), flush=True)
    if what == 'play':
        import chain_score as S; ev = S.SCORES[sys.argv[2]](); rec = os.environ.get('REC'); total = ev[-1][0] + float(os.environ.get('TAIL', 3.0))
        if rec:
            import sounddevice as sd; buf = sd.rec(int((total + 1.0) * 44100), samplerate=44100, channels=2, device=U.rack_input(), dtype='float32'); time.sleep(0.5)
        t0 = time.perf_counter(); late = 0; chk = float(os.environ.get('CHECK', 0)); nxt = chk          # CHECK=4: every 4 s of the piece ask the unit if it is alive and read the counters (the piece waits meanwhile: for silent trial runs)
        for t, msg in ev:
            if chk and t >= nxt:
                c0 = time.perf_counter()
                try: nt = C.notes(l); print('   at %.1f s of the piece: alive | %s' % (t, {k: nt[k] for k in ('started', 'ended', 'lost', 'timed_out', 'cut_for_room', 'longest_tick_us', 'tick_came_late_us', 'in_ticks_s')}), flush=True)
                except SystemExit as err: print('   at %.1f s of the piece the unit STOPPED ANSWERING (%s). Nothing more is sent.' % (t, err), flush=True); raise
                t0 += time.perf_counter() - c0; nxt += chk
            d = t - (time.perf_counter() - t0)
            if d > 0: time.sleep(d)
            late = max(late, time.perf_counter() - t0 - t); l.midi(*msg)
        time.sleep(float(os.environ.get('TAIL', 3.0))); nt = C.notes(l); print('played %d events, latest send %.0f ms behind | %s | CPU inside the tick over the piece: about %.0f %%' % (len(ev), late * 1000, nt, 100.0 * nt['in_ticks_s'] / ev[-1][0]), flush=True)
        if rec:
            sd.wait(); x = buf[:, 1]; w = wave.open(rec, 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(44100); w.writeframes((x / max(1e-9, np.abs(x).max()) * 30000).astype('<i2').tobytes()); w.close(); print('recorded %s: peak %.1f dBFS, rms %.1f dBFS' % (rec, 20 * np.log10(np.abs(x).max() + 1e-9), 20 * np.log10(np.sqrt((x ** 2).mean()) + 1e-9)))
    if what == 'load': os.makedirs('fx_lab/out/chainp', exist_ok=True); pickle.dump(plan, open('fx_lab/out/chainp/loaded.pkl', 'wb'))          # what audio_test.py measures against
    if what == 'load' and int(os.environ.get('BOOT', 1)):          # the ESP keeps the same engine + sample as its power-on list: after a power cut or an ESP restart it puts THIS back (12-27: an old list over a new engine hung the unit)
        import make_boot as MB; blob = MB.chain_blob(plan, root, tpm, int(os.environ.get('CHOP', 1)))[0]; print('ESP power-on list (%d bytes): %s' % (len(blob), MB.send(blob).strip()[:200]), flush=True)
    if sil: l.midi(0xB2, 123, 0); time.sleep(0.3); l.midi(0xB2, 7, 100); print('channel 3 volume 100 again')
    print('unit alive: %s' % (l.version() == 3))
