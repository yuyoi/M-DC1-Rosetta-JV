"""WHERE DO THE LATE LOOKS (small clicks) COME FROM? Real unit, silent. The same notes (seeded) through several engine settings.
python fx_lab/late_ab.py SECONDS name:plan:maxv:tpm:yield ...     mixes: pads = keys 36-51 (own pitch), low = 40-60 not chops, high = 60-72, grain = pads + a grain button a second, roll = 36 38 60 72 hit again and again, chords = 3-9 keys at once, rollg / chordsg = with grain buttons.   CHAIN=file = another engine version"""
import sys, os, time, random, asyncio, pickle, subprocess, json; sys.path[:0] = ['tools', 'fx_lab']; import websockets, unit_link as U, importlib.util as _u
if os.environ.get('CHAIN'): _s = _u.spec_from_file_location('build_chain', os.environ['CHAIN']); _m = _u.module_from_spec(_s); sys.modules['build_chain'] = _m; _s.loader.exec_module(_m)
SEC = float(sys.argv[1]); MIX = os.environ.get('MIXES', 'pads,high,grain').split(',')
async def play(l, C, mix, seed):
    R = random.Random(seed); a = await asyncio.to_thread(C.notes, l); down = {}; t0 = time.time(); hits = 0; ng = 0
    async with websockets.connect(U.WS(), ping_interval=None) as ws:
        async def drain():
            async for m in ws: pass
        d = asyncio.ensure_future(drain()); await ws.send(bytes([0xB2, 7, 0])); nxt = 0.0
        while nxt < SEC:
            now = time.time() - t0
            if now < nxt: await asyncio.sleep(nxt - now)
            for k in [k for k, t in down.items() if t < nxt]: del down[k]; await ws.send(bytes([0x82, k, 0]))
            if mix[:4] in ('roll', 'chor'):
                ks = [R.choice([36, 38, 60, 72])] if mix[:4] == 'roll' else R.sample(range(36, 73), R.randint(3, 9)) if R.random() < .1 else []
                for k in ks:
                    if k in down: await ws.send(bytes([0x82, k, 0]))
                    await ws.send(bytes([0x92, k, R.randint(20, 127)])); down[k] = nxt + R.choice([.03, .1, .4, 2.0]); hits += 1
            elif R.random() < .7:
                k = R.randint(36, 51) if mix in ('pads', 'grain') else R.randint(60, 72) if mix == 'high' else R.randint(52, 60)
                if k in down: await ws.send(bytes([0x82, k, 0]))
                await ws.send(bytes([0x92, k, R.randint(40, 120)])); down[k] = nxt + R.choice([.1, .3, .8, 1.5]); hits += 1
            if mix in ('grain', 'rollg', 'chordsg') and ng < nxt: ng = nxt + 1; await ws.send('grain ' + R.choice(['stutter 1', 'stutter 2', 'stutter 5', 'back', 'mix', 'off']))
            nxt += .035 if mix[:4] in ('roll', 'chor') else .06
        if mix in ('grain', 'rollg', 'chordsg'): await ws.send('grain off')
        for k in down: await ws.send(bytes([0x82, k, 0]))
        await asyncio.sleep(1.2); d.cancel()
    b = await asyncio.to_thread(C.notes, l); s = (b['started'] - a['started']) & 0xFFFF; late = (b['late'] - a['late']) & 0xFFFF; return dict(mix=mix, hits=hits, started=s, late=late, tout=b['timed_out'], late_per_100_notes=round(100 * late / max(1, s), 1), cut=b['cut_for_room'], visits_s=round(((b['services'] - a['services']) & 0xFFFF) / SEC), longest_us=b['longest_tick_us'], came_late_us=b['tick_came_late_us'], log=b['lost_log'][:3], midi_lost=b['midi_lost'])
if __name__ == '__main__':
    if os.environ.get('ONE'):
        import build_chain as C; l = U.Link(U.Http()); name, pf, mv, tpm, y = os.environ['ONE'].split(':'); plan = pickle.load(open(pf, 'rb')); l.midi(0xB2, 7, 0); C.install(l, plan, 60, int(tpm), chop=1)
        for i, m in enumerate(MIX):
            if m in ('grain', 'rollg', 'chordsg') and not plan.get('grains'): continue
            r = asyncio.run(play(l, C, m, 77)); print('%-22s %-7s notes %4d late %5d = %5.1f per 100 notes | visits %5d/s | cut %3d | timed out %d | longest tick %d us, came late %d us | MIDI bytes lost %d %s' % (name, m, r['started'], r['late'], r['late_per_100_notes'], r['visits_s'], r['cut'], r['tout'], r['longest_us'], r['came_late_us'], r['midi_lost'], r['log']), flush=True)
        assert l.version() == 3; sys.exit()
    for c in sys.argv[2:]: name, pf, mv, tpm, y = c.split(':'); subprocess.call([sys.executable, __file__, str(SEC)], env=dict(os.environ, ONE=c, MAXV=mv, YIELD=y))
