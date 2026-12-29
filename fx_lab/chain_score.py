"""Little scores for the chain engine demo (fx_lab/live_chainp.py play NAME). A score = a function -> [(seconds, [midi bytes ...])], sorted; notes that start together go out in ONE message.
All keys 36..72 (the marker wave's key zone tops out at 72), channel 3."""
CH = 2
def build(notes, bpm):
    """notes: (beat, key, beats long, velocity)"""
    b = 60.0 / bpm; ev = {}
    for at, key, ln, vel in notes:
        assert 36 <= key <= 72, key
        ev.setdefault(round(at * b, 4), []).extend([0x90 | CH, key, vel]); ev.setdefault(round((at + ln) * b - 0.03, 4), []).extend([0x80 | CH, key, 0])
    return sorted(ev.items())
def caravan():
    """8 bars, 4/4, 80 bpm: Am9 - Fmaj7 - Cmaj7 - G - Am7 - Fmaj7 - Dm7 G7 - Cmaj9. Bass + two or three chord notes + a tune on top. Made up for this test."""
    n = []; B, C, M = 92, 78, 108
    def bar(k, bass, chord, tune):
        t = 4 * k; n.append((t, bass, 3.9, B)); n.extend((t + 0.02 * i, c, 3.6, C) for i, c in enumerate(chord)); n.extend((t + at, key, ln, M) for at, key, ln in tune)
    bar(0, 45, (60, 64), ((1, 71, 1), (2, 69, 1), (3, 67, 1)))
    bar(1, 41, (57, 60), ((0, 64, 1.5), (1.5, 69, 1), (2.5, 72, 1.4)))
    bar(2, 48, (55, 59), ((0, 64, 1), (1, 67, 1), (2, 64, 1), (3, 62, 1)))
    bar(3, 43, (59, 62), ((0, 67, 2), (2, 62, 1), (3, 59, 1)))
    bar(4, 45, (55, 60), ((0, 64, 1), (1, 72, 1), (2, 71, 1), (3, 69, 1)))
    bar(5, 41, (57, 60), ((0, 67, 1), (1, 69, 1), (2, 65, 2)))
    n += [(24, 38, 1.9, B), (24, 57, 1.8, C), (24.02, 60, 1.8, C), (24, 65, 1, M), (25, 69, 1, M), (26, 43, 1.9, B), (26, 59, 1.8, C), (26.02, 62, 1.8, C), (26, 65, 1, M), (27, 67, 1, M)]
    n += [(28, 36, 6, B), (28.5, 48, 5.5, C), (29, 55, 5, C), (29.5, 59, 4.5, C), (30, 62, 4, C), (30.5, 64, 3.5, M), (31.5, 67, 2.5, M), (32.5, 72, 2, M)]
    return build(n, 80)
def chords():
    """four plain chords, 6 notes each: the short test"""
    n = []
    for k, ch in enumerate(((45, 52, 57, 60, 64, 69), (41, 53, 57, 60, 65, 69), (48, 52, 55, 60, 64, 67), (43, 50, 55, 59, 62, 67))): n.extend((2.5 * k + 0.03 * i, key, 2.2, 95) for i, key in enumerate(ch))
    return build(n, 60)
SCORES = dict(caravan=caravan, chords=chords)
if __name__ == '__main__':
    for nm, f in SCORES.items(): ev = f(); print(nm, len(ev), 'messages,', sum(len(m) // 3 for t, m in ev if m[0] & 0xF0 == 0x90), 'notes, %.1f s' % ev[-1][0])
