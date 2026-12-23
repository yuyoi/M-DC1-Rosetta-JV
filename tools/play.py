"""Plays a WAV on the M-DC1 through the ESP, no wave ROM and no burn: python tools/play.py 192.168.4.1 sound.wav [volume 0-1]
Any WAV Python can read (8/16/24 bit); it becomes mono, 8 bit, 31250 Hz. The M-DC1 is busy while it plays."""
import sys, os, wave, uuid, urllib.request, urllib.error
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ram_player as R
RATE = 31250
def convert(x, rate, vol=.8):
    """mono floats at any rate -> bytes for the wire"""
    x = np.asarray(x, float); n = int(len(x) * RATE / rate)
    if rate > RATE:                                                   # nothing above half the new rate may stay
        k = 63; h = np.sinc(np.arange(-k, k + 1) * RATE / rate * .96) * np.hanning(2 * k + 1); x = np.convolve(x, h / h.sum(), 'same')
    x = np.interp(np.arange(n) * rate / RATE, np.arange(len(x)), x); return R.encode(x / max(1e-9, abs(x).max()) * vol)
def read(path):
    w = wave.open(path); n, b, ch = w.getnframes(), w.getsampwidth(), w.getnchannels(); d = np.frombuffer(w.readframes(n), np.uint8)
    if b == 1: x = d.astype(float) - 128
    else: d = d.reshape(-1, b)[:, -2:] if b > 2 else d.reshape(-1, 2); x = d.copy().view('<i2')[:, 0].astype(float)
    return x.reshape(-1, ch).mean(1), w.getframerate()
def send(host, data):
    k = uuid.uuid4().hex; body = ('--%s\r\nContent-Disposition: form-data; name="f"; filename="s"\r\nContent-Type: application/octet-stream\r\n\r\n' % k).encode() + data + ('\r\n--%s--\r\n' % k).encode()
    q = urllib.request.Request('http://%s/play' % host, body, {'Content-Type': 'multipart/form-data; boundary=' + k, 'X-Rosetta': '1'})
    try: return urllib.request.urlopen(q, timeout=60 + len(data) / RATE * 2).read().decode()
    except urllib.error.HTTPError as e: return 'error: ' + e.read().decode()
if __name__ == '__main__':
    x, r = read(sys.argv[2]); d = convert(x, r, float(sys.argv[3]) if len(sys.argv) > 3 else .8); print('%.1f s of sound' % (len(d) / RATE), flush=True); print(send(sys.argv[1], d))
