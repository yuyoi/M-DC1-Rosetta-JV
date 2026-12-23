"""Turns a sound into a JUMP LIST: a list of places in Roland's own wave ROMs. A normal voice plays 4 bytes there, then jumps to the next place, and the pieces add up to the sound.
The ROM bytes are the vocabulary, the list is the text. See docs/JUMP_LIST.md.   Needs dumps/waves.bin from YOUR unit (tools/dump_waves.py).
  python tools/jump_list.py sound.wav out.npy [bank 0-9, default 8] [seconds]      a one-shot, plus out.wav = what the chip will add it up to
  python tools/jump_list.py chord out.npy                                          a little chord that loops, for tools/jump_play.py
The list holds places only, no Roland data."""
import sys, os, wave
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, wave_decode as W
RATE, N, LEVEL = 32000, 4, .10                       # Roland's own waves peak around here too; louder needs bigger steps, and those are rare in the ROMs
def book(rom, bank, n=N):
    """every piece of n bytes in a 1 MB bank, as running sums. A piece stays inside one block of 16 bytes, because a block shares one exponent."""
    d = W.steps(rom, bank << 20, 1 << 20).astype(np.float32); m = len(d) - n; c = np.empty((m, n), np.float32); s = np.zeros(m, np.float32)
    for j in range(n): s = s + d[j:j + m]; c[:, j] = s
    keep = np.flatnonzero((np.arange(m) >= 0x8000) & (np.arange(m) % 16 <= 16 - n) & (abs(c).max(1) < 4e5)); return c[keep], keep      # the first 32 KB of a bank are the exponents
def far(keep, p): return abs(((keep - p + 32768) & 65535) - 32768) >= 8      # the player tells pieces apart by the low 16 bits
def fit(y, C, keep, loop=False, n=N):
    """y in the chip's 20-bit scale -> the places, and what they add up to. loop: the last piece lands exactly on 0 again."""
    w = np.ones(n, np.float32); w[-1] = 2; Cw = C * w; q = (C * Cw).sum(1); S = 0.; P = []; out = []; m = len(y) // n
    for i in range(m):
        e = q - 2 * (Cw @ (y[i * n:i * n + n] - S).astype(np.float32))
        if P: e[~far(keep, P[-1])] = np.inf
        if loop and i == m - 1: e[C[:, -1] != -S] = np.inf; e[~far(keep, P[0])] = np.inf
        k = int(np.argmin(e)); assert e[k] < np.inf, 'no piece fits'
        out.append(S + C[k]); S += float(C[k, -1]); P.append(int(keep[k]))
    return np.array(P), np.concatenate(out)
def quality(y, o): y = y[:len(o)]; return 10 * np.log10((y ** 2).mean() / ((o - y) ** 2).mean())
def chord(L=1200):
    t = np.arange(1, L + 1); y = np.zeros(L)
    for m in (4, 5, 6, 8, 12):
        for h in range(1, 40):
            if m * h < 420: y += np.sin(2 * np.pi * m * h * t / L + h * .7 * m) / h
    y -= y[-1]; return y / abs(y).max()
if __name__ == '__main__':
    what, out = sys.argv[1:3]; bank = int(sys.argv[3]) if len(sys.argv) > 3 else 8; rom = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'dumps', 'waves.bin'), 'rb').read()
    if what == 'chord': x, loop = chord(), True
    else:
        import play; x, r = play.read(what); loop = False
        if r > RATE: k = 63; h = np.sinc(np.arange(-k, k + 1) * RATE / r * .96) * np.hanning(2 * k + 1); x = np.convolve(x, h / h.sum(), 'same')
        x = np.interp(np.arange(int(len(x) * RATE / r)) * r / RATE, np.arange(len(x)), x); x = x[:int(float(sys.argv[4]) * RATE)] if len(sys.argv) > 4 else x; x = x / max(1e-9, abs(x).max())
    y = x * LEVEL * 2 ** 19; P, o = fit(y, *book(rom, bank), loop); np.save(out, np.r_[bank, P])
    print('%d pieces for %.2f s, bank %d, %.1f dB, %.1f KB' % (len(P), len(o) / RATE, bank, quality(y, o), len(P) * 3 / 1024))
    w = wave.open(os.path.splitext(out)[0] + '.wav', 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE); w.writeframes((o / abs(o).max() * 30000).astype('<i2').tobytes()); w.close()
