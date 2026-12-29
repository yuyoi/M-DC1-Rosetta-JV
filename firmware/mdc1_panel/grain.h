// GRAIN FX (fx_lab/build_chain.py, GRAINS): the sample in the M-DC1's RAM is cut into up to 48 grains; which grain follows which is a table in RAM. This writes that table, live.
// From the pads page (socket text): "grain" = what is loaded? | "grain off" | "grain stutter N" (blocks of N grains go round) | "grain back" | "grain mix" (a new random order each time).
// Answer: "grain COUNT MODE N" (COUNT 0 = the loaded sample has no grains). Two tables: the idle one is written and checked, then ONE byte switches over, so the engine never sees half a pointer.
#pragma once
#include <stdint.h>
#include <string.h>
namespace grain {
constexpr uint16_t GT = 0xE880, GT2 = 0xE800, META = 0xE8E0, LIST = 0xE900; constexpr uint8_t GMAX = 48;
enum { OFF, STUTTER, BACK, MIX };
// st[g] = list pointer of grain g, home[g] = what follows it normally. rnd(n) = 0 .. n-1
template <class Rnd> static void order(uint8_t mode, uint8_t len, uint8_t n, const uint16_t* st, const uint16_t* home, uint16_t* out, Rnd rnd) {
  for (uint8_t g = 0; g < n; g++) out[g] = home[g];
  if (mode == STUTTER) { if (!len) len = 1; for (uint8_t g = 0; g < n; g++) if (g % len == len - 1 || g == n - 1) out[g] = st[g - g % len]; }
  if (mode == BACK) for (uint8_t g = 0; g < n; g++) out[g] = st[g ? g - 1 : n - 1];
  if (mode == MIX) { uint8_t p[GMAX]; for (uint8_t g = 0; g < n; g++) p[g] = g; for (uint8_t g = n - 1; g > 0; g--) { uint8_t j = rnd(g + 1), t = p[g]; p[g] = p[j]; p[j] = t; } for (uint8_t g = 0; g < n; g++) out[p[g]] = st[p[(g + 1) % n]]; }
}
// the 16 bytes at META and the home table -> usable? (every pointer inside the list, or the end mark)
static bool sane(const uint8_t* m, const uint16_t* home, uint16_t* st) {
  uint8_t n = m[2]; uint16_t first = m[4] << 8 | m[5], end = m[6] << 8 | m[7], sum = 0;
  if (m[0] != 'G' || m[1] != 'R' || n < 2 || n > GMAX || first != LIST || (m[12] << 8 | m[13]) < GT2) return false;
  st[0] = first; for (uint8_t g = 0; g < n; g++) { uint16_t h = home[g]; sum += h; if (h & 1 || h < first || h > end) return false; if (g + 1 < n) { st[g + 1] = h; if (h <= st[g]) return false; } }
  return sum == (m[14] << 8 | m[15]);
}
#ifdef ARDUINO
static uint8_t count = 0, mode = OFF, len = 2; static uint8_t meta[16]; static uint16_t st[GMAX], home[GMAX];
static bool look() {          // what is loaded now? The table is read again only when the 12 fixed bytes or its sum changed
  uint8_t m[16], b[2 * GMAX]; if (!panel::alive() || !panel::peek(META, m, 16)) { count = 0; return false; }
  bool same = count && !memcmp(m, meta, 12) && m[14] == meta[14] && m[15] == meta[15]; memcpy(meta, m, 16); if (same) return true;
  count = 0; mode = OFF; if (m[0] != 'G' || m[1] != 'R' || m[2] < 2 || m[2] > GMAX) return false;
  uint16_t at = m[8] << 8 | m[9]; for (uint16_t o = 0; o < 2 * m[2]; o += 48) if (!panel::peek(at + o, b + o, min(48, 2 * m[2] - o))) return false;
  for (uint8_t g = 0; g < m[2]; g++) home[g] = b[2 * g] << 8 | b[2 * g + 1];
  if (sane(m, home, st)) count = m[2]; return count;
}
// Zero the ROM's running sum, write the table, all in ONE send: our own backend messages may follow each other at once, and every separate SysEx waits 25 ms (a button took 209 ms that way)
static bool table(uint16_t a, const uint8_t* d, uint8_t k) {
  uint8_t m[2 * 10 + 8 + 2 * 2 * GMAX], v[2]; uint16_t sum = 0;
  for (int t = 0; t < 3; t++) {
    uint32_t n = 0; for (uint8_t w = 0; w < 2; w++) { uint16_t r = boot::WRS + w; const uint8_t p[] = {0xF0, 0x7D, 0x03, (uint8_t)(r >> 12), (uint8_t)(r >> 8 & 15), (uint8_t)(r >> 4 & 15), (uint8_t)(r & 15), 0, 0, 0xF7}; memcpy(m + n, p, 10); n += 10; }
    const uint8_t h[] = {0xF0, 0x7D, 0x04, (uint8_t)(a >> 12), (uint8_t)(a >> 8 & 15), (uint8_t)(a >> 4 & 15), (uint8_t)(a & 15)}; memcpy(m + n, h, 7); n += 7; sum = 0;
    for (uint8_t i = 0; i < k; i++) { m[n++] = d[i] >> 4; m[n++] = d[i] & 15; sum += d[i]; } m[n++] = 0xF7;
    panel::raw(m, n); if (panel::peek(boot::WRS, v, 2) && (v[0] << 8 | v[1]) == sum) return true;
  }
  return false;
}
static bool set(uint8_t md, uint8_t ln) {
  static uint32_t seen = 0; if (!count || millis() - seen > 3000) { if (!look()) return false; seen = millis(); }          // while someone plays with the buttons the sample is not looked up again each time
  uint16_t o[GMAX]; uint8_t b[2 * GMAX]; order(md, ln, count, st, home, o, [](uint8_t n) { return (uint8_t)(esp_random() % n); });
  for (uint8_t g = 0; g < count; g++) { b[2 * g] = o[g] >> 8; b[2 * g + 1] = o[g]; }
  uint16_t idle = meta[13] == (GT & 255) ? GT2 : GT; if (!table(idle, b, 2 * count)) return false;
  panel::poke(META + 13, idle & 255); meta[13] = idle & 255; mode = md; len = ln; return true;
}
template <class Ws> static bool socket(Ws& ws, uint8_t id, const uint8_t* p, size_t n) {
  if (n < 5 || n > 24 || memcmp(p, "grain", 5)) return false; char s[25]; memcpy(s, p, n); s[n] = 0; const char* a = s + 5; while (*a == ' ') a++;
  if (!*a) look(); else if (!strcmp(a, "off")) set(OFF, len); else if (!strncmp(a, "stutter", 7)) { int v = atoi(a + 7); set(STUTTER, v < 1 ? 1 : v > 24 ? 24 : v); } else if (!strcmp(a, "back")) set(BACK, len); else if (!strcmp(a, "mix")) set(MIX, len);
  String r = String("grain ") + count + " " + (mode == STUTTER ? "stutter" : mode == BACK ? "back" : mode == MIX ? "mix" : "off") + " " + len; ws.sendTXT(id, r); return true;
}
#endif
}  // namespace grain
