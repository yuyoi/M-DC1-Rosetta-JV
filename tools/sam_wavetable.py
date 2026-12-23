"""Rosetta SAM Artificial Wave Synthesis (SAM = Small Audio Model): rebuild a sound from FREE LOOPS.
A free loop is a stretch of Roland's wave ROM whose steps add up to zero: the sound chip circles in it by itself, no CPU needed.
This finds them in your own wave ROM copy (dumps/waves.bin, see dump_waves.py) and picks, step by step, the loops whose harmonics fit a target best.
PC only. The targets here are four made-up test instruments at 220 Hz. See docs/SAM_WAVETABLE.md.
python tools/sam_wavetable.py 128 128              one loop length, about 22000 loops
python tools/sam_wavetable.py 97 145 out.wav       every length 97..145, about 1.1 million loops (needs about 2 GB of RAM), writes a comparison"""
import sys, time
import numpy as np
W = np.frombuffer(open('dumps/waves.bin', 'rb').read(), np.uint8); FS, F0, K, M = 32000, 220.0, 48, 4          # M laps a step
def steps(bank):
    b = W[bank << 20:(bank + 1) << 20]; a = np.arange(1 << 20); e = b[a >> 5]; e = np.where(a & 16, e >> 4, e & 15); return b.astype(np.int8).astype(np.int64) << e
BANKS = range(9); CS = {}
def cs(bank):
    if bank not in CS: d = steps(bank); CS[bank] = (np.concatenate([[0], np.cumsum(d)]), np.concatenate([[0], np.cumsum(np.abs(d))]))
    return CS[bank]
def book(lengths, lo=0x8000, live=8, peak=400000):
    """every free loop of these lengths: where it is and its harmonics (0 = its DC against the point it is entered at)"""
    P, B = [], []
    for L in lengths:
        for bank in BANKS:
            c, e = cs(bank); a = np.flatnonzero(c[lo + L:] == c[lo:-L]) + lo; a = a[(e[a + L] - e[a]) > L * live]
            if not len(a): continue
            w = (c[a[:, None] + 1 + np.arange(L)] - c[a][:, None]).astype(np.float32); a = a[np.abs(w).max(1) < peak]; w = w[np.abs(w).max(1) < peak]
            f = np.fft.rfft(w, axis=1)[:, :K + 1] / L; f[:, 1:] *= 2; P.append(np.stack([np.full(len(a), bank), a, np.full(len(a), L)], 1)); B.append(f.astype(np.complex64))
    return np.concatenate(P), np.concatenate(B)
def targets(n):
    """harmonic levels over time, n steps, K harmonics. Made-up instruments"""
    t = np.linspace(0, 1, n)[:, None]; k = np.arange(1, K + 1)[None]; f = k * F0; out = {}
    cut = 300 * (20 ** np.sin(np.pi * t)); out['filter sweep'] = (1 / k) / np.sqrt(1 + (f / cut) ** 8)
    def vow(F): return sum(g / (1 + ((f - c) / w) ** 2) for c, w, g in F) / k ** .5
    V = [[(730, 90, 1), (1090, 110, .5), (2440, 160, .3)], [(270, 60, 1), (2290, 120, .4), (3010, 160, .3)], [(300, 70, 1), (870, 100, .4), (2240, 150, .1)]]
    x = t * 2; out['vowels a-i-u'] = np.where(x < 1, (1 - x) * vow(V[0]) + x * vow(V[1]), (2 - x) * vow(V[1]) + (x - 1) * vow(V[2]))
    out['pluck'] = (1 / k ** 1.2) * np.exp(-t * 2.5 * k ** .8) * (1 + .5 * np.cos(k * 1.9))
    out['organ'] = np.zeros((n, K)) + np.array([[1, .8, .6, .5, 0, .4, 0, .3] + [0] * (K - 8)])
    for s in out: out[s] = out[s] / np.sqrt((out[s] ** 2).sum(1).max() / 2) * 20000          # loudest step: RMS 20000 of 524288
    return out
def fit(A, P, B, voices=1, wdc=1.0, gmax=0, ph=None):
    """A (n, K) levels. Picks loops step by step; the phases are free once, then stay. gmax > 0: each step may also set its level (0..gmax)"""
    n = len(A); Bw = B.copy(); Bw[:, 0] *= wdc; q = (np.abs(Bw) ** 2).sum(1); t0 = int((A ** 2).sum(1).argmax())
    if ph is None: m = ((np.abs(B[:, 1:]) - A[t0][None]) ** 2).sum(1) + np.abs(Bw[:, 0]) ** 2; ph = np.angle(B[int(m.argmin()), 1:])
    T = np.zeros((n, K + 1), np.complex64); T[:, 1:] = A * np.exp(1j * ph)[None]; R = T.copy(); picks = []; gains = []
    Br = np.concatenate([Bw.real, Bw.imag], 1)
    for v in range(voices):
        Rr = np.concatenate([R.real, R.imag], 1); X = Br @ Rr.T
        if gmax: g = np.clip(X / q[:, None], 0, gmax); J = g * g * q[:, None] - 2 * g * X; i = J.argmin(0); gi = g[i, np.arange(n)]
        else: J = q[:, None] - 2 * X; i = J.argmin(0); gi = np.ones(n)
        picks.append(i); gains.append(gi); R = R - Bw[i] * gi[:, None]
    return picks, gains, T, R, ph
def render(P, picks, gains, n, per):
    """time signal: every step = M laps of its loop stretched to the same period, sums carried like the chip does"""
    out = []
    for t in range(n):
        y = 0
        for pk, g in zip(picks, gains):
            bank, a, L = (int(v) for v in P[pk[t]]); c, _ = cs(bank); w = (c[a + 1:a + L + 1] - c[a]).astype(float); w = np.concatenate([[0.0], w[:-1]]); x = (np.arange(M * per) * (L / per)) % L; i = x.astype(int); fr = x - i; y = y + g[t] * (w[i] * (1 - fr) + w[(i + 1) % L] * fr)
        out.append(y)
    return np.concatenate(out)
def synth(A, ph, n, per):
    out = []; k = np.arange(1, K + 1)
    for t in range(n): x = np.arange(per) / per * M * 2 * np.pi; out.append((A[t][:, None] * np.cos(k[:, None] * x[None] + ph[:, None])).sum(0))
    return np.concatenate(out)
def snr(T, R): return 10 * np.log10((np.abs(T) ** 2).sum() / (np.abs(R) ** 2).sum())
def magsnr(A, Bsum): return 10 * np.log10((A ** 2).sum() / ((A - np.abs(Bsum[:, 1:])) ** 2).sum())
if __name__ == '__main__':
    import wave
    Ls = [int(x) for x in sys.argv[1:3]] if len(sys.argv) > 2 else [128, 128]; lengths = range(Ls[0], Ls[1] + 1); t = time.time(); P, B = book(lengths); n = 88; per = 145
    print('loops of length %d..%d: %d in the book (%.0f s)' % (Ls[0], Ls[1], len(P), time.time() - t)); tg = targets(n); snd = []; gap = np.zeros(6000)
    for name, A in tg.items():
        row = []; ph = None
        for v, gm in ((1, 0), (4, 0), (1, 1.5), (2, 1.5), (4, 1.5)):
            picks, gains, T, R, ph = fit(A, P, B, v, gmax=gm, ph=ph); S = sum(B[i] * g[:, None] for i, g in zip(picks, gains)); row.append('%d%s %4.1f (%4.1f)' % (v, ' with level' if gm else '', snr(T, R), magsnr(A, S)))
            if (v, gm) in ((1, 0), (4, 0), (4, 1.5)): snd += [render(P, picks, gains, n, per), gap]
            if (v, gm) == (1, 0): snd[-2:-2] = [synth(A, ph, n, per), gap]; change = (np.diff(picks[0]) != 0).mean()
        print('%-13s voices: %s dB | loop changes on %d %% of steps' % (name, ' | '.join(row), change * 100))
    if len(sys.argv) > 3:
        y = np.concatenate(snd); y = y - np.convolve(y, np.ones(2000) / 2000, 'same'); y = (y / np.abs(y).max() * 28000).astype('<i2'); w = wave.open(sys.argv[3], 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(int(round(F0 * per))); w.writeframes(y.tobytes()); w.close(); print('wrote', sys.argv[3], '%.0f s: each instrument = original, 1 loop voice, 4 loop voices, 4 with level' % (len(y) / F0 / per))
