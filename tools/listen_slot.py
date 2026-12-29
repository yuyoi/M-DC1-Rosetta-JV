"""Half one of the one-byte wave ROM: asks the panel what it hears on the empty slot's select, and says what it means.  python tools/listen_slot.py HOST [raw file]
Order: the listener checks itself on a loose pin, listens to the resting Roland, finds the slot's address, parks a silent voice on it, listens again, stops the voice."""
import sys, urllib.request, urllib.error, urllib.parse
def parse(txt):
    """-> count, us, [(start, end)] of the lows in ns, cut"""
    h, _, r = txt.partition('\n'); w = h.replace(',', '').split(); t = [int(x) for x in r.split()]; high = w[6] == 'high'
    t = t if high else t[1:]; return int(w[1]), int(w[3]), list(zip(t[::2], t[1::2])), w[8] == '1'
def pattern(lows, lo=28000, hi=34500, tol=130):
    """the group of pulses that comes back once per sound frame (about 31 us): (pulses per frame, frame ns, longest quiet stretch in it) or None"""
    s = [a for a, _ in lows]
    for k in range(1, min(200, len(s) // 4 + 1)):
        d = [s[i + k] - s[i] for i in range(len(s) - k)]; m = sorted(d)[len(d) // 2]
        if lo < m < hi and sum(abs(x - m) <= tol for x in d) >= .97 * len(d): i = max(range(k), key=lambda i: s[i + 1] - lows[i][1]); return k, m, s[i + 1] - lows[i][1]
    return None
def tell(name, txt):
    c, us, lows, cut = parse(txt); w = sorted(b - a for a, b in lows); p = pattern(lows)
    print('%-28s %6d pulses in %d us, seen one by one: %d%s' % (name, c, us, len(lows), '  (more than fit)' if cut else ''))
    if w: print(' ' * 29 + 'low for %d / %d / %d ns (shortest / middle / longest)' % (w[0], w[len(w) // 2], w[-1]))
    if p: print(' ' * 29 + 'every %.2f us the same %d pulse(s), longest quiet stretch %.2f us' % (p[1] / 1000, p[0], p[2] / 1000))
    if not cut and abs(c - len(lows)) > 2: print(' ' * 29 + 'the two ways of counting differ: some pulses are too short to time')
    return c, lows, p, cut
def main(host, raw=None):
    keep = []
    def get(**a):
        try: r = urllib.request.urlopen('http://%s/slot?%s' % (host, urllib.parse.urlencode(a)), timeout=60).read().decode()
        except urllib.error.HTTPError as e: r = 'ERROR ' + e.read().decode()
        keep.append('%s\n%s\n' % (a, r)); return r
    try:
        c, lows, _, _ = tell('listener, its own 1 MHz', get(us=1000, test=1)); w = sorted(b - a for a, b in lows)
        if abs(c - 1000) > 5 or abs(len(lows) - 1000) > 5 or not 60 <= w[len(w) // 2] <= 190: print('The listener itself is not right: nothing below counts'); return 2
        rest = tell('Roland at rest', get(us=2000)); reads = {}
        for a in ('000000', 'A00000', 'C00000'): r = get(wave=a, n=8); reads[a] = int(r) if r.isdigit() else r; print('CPU reads %s: %s pulses' % (a, reads[a]))
        hit = [a for a in ('A00000', 'C00000') if isinstance(reads[a], int) and reads[a] >= 400 and reads[a] > 3 * max(1, reads['000000'] if isinstance(reads['000000'], int) else 1)]
        if len(hit) != 1: print('RESULT: this wire does not follow one empty slot. Wrong pad, no contact, or it moves for every address.'); return 1
        print('This slot is address ' + hit[0]); r = get(stand=hit[0])
        if r != 'standing': print('RESULT: the voice could not be parked:', r); return 1
        try: got = [tell('voice parked, round %d' % i, get(us=3000)) for i in (1, 2, 3)]
        finally: print('voice:', get(stand='0'))
        ps = [p for _, _, p, _ in got]
        if all(ps) and len({p[0] for p in ps}) == 1:
            k, f, q = ps[0]; good = q > 1500
            print('RESULT: the chip reads the slot %d time(s) per sound frame (%.0f Hz). %s' % (k, 1e9 / f, 'The ESP has %.1f us to change the byte: half two can go on.' % (q / 1000) if good else 'The pause is too short to change the byte in: half two needs another idea.')); return 0 if good else 1
        print('RESULT: no steady pattern while the voice is parked. Send me the raw file.'); return 1
    finally:
        if raw: open(raw, 'w').write('\n'.join(keep))
if __name__ == '__main__': sys.exit(main(*sys.argv[1:3]))
