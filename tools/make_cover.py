"""The start picture for the colour screen (428x142), all drawn here: a stone with three scripts (waves, hex, bits) wired to a circuit board.
  python tools/make_cover.py [preview.png]      writes firmware/mdc1_panel/cover.h"""
import sys, os, io
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from scipy.ndimage import gaussian_filter as G
W, H, S = 428, 142, 4; w, h = W * S, H * S; rng = np.random.default_rng(7); F = 'C:/Windows/Fonts/'
STOPS = np.array([[0x4A, 0x82, 0xFF], [0x38, 0x96, 0xFF], [0x26, 0xAE, 0xFF], [0x28, 0xC8, 0xFF], [0x55, 0xE6, 0xF5]], float) / 255      # theme.h, OCEAN
ramp = np.stack([np.interp(np.arange(w) / w, np.linspace(0, 1, 5), STOPS[:, i]) for i in range(3)], -1)[None]
def layer(): i = Image.new('L', (w, h)); return i, ImageDraw.Draw(i)
arr = lambda i: np.asarray(i, float) / 255
def bold(size, face='bahnschrift.ttf', name='Bold'):
    f = ImageFont.truetype(F + face, size * S)
    if name: f.set_variation_by_name(name)
    return f
yy, xx = np.mgrid[0:h, 0:w]
im = np.array([3, 10, 20]) / 255 * np.ones((h, w, 3)); im += np.exp(-(((xx - 355 * S) / (120 * S)) ** 2 + ((yy - 66 * S) / (80 * S)) ** 2))[..., None] * np.array([.02, .09, .20])
# the stone
P = [(300, 26), (309, 15), (331, 9), (352, 11), (371, 6), (389, 10), (396, 24), (410, 33), (417, 47), (415, 78), (419, 108), (411, 125), (396, 130), (380, 137), (338, 135), (306, 137), (299, 122), (302, 84), (297, 58)]
m, d = layer(); d.polygon([(x * S, y * S) for x, y in P], fill=255); stone = arr(m.filter(ImageFilter.GaussianBlur(1.2 * S / 2)))
# eight traces from the stone to the left edge, like the eight data wires
t, d = layer(); pads, dp = layer()
for i in range(8):
    y0, y1, c = 66 + i * 8, 101 + i * 4.6, 346 + i * 7; q = [(306, y0), (c - y0, y0), (c - y1, y1), (14 + (i * 37) % 60, y1)]
    d.line([(x * S, y * S) for x, y in q], fill=255, width=int(1.25 * S), joint='curve'); x, y = q[-1]; dp.ellipse([(x - 2.6) * S, (y - 2.6) * S, (x + 2.6) * S, (y + 2.6) * S], fill=255); dp.ellipse([(x - 1.1) * S, (y - 1.1) * S, (x + 1.1) * S, (y + 1.1) * S], fill=0)
tr = np.maximum(arr(t), arr(pads)) * (1 - stone); fade = np.clip((xx / S - 6) / 210, .22, 1)[..., None]
im += tr[..., None] * ramp * fade * .8 + G(tr, 3 * S)[..., None] * ramp * fade * .9
# pulses running along them
b, d = layer()
for i in range(8):
    x = 60 + (i * 83) % 190; y = 101 + i * 4.6; d.line([x * S, y * S, (x + 15) * S, y * S], fill=255, width=int(1.7 * S))
b = arr(b); im += b[..., None] * .75 + G(b, 2.2 * S)[..., None] * ramp * 1.6
# relief: rough stone, bevelled edge, light from the upper left
n = sum(G(rng.standard_normal((h, w)), s * S) * s * S * a for s, a in ((.5, .5), (1.6, .8), (6, 1.4))); inside = G(stone, 2.2 * S); z = inside * 26 + n * 1.5
gy, gx = np.gradient(z); nz = 1 / np.sqrt(1 + gx * gx + gy * gy); light = np.clip((-gx * -.55 + -gy * -.62) * nz + nz * .56, 0, 2)
rock = np.array([.115, .20, .33]) * light[..., None] * 1.5 + (np.clip(light - .93, 0, 1) ** 2)[..., None] * 1.2
# three scripts
g, d = layer(); mono = bold(9, 'consolab.ttf', None)
for r in range(3):                                                            # sound
    x = np.arange(306 * S, 411 * S); u = (x / S - 306) / 105; y = (24 + r * 10.5) * S + np.sin(u * (26 + 17 * r)) * np.sin(u * 3.1 + r) * np.exp(-((u * 3 + r * .4) % 1) * 1.6) * 6.2 * S
    d.line(list(zip(x, y)), fill=255, width=int(1.3 * S), joint='curve')
for r, s in enumerate(('F0 7D 08 A5 5A 01 00', '52 4F 53 45 54 54 41', '4A 56 2D 43 20 3A F7')): d.text((305 * S, (55 + r * 9.2) * S), s, font=mono, fill=255, features=None)
bits = ''.join(f'{b:08b}' for b in b'ROSETTA JV-C')
for r in range(5):
    for c in range(19):
        x, y, one = 307 + c * 5.55, 90 + r * 8.2, bits[(r * 19 + c) % len(bits)] == '1'
        d.rectangle([x * S, y * S, (x + 3.2) * S, (y + 5) * S], fill=255 if one else 0, outline=255 if one else 120, width=max(1, S // 4))
g = arr(g) * (G(stone, 1.2 * S) > .93); im = im * (1 - stone[..., None]) + rock * stone[..., None]
cut = np.clip(G(g, .7 * S) - np.roll(G(g, .7 * S), (S // 2, S // 2), (0, 1)), 0, 1); im *= 1 - .7 * cut[..., None]
im += g[..., None] * (ramp * .72 + .28) * 1.05 + G(g, 1.6 * S)[..., None] * ramp * .55 + G(g, 6 * S)[..., None] * ramp * .5
edge = np.clip(G(stone, .8 * S) * (1 - G(stone, .8 * S)) * 4, 0, 1); im += edge[..., None] * ramp * .55
# the name
a, d = layer(); d.text((13 * S, 5 * S), 'ROSETTA', font=bold(61), fill=255); a = arr(a); u, d = layer(); d.text((15 * S, 66 * S), 'JV-C', font=bold(30), fill=255); u = arr(u); k, d = layer(); d.text((87 * S, 77 * S), 'ROLAND M-DC1, REWRITTEN', font=bold(13, name='SemiBold'), fill=255); k = arr(k)
shine = np.clip(1.12 - (yy / S - 14) / 75, .6, 1.1)[..., None]; near = G(np.maximum(np.maximum(a, u), k), 2.5 * S)[..., None]; im = im * (1 - np.clip(near * 1.4, 0, .75)) + G(a, 6 * S)[..., None] * ramp * .42
im = im * (1 - a[..., None]) + np.clip(ramp * shine + np.clip(shine - 1, 0, 1), 0, 1) * a[..., None]; im = im * (1 - u[..., None]) + u[..., None]; im = im * (1 - k[..., None]) + np.array([.56, .72, .93]) * k[..., None]
im = np.clip(im, 0, 1).reshape(H, S, W, S, 3).mean((1, 3))
B = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) / 16 - .47; dither = np.tile(B, (H // 4 + 1, W // 4 + 1))[:H, :W]      # to the 65536 colours of the screen, no stripes
lv = np.array([31, 63, 31]); out = np.round(np.floor(np.clip(im * lv + .5 + dither[..., None] * .8, 0, lv)) * 255 / lv).astype(np.uint8)
f = io.BytesIO(); pic = Image.fromarray(out); pic.save(f, 'PNG', optimize=True); b = f.getvalue()
o = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'firmware', 'mdc1_panel', 'cover.h')
open(o, 'w', newline='\n').write('// The start picture, a PNG. Made by tools/make_cover.py\n#pragma once\n#include <stdint.h>\nstatic const uint8_t COVER_PNG[] = {\n' + ''.join(','.join(map(str, b[i:i + 40])) + ',\n' for i in range(0, len(b), 40)) + '};\n')
print(len(b), 'bytes'); 
if sys.argv[1:]: pic.resize((W * 4, H * 4), 0).save(sys.argv[1])
