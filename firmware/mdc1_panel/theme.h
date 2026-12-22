// The colours. Same recipe as the S2000's screen: a dark background, calm letters, and a bar whose colours run across it. The first one is the default.
#pragma once
#include <Preferences.h>
#include <math.h>
namespace theme {
struct Theme { const char* name; uint32_t bg, off, dim, ink; uint8_t n; uint32_t stop[5]; };                    // ink = the letters on the bar
static const Theme ALL[] = {
  {"OCEAN", 0x030A14, 0x0C1A2C, 0x7FA6D8, 0x020812, 5, {0x4A82FF, 0x3896FF, 0x26AEFF, 0x28C8FF, 0x55E6F5}},
  {"MIDNIGHT", 0x04061A, 0x0E1434, 0x8794DC, 0x04061A, 5, {0x7470FF, 0x5F84FF, 0x4A9CFF, 0x5F84FF, 0x8474FF}},
  {"GLACIER", 0x06263F, 0x0B3553, 0x8FC1E0, 0x06263F, 4, {0xBFE6FF, 0xFFFFFF, 0xDDF4FF, 0x9AD6FF}},
  {"S2000 PURPLE", 0x070612, 0x110F22, 0x8E86C8, 0x070612, 5, {0x8F45FF, 0x6450FF, 0x4A74FF, 0x9A45FF, 0xD05CFF}},
};
constexpr int N = sizeof ALL / sizeof *ALL; static int now = 0; static uint32_t ramp[256];
static uint32_t mix(uint32_t x, uint32_t y, int f) { uint32_t c = 0; for (int s = 0; s < 24; s += 8) c |= ((x >> s & 255) * (256 - f) + (y >> s & 255) * f >> 8) << s; return c; }
static void use(int i) { now = i < 0 || i >= N ? 0 : i; const Theme& t = ALL[now]; for (int k = 0; k < 256; k++) { int p = k * (t.n - 1) * 256 / 255, a = min(p >> 8, t.n - 2); ramp[k] = mix(t.stop[a], t.stop[a + 1], p - (a << 8)); } }
static const Theme& t() { return ALL[now]; }
static void load() { Preferences p; p.begin("look", true); use(p.getInt("theme", 0)); p.end(); }
static void save() { Preferences p; p.begin("look", false); if (p.getInt("theme", -1) != now) p.putInt("theme", now); p.end(); }
}  // namespace theme
