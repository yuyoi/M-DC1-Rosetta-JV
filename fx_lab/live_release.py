"""DO NOTES END WHEN THE KEYS ARE LET GO? Real unit, silent (part 3 volume 0). Hold many keys, let go of all, watch how many voices still run.
python fx_lab/live_release.py plan.pkl[:keys[:tpm[:maxv]]] ...     prints the voices left every half second for up to OFF seconds (default 5), REP times (default 2)"""
import sys, os, time, pickle, subprocess; sys.path[:0] = ['tools', 'fx_lab']; import unit_link as U
KEYS = (48, 55, 60, 64, 67, 72, 50, 57, 59, 62, 53, 65, 52, 69, 71, 47, 45, 43, 41, 54, 56, 58, 61, 63, 66, 68)
if os.environ.get('ONE'):
    import build_chain as C; pf, nk, tpm, mv = (os.environ['ONE'].split(':') + ['', '', ''])[:4]; nk = int(nk or 10); plan = pickle.load(open(pf, 'rb')); l = U.Link(U.Http())
    assert l.version() == 3, 'unit does not answer'
    l.midi(0xB2, 7, 0); C.install(l, plan, 60, int(tpm or 0), chop=0); left = lambda: (int.from_bytes(l.read(0x88, C.NL, 2), 'big') - C.LIST) // 2; name = '%s %d keys' % (os.path.basename(pf)[:-4], nk)
    for rep in range(int(os.environ.get('REP', 2))):
        a = C.notes(l)
        for k in KEYS[:nk]: l.midi(0x92, k, 100)
        time.sleep(1.2); held = left(); t0 = time.time(); row = []
        for k in KEYS[:nk]: l.midi(0x82, k, 0)
        while time.time() - t0 < float(os.environ.get('OFF', 5)):
            row.append('%.1fs:%d' % (time.time() - t0, left()))
            if row[-1].endswith(':0'): break
            time.sleep(.4)
        b = C.notes(l); d = lambda k: (b[k] - a[k]) & 0xFFFF
        print('%-24s held %2d | left after letting go %s | started %d ended %d late %d, MIDI lost %d, longest tick %d us %s' % (name, held, ' '.join(row), d('started'), d('ended'), d('late'), b['midi_lost'], b['longest_tick_us'], '' if row[-1].endswith(':0') else '<-- STILL RUNNING'), flush=True)
    l.midi(0xB2, 120, 0); l.midi(0xB2, 123, 0); time.sleep(.5); print('%-24s alive %s, voices left %d' % (name, l.version() == 3, left())); sys.exit()
for c in sys.argv[1:]: subprocess.call([sys.executable, __file__], env=dict(os.environ, ONE=c, MAXV=(c.split(':') + ['', '', ''])[3] or '0'))
