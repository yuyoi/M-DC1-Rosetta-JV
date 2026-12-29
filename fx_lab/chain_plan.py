"""CHAIN PLAN: any sample -> a list of 16-byte pieces of Roland's wave ROM that the CHIP chains by itself (its own loop jump, fx_lab/live_chain.py), level carried.
All pieces lie in ONE 64 K stretch of ONE bank, so a piece is 2 bytes in RAM (its low address word) and the engine writes two registers a piece.
python fx_lab/chain_plan.py in.wav|ep out.pkl     env: RATE (16000: the sample rate the plan is made for; the chip plays it at pitch 32000/RATE... 0.5 = the root key), N (16), SEC (2.0), PEAK (9000), BEAM (12), TOP (3 windows searched in full), PRE (300 pieces for ranking the windows)
PC only. Rules built in (real chip, 12-25): no piece starts on the last byte of a 16-byte block; the next piece does not overlap the one before (the engine tells them apart by looking)."""
import sys, os, time, pickle, wave; sys.path[:0] = ['fx_lab', 'tools']
import numpy as np
from loops_fit import cs
RATE = int(os.environ.get('RATE', 16000)); N = int(os.environ.get('N', 16)); SEC = float(os.environ.get('SEC', 2.0)); PEAK = float(os.environ.get('PEAK', 9000)); BEAM = int(os.environ.get('BEAM', 12)); TOP = int(os.environ.get('TOP', 3)); PRE = int(os.environ.get('PRE', 300))
def ep(f0=261.63, sec=2.0, fs=RATE):
    """a made-up electric piano note (two-operator FM: a body and a tine), C4"""
    t = np.arange(int(sec * fs)) / fs; out = 0
    for det, g in ((1.0, 1.0), (1.003, 0.6)):
        f = f0 * det; body = np.sin(2 * np.pi * f * t + (1.6 * np.exp(-t / 0.35) + 0.25) * np.sin(2 * np.pi * f * t)); tine = np.sin(2 * np.pi * f * t + 0.9 * np.exp(-t / 0.12) * np.sin(2 * np.pi * 14 * f * t))
        out = out + g * (0.75 * body + 0.45 * tine * np.exp(-t / 0.5))
    env = np.exp(-t / 0.75) * np.minimum(1, t / 0.002) * np.minimum(1, (sec - t) / 0.08); return out * env
def load(p):
    if p == 'ep': return ep(sec=SEC)
    w = wave.open(p, 'rb'); n, ch, sw, fs = w.getnframes(), w.getnchannels(), w.getsampwidth(), w.getframerate(); a = np.frombuffer(w.readframes(n), {1: np.uint8, 2: '<i2', 3: np.uint8, 4: '<i4'}[sw])
    if sw == 3: a = a.reshape(-1, 3); a = (a[:, 0].astype(np.int32) | a[:, 1].astype(np.int32) << 8 | a[:, 2].astype(np.int8).astype(np.int32) << 16)
    a = a.astype(np.float64); a = a - 128 if sw == 1 else a; a = a.reshape(-1, ch).mean(1)
    from scipy.signal import resample_poly; from math import gcd
    g = gcd(RATE, fs); a = resample_poly(a, RATE // g, fs // g)[:int(SEC * RATE)]; k = min(len(a), int(0.03 * RATE)); a[-k:] *= np.linspace(1, 0, k); return a
def table(bank, win):
    """every piece start in this 64 K stretch: W[a, t] = the level after t + 1 bytes"""
    c = cs(bank)[0]; b0 = win << 16; a = np.arange(0x100, 0xFF00 - N) + b0; W = np.stack([(c[a + t] - c[a]) for t in range(1, N + 1)], 1).astype(np.float32)
    bad = (np.abs(W).max(1) > 300000) | ((a & 15) == 15); nn = (W * W).sum(1).astype(np.float64); nn[bad] = np.inf; return a, W, nn
def chain(x, tab, beam=1, pieces=None):
    """beam search. A state: (error so far, level, chain of starts). The sample at the start of a piece is the level carried in."""
    a, W, nn = tab; M = len(x) // N if pieces is None else pieces; st = [(0.0, 0.0, [])]; lo = a[0]
    for k in range(M):
        T = np.empty(N, np.float32); seg = x[k * N + 1:(k + 1) * N + 1]; T[:len(seg)] = seg; T[len(seg):] = 0          # the level after each byte should be the next sample
        new = []
        for err, L, ch in st:
            D = T - np.float32(L); e = nn - 2 * (W @ D).astype(np.float64) + float(D @ D)
            if ch: p = ch[-1] - lo; e[max(0, p - N + 1):p + N] = np.inf          # no overlap with the piece before
            for j in (np.argpartition(e, beam)[:beam] if beam > 1 else [int(e.argmin())]): new.append((err + float(e[j]), L + float(W[j, N - 1]), ch, int(j)))
        new.sort(key=lambda q: q[0]); st = []; seen = set()
        for err, L, ch, j in new:
            if (j, round(L)) in seen: continue
            seen.add((j, round(L))); st.append((err, L, ch + [int(a[j])]))
            if len(st) >= beam: break
    err, L, ch = st[0]; return ch, err
def render(bank, ch):
    c = cs(bank)[0]; y = np.zeros(len(ch) * N + 1); L = 0
    for k, p in enumerate(ch): y[k * N + 1:(k + 1) * N + 1] = L + (c[p + 1:p + N + 1] - c[p]); L = y[(k + 1) * N]
    return y
snr = lambda x, y: 10 * np.log10((x ** 2).sum() / ((x - y) ** 2).sum())
def bands20(x, y):
    f = lambda z: np.abs(np.stack([np.fft.rfft(z[i:i + 512] * np.hanning(512)) for i in range(0, len(z) - 512, 256)])); A, B = f(x), f(y); e = np.linspace(0, A.shape[1], 21).astype(int)
    A = np.stack([A[:, e[i]:e[i + 1]].mean(1) for i in range(20)], 1); B = np.stack([B[:, e[i]:e[i + 1]].mean(1) for i in range(20)], 1); return 10 * np.log10((A ** 2).sum() / ((A - B) ** 2).sum())
if __name__ == '__main__':
    src, out = sys.argv[1], sys.argv[2]; x = load(src); x = x / np.abs(x).max() * PEAK; x = x[:len(x) // N * N]; M = len(x) // N; t0 = time.time(); Wv = np.frombuffer(open('dumps/waves.bin', 'rb').read(), np.uint8)
    print('%s: %d samples at %d Hz = %.2f s, %d pieces of %d, peak %d' % (src, len(x), RATE, len(x) / RATE, M, N, PEAK), flush=True)
    rank = []
    for bank in [int(b) for b in os.environ.get('BANKS', '0,1,2,3,4,5,6,7,8').split(',')]:
        if Wv[(bank << 20) + 0x48:(bank << 20) + 0xB0].any(): print('bank %d has no zero bytes at 00048: left out' % bank); continue
        for win in range(16):
            tab = table(bank, win)
            if np.isfinite(tab[2]).sum() < 20000: continue
            ch, err = chain(x, tab, 1, min(PRE, M)); y = render(bank, ch); n = len(y) - 1; rank.append((snr(x[:n], y[:n]), bank, win))
    rank.sort(reverse=True); print('windows ranked on the first %d pieces in %d s. Best: %s | worst %.1f dB' % (PRE, time.time() - t0, ['bank %d %X0000: %.1f dB' % (b, w, s) for s, b, w in rank[:6]], rank[-1][0]), flush=True)
    best = None
    for s, bank, win in rank[:TOP]:
        t1 = time.time(); tab = table(bank, win); ch, err = chain(x, tab, BEAM); y = render(bank, ch)[:len(x)]; r = (snr(x, y), bands20(x, y)); print('bank %d window %X0000, beam %d: wave %.1f dB, 20-band %.1f dB, end level %d, biggest %d  (%d s)' % (bank, win, BEAM, r[0], r[1], y[-1], np.abs(y).max(), time.time() - t1), flush=True)
        if best is None or r[0] > best[0]: best = (r[0], r[1], bank, win, ch, y)
    r0, r1, bank, win, ch, y = best; pickle.dump(dict(N=N, rate=RATE, bank=bank, win=win, starts=ch, x=x, y=y, wave_db=r0, band_db=r1, src=src), open(out, 'wb')); print('-> %s: bank %d window %X0000, %d pieces = %d bytes of list, wave %.1f dB, 20-band %.1f dB' % (out, bank, win, len(ch), 2 * len(ch), r0, r1))
    for nm, z in (('target', x), ('plan', y)):
        w = wave.open(out[:-4] + '_%s.wav' % nm, 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE); w.writeframes((z / max(np.abs(x).max(), np.abs(y).max()) * 30000).astype('<i2').tobytes()); w.close()
