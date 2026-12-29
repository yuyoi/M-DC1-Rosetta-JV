"""A sample with a SUSTAIN LOOP: the chain runs to the end of its list, then goes back to piece LOOP and round again for as long as the key is held.
python fx_lab/loop_plan.py in.wav|pad out.pkl        env: RATE 16000, SEC 2.0, PEAK 30000, LMIN 0.8 (shortest loop, s), BEAM 8, BANKWIN ("7:6" = bank 7 stretch 60000: skip the ranking)
Two things make a loop hold: (1) the target is cross-faded so its end runs into its loop start; (2) the loop's pieces add up to EXACTLY zero: the chip carries its level on, so any rest would add up pass after pass."""
import sys, os, pickle, time; sys.path[:0] = ['fx_lab', 'tools']; os.environ.setdefault('PEAK', '30000'); os.environ.setdefault('N', '24'); os.environ.setdefault('SEC', '2.0'); import numpy as np, chain_plan as P
RATE, N, SEC, PEAK = P.RATE, P.N, P.SEC, P.PEAK
def padsound(sec=4.0, fs=RATE, f0=261.63):
    """a made-up string pad, C4: three detuned saws through a soft roof, slow attack"""
    t = np.arange(int(sec * fs)) / fs; out = np.zeros(len(t))
    for d, ph in ((0.9965, .1), (1.0, .43), (1.0037, .77)):
        for h in range(1, 22): out += np.sin(2 * np.pi * (f0 * d * h * t + ph * h)) / h * np.exp(-h / 7.0)
    return out * np.minimum(1, t / 0.12)
def loop_target(a, M):
    """best loop start (whole pieces) for the end at piece M, then the last 60 ms fade into what comes before the loop start. a must be longer than M * N"""
    e = M * N; F = int(0.06 * RATE); best = None; lmin = int(float(os.environ.get('LMIN', 0.8)) * RATE / N); ref = a[e - F:e]
    for s in range(max(F // N + 1, int(0.15 * RATE / N)), M - lmin):
        q = a[s * N - F:s * N]; c = float(q @ ref / np.sqrt((q @ q) * (ref @ ref) + 1e-9)); r = np.sqrt((q @ q) / (ref @ ref + 1e-9)); sc = c - abs(np.log(r + 1e-9)) * .3
        if best is None or sc > best[0]: best = (sc, s, c)
    sc, s, c = best; x = a[:e + 1].copy(); f = np.linspace(0, 1, F); x[e - F:e] = ref * (1 - f) + a[s * N - F:s * N] * f; x[e] = a[s * N]; return x, s, c
def close(x, tab, ch, y, s):
    """choose the last two pieces again so that the level at the end is EXACTLY the level at the loop start (y[s * N])"""
    a, W, nn = tab; M = len(ch); want = y[s * N]; k = M - 2; L = y[k * N]; lo = a[0]; T1 = (x[k * N + 1:(k + 1) * N + 1] - L).astype(np.float32); e1 = nn - 2 * (W @ T1).astype(float) + float(T1 @ T1); p = ch[k - 1] - lo; e1[max(0, p - N + 1):p + N] = np.inf
    end = W[:, N - 1].astype(np.int64); ok = np.flatnonzero(np.isfinite(nn)); order = ok[np.argsort(end[ok], kind='stable')]; es = end[order]; best = None; first = ch[s] - lo; T2 = x[(M - 1) * N + 1:M * N + 1]
    for j in np.argpartition(e1, 400)[:400]:
        l1 = L + end[j]; need = int(want - l1); i0, i1 = np.searchsorted(es, need), np.searchsorted(es, need, 'right')
        if i0 == i1: continue
        c = order[i0:i1]; c = c[(np.abs(c - j) >= N) & (np.abs(c - first) >= N)]
        if not len(c): continue
        d = W[c] - (T2 - l1).astype(np.float32); e2 = (d * d).sum(1); q = int(e2.argmin()); tot = float(e1[j]) + float(e2[q])
        if best is None or tot < best[0]: best = (tot, int(a[j]), int(a[c[q]]))
    if best is None: raise SystemExit('no pair of pieces closes the loop')
    return ch[:-2] + [best[1], best[2]], (best[0] / (2 * N)) ** .5
if __name__ == '__main__':
    t0 = time.time(); src, out = sys.argv[1:3]; M = int(SEC * RATE / N); keep = P.SEC; P.SEC = SEC + 1.0; a = padsound(SEC + 1.0) if src == 'pad' else P.load(src); P.SEC = keep
    if len(a) < M * N + 1: M = (len(a) - int(.03 * RATE) - 1) // N
    a = a / np.abs(a[:M * N]).max() * PEAK; x, s, c = loop_target(a, M); print('%d pieces, loop from piece %d (%.2f s) to %d (%.2f s), the join matches %.3f' % (M, s, s * N / RATE, M, M * N / RATE, c), flush=True)
    if os.environ.get('BANKWIN'): top = [tuple(int(v, 16) for v in q.split(':')) for q in os.environ['BANKWIN'].split(',')]
    else:
        rk = []
        for bank in range(9):
            if bank == 3 and False: continue
            Wv = np.frombuffer(open('dumps/waves.bin', 'rb').read(), np.uint8)
            if Wv[(bank << 20) + 0x48:(bank << 20) + 0xB0].any(): continue
            for win in range(16):
                tab = P.table(bank, win)
                if np.isfinite(tab[2]).sum() < 20000: continue
                h = x[s * N - 1:]; h = h - h[0]; ch, _ = P.chain(h, tab, 1, 40); y = P.render(bank, ch); n = len(y) - 1; rk.append((P.snr(h[:n], y[:n]), bank, win))
        rk.sort(reverse=True); top = [(b, w) for _, b, w in rk[:2]]; print('ranked in %d s: %s' % (time.time() - t0, ['%d:%X %.1f' % (b, w, q) for q, b, w in rk[:4]]), flush=True)
    best = None
    for bank, win in top:
        tab = P.table(bank, win); ch, _ = P.chain(x, tab, P.BEAM); y = P.render(bank, ch); ch, rms = close(x, tab, ch, y, s); y = P.render(bank, ch); r = P.snr(x[:len(y)], y[:len(x)]); b20 = P.bands20(x[:len(y)], y[:len(x)]); print('bank %d %X0000: wave %.1f dB, 20 bands %.1f dB, end level %d, loop start level %d, the two closing pieces are off by %d rms (%d s)' % (bank, win, r, b20, y[-1], y[s * N], rms, time.time() - t0), flush=True)
        if best is None or r > best[0]: best = (r, b20, bank, win, ch, y)
    r, b20, bank, win, ch, y = best; assert y[-1] == y[s * N]; pickle.dump(dict(N=N, rate=RATE, bank=bank, win=win, starts=ch, x=x[:len(y)], y=y, wave_db=r, band_db=b20, src=src, loop=s), open(out, 'wb')); print('-> %s' % out)
