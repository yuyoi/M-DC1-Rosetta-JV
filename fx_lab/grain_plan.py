"""A sample cut into GRAINS of about GMS ms, each one starting and ending at level 0 exactly: the chip can play them in any order (build_chain.py, GRAINS).
python fx_lab/grain_plan.py in.wav|ep|pad out.pkl     env: RATE 16000, N 24, SEC, GMS 60, BEAM 6, LOOP (1: from the last grain back to about the middle), BANKWIN bank:window"""
import sys, os, pickle, time; sys.path[:0] = ['fx_lab', 'tools']; [os.environ.setdefault(k, v) for k, v in (('PEAK', '30000'), ('N', '24'), ('SEC', '2.7'), ('BEAM', '6'))]; import numpy as np, chain_plan as P
CAND = 300 if P.N >= 20 else 4000          # short pieces reach fewer end levels: more pairs to try
def borders(x, M, N, rate, ms):
    """rising zero crossings that fall next to a piece border"""
    K = ms * rate / 1000. / N; out = [0]; n = max(1, int(round(M / K)))
    for i in range(1, n):
        c = int(round(i * M / n)); w = max(2, int(.3 * M / n)); ks = [k for k in range(c - w, c + w + 1) if k - out[-1] >= 6 and M - k >= 6]
        if ks: rms = np.sqrt((x[max(0, (c - w) * N):(c + w) * N] ** 2).mean()) + 1; out.append(min(ks, key=lambda k: abs(x[k * N]) / rms + (0 if x[min(len(x) - 1, k * N + 2)] > x[k * N - 2] else .3) + .1 * abs(k - c) / w))
    return out
def plan(x, bank, win, N, rate, ms, beam):
    a, W, nn = P.table(bank, win); lo = a[0]; M = len(x) // N; g = borders(x, M, N, rate, ms); out = []; firsts, lasts = [], []; end = W[:, N - 1].astype(np.int64); ok = np.flatnonzero(np.isfinite(nn)); order = ok[np.argsort(end[ok], kind='stable')]; es = end[order]
    for i, k0 in enumerate(g):
        k1 = g[i + 1] if i + 1 < len(g) else M; seg = x[k0 * N:k1 * N + 1].copy(); seg = np.pad(seg, (0, (k1 - k0) * N + 1 - len(seg))); n2 = nn.copy()
        for q in lasts: n2[max(0, q - N + 1):q + N] = np.inf
        ch, _ = P.chain(seg, (a, W, n2), beam); ch = ch[:-2]; y = P.render(bank, ch); m = len(ch); L = y[m * N]; T1 = (seg[m * N + 1:(m + 1) * N + 1] - L).astype(np.float32); e1 = n2 - 2 * (W @ T1).astype(float) + float(T1 @ T1); p = ch[-1] - lo; e1[max(0, p - N + 1):p + N] = np.inf; T2 = seg[(m + 1) * N + 1:(m + 2) * N + 1]; fs = np.array(firsts + [ch[0] - lo]); best = None
        for j in np.argpartition(e1, CAND)[:CAND]:
            l1 = L + end[j]; need = -int(l1); i0, i1 = np.searchsorted(es, need), np.searchsorted(es, need, 'right'); c = order[i0:i1]
            if len(c): c = c[(np.abs(c - j) >= N) & (np.abs(c[:, None] - fs[None]).min(1) >= N)]
            if not len(c): continue
            e2 = ((W[c] - (T2 - l1).astype(np.float32)) ** 2).sum(1); q = int(e2.argmin()); t = float(e1[j]) + float(e2[q])
            if best is None or t < best[0]: best = (t, int(j), int(c[q]))
        if best is None: raise SystemExit('grain %d does not close' % i)
        ch += [int(a[best[1]]), int(a[best[2]])]; firsts.append(ch[0] - lo); lasts.append(best[2]); out += ch
    return out, g
def render_order(plan, seq):
    """what the chip plays for the grains in this order"""
    g = plan['grains'] + [len(plan['starts'])]; return np.concatenate([P.render(plan['bank'], plan['starts'][g[q]:g[q + 1]])[:-1] for q in seq])
if __name__ == '__main__':
    t0 = time.time(); src, dst = sys.argv[1:3]; ms = float(os.environ.get('GMS', 60)); N, rate = P.N, P.RATE
    if src == 'pad': import loop_plan as LP; x = LP.padsound(P.SEC, rate)
    else: x = P.load(src)
    ng = min(48, int(len(x) / rate * 1000 / ms) + 1); M = min(len(x) // N, (0xF800 - 0xE900 - 64) // 2 - 2 * ng); x = x[:M * N + 1] / np.abs(x[:M * N]).max() * P.PEAK
    if os.environ.get('BANKWIN'): b, w = os.environ['BANKWIN'].split(':'); top = [(int(b), int(w, 16))]
    else:
        rk = []; W8 = np.frombuffer(open('dumps/waves.bin', 'rb').read(), np.uint8); loud = int(np.argmax(np.convolve(x ** 2, np.ones(40 * N), 'valid')))
        for bank in range(9):
            if W8[(bank << 20) + 0x48:(bank << 20) + 0xB0].any(): continue
            for win in range(16):
                tab = P.table(bank, win)
                if np.isfinite(tab[2]).sum() > 20000: h = x[loud:loud + 40 * N + 1] - x[loud]; ch, _ = P.chain(h, tab, 1, 40); y = P.render(bank, ch); rk.append((P.snr(h[:len(y) - 1], y[:len(h) - 1]), bank, win))
        rk.sort(reverse=True); top = [q[1:] for q in rk[:1]]
    bank, win = top[0]; ch, g = plan(x, bank, win, N, rate, ms, P.BEAM); y = P.render(bank, ch); m = min(len(x), len(y)); d = dict(N=N, rate=rate, bank=bank, win=win, starts=ch, x=x[:m], y=y[:m], wave_db=P.snr(x[:m], y[:m]), band_db=P.bands20(x[:m], y[:m]), src=src, grains=g)
    if int(os.environ.get('LOOP', 0)): d['gloop'] = len(g) // 2
    assert all(y[k * N] == 0 for k in g) and y[len(ch) * N] == 0; pickle.dump(d, open(dst, 'wb')); print('%s: %d Hz, pieces of %d, %.2f s, %d grains of about %d ms, bank %d %X0000, wave %.1f dB, 20 bands %.1f dB, every grain starts and ends at 0 (%d s)' % (dst, rate, N, len(ch) * N / rate, len(g), 1000 * len(ch) * N / rate / len(g), bank, win, d['wave_db'], d['band_db'], time.time() - t0))
