"""Copies the M-DC1's wave ROMs to the PC through the running unit (our ROM in IC10 + the ESP on Wi-Fi). Don't play it meanwhile.
  python tools/dump_waves.py http://192.168.4.1 dumps/waves.bin [start_hex end_hex]      default 000000-A00000 (10 MB, 5 x D23C16026)
Stops and resumes where it left off (the file's length is the progress). Every block has a checksum; --verify N re-reads N random spots at the end."""
import sys, os, time, random, urllib.request, urllib.error
CH = 126 * 56
def get(url, a, n, tries=8):
    for t in range(tries):
        try:
            with urllib.request.urlopen('%s/wave?a=%06X&n=%d' % (url, a, n), timeout=20) as r: d = r.read()
            if len(d) == n * 56: return d
        except (urllib.error.URLError, OSError) as e: err = e
        time.sleep(.3 * (t + 1))
    raise SystemExit('stuck at %06X, run it again to go on from there' % a)
def main(url, path, start=0, end=0xA00000, verify=20):
    have = os.path.getsize(path) if os.path.exists(path) else 0; a = start + have; t0 = time.time(); a0 = a
    with open(path, 'ab') as f:
        while a < end:
            d = get(url, a, min(126, -(-(end - a) // 56)))[:end - a]; f.write(d); f.flush(); a += len(d)
            v = (a - a0) / max(time.time() - t0, .001); print('\r%06X  %5.1f %%  %.1f KB/s  %d min left ' % (a, 100 * (a - start) / (end - start), v / 1024, (end - a) / v / 60), end='', flush=True)
    data = open(path, 'rb').read(); bad = 0
    for _ in range(verify):
        o = random.randrange(max(1, len(data) - 56)); bad += get(url, start + o, 1)[:len(data) - o] != data[o:o + 56]
    print('\ndone, %d bytes, %d of %d spot checks wrong' % (len(data), bad, verify)); return bad
if __name__ == '__main__':
    v = sys.argv[1:]; sys.exit(1 if main(v[0].rstrip('/'), v[1], *(int(x, 16) for x in v[2:4])) else 0)
