// One JV patch, and SysEx in and out of it. A patch = 34 common bytes + 4 tones, kept exactly as they arrived, so a file goes out as it came in.
// A tone is 117 bytes in the M-DC1, 116 in a JV-880 dump and 115 in a JV-80 one: the missing end is filled with the default.
// Only sizes and ranges are known from the M-DC1's own ROM (patchdef.h); the two JV tone lengths are from memory, so 115-117 are all accepted.
#pragma once
#include <Arduino.h>
#include "jv.h"
#include "patchdef.h"

namespace jvpatch {
constexpr int NAME = 12, COMMON = 34, TONE = 117, TONE_MIN = 115, BYTES = COMMON + 4 * TONE; constexpr uint8_t MODEL = 0x46, DEVICE = 0x10;
struct Patch { uint8_t d[BYTES]; uint8_t toneLen; uint8_t spare[7]; uint16_t crc; };      // = one record on the disk
static_assert(sizeof(Patch) == 512, "a patch is one 512-byte record");

static uint16_t crc(const Patch& p) {
  uint16_t c = 0xFFFF; const uint8_t* b = (const uint8_t*)&p;
  for (int i = 0; i < 510; i++) { c ^= b[i] << 8; for (int k = 0; k < 8; k++) c = c & 0x8000 ? c << 1 ^ 0x1021 : c << 1; }
  return c;
}
static void seal(Patch& p) { memset(p.spare, 0, sizeof p.spare); p.crc = crc(p); }
static bool intact(const Patch& p) { return p.crc == crc(p); }
static int offset(int block) { return block ? COMMON + (block - 1) * TONE : 0; }             // block 0 = common, 1-4 = tones
static const uint8_t* limits(int i) { return i < COMMON ? patchdef::COMMON[i] : patchdef::TONE[(i - COMMON) % TONE]; }
static void init(Patch& p) { for (int i = 0; i < BYTES; i++) p.d[i] = limits(i)[0]; memcpy(p.d, "INIT        ", NAME); p.toneLen = TONE; seal(p); }
static String name(const Patch& p) {
  char t[NAME + 1]; for (int i = 0; i < NAME; i++) t[i] = p.d[i] >= 32 && p.d[i] < 127 ? p.d[i] : ' '; t[NAME] = 0;
  String s = t; s.trim(); return s;
}
static void setName(Patch& p, const String& s) { for (int i = 0; i < NAME; i++) { char c = i < (int)s.length() ? s[i] : ' '; p.d[i] = c >= 32 && c < 127 ? c : ' '; } seal(p); }
// Makes a copy the M-DC1 takes completely: anything outside its range becomes the default, or the previous patch would shine through.
// Returns how many values that changed, not counting the wave group (always 1 here: the unit has one list of 256 waves).
static int fit(Patch& p) {
  int n = 0;
  for (int i = 0; i < BYTES; i++) { const uint8_t* l = limits(i); if (p.d[i] < l[1] || p.d[i] > l[2]) { p.d[i] = l[0]; if (i < COMMON || (i - COMMON) % TONE) n++; } }
  return n;
}
// DT1 for one block. a0 a1 = the patch's place (00 0n = part n+1, 01/02 40+n = JV internal/card patch n+1).
static uint32_t dt1(const Patch& p, int block, uint8_t a0, uint8_t a1, int toneLen, uint8_t* out) {
  uint8_t body[4 + TONE] = {a0, a1, (uint8_t)(block ? 0x27 + block : 0x20), 0}; int n = block ? toneLen : COMMON;
  memcpy(body + 4, p.d + offset(block), n); return jv::frame(DEVICE, MODEL, 0x12, body, 4 + n, out);
}

// Reads a stream of bytes (.syx, or a .mid with SysEx in it) and hands over every whole patch.
struct Reader {
  void (*out)(Patch&) = nullptr;
  int patches = 0, partial = 0, damaged = 0, otherModel = 0, notPatch = 0;                     // what was in there
  void begin(void (*f)(Patch&)) { *this = Reader(); out = f; }
  void feed(uint8_t c) {
    if (seen < 4) { head[seen++] = c; if (seen == 4) smf = !memcmp(head, "MThd", 4); }
    if (skip) { if (!(c & 0x80)) skip = false; return; }                                        // a .mid puts a length after F0
    if (c == 0xF0) { if (in) damaged++; in = true; n = 0; m[n++] = c; skip = smf; return; }
    if (!in) return;
    if (c >= 0xF8) return;
    if (c & 0x80) { in = false; if (c != 0xF7) { damaged++; return; } if (n < sizeof m) m[n++] = c; message(); return; }
    if (n < sizeof m) m[n++] = c;                                                               // too long = no F7 at the end = not ours
  }
  void end() { if (in) { damaged++; in = false; } flush(); }
 private:
  uint8_t m[256], head[4]; uint32_t n = 0; int seen = 0; bool in = false, smf = false, skip = false;
  Patch p; int len[5] = {}; bool open = false; uint8_t k0 = 0, k1 = 0;
  void flush() {
    if (!open) return;
    open = false; bool whole = len[0] == COMMON; for (int t = 1; t < 5; t++) whole &= len[t] >= TONE_MIN && len[t] == len[1];
    if (!whole) { partial++; return; }
    p.toneLen = len[1]; seal(p); patches++; if (out) out(p);
  }
  void message() {
    if (n < 6 || m[1] != 0x41 || m[4] != 0x12) { notPatch++; return; }
    if (m[3] != MODEL) { otherModel++; return; }
    if (n < 12 || m[n - 1] != 0xF7 || !jv::dt1ok(m, n)) { damaged++; return; }
    uint8_t a0 = m[5], a1 = m[6], a2 = m[7]; int at = m[8], k = n - 11, b = a2 == 0x20 ? 0 : a2 >= 0x28 && a2 <= 0x2B ? a2 - 0x27 : -1;
    if (b < 0 || !((a0 == 0 && a1 <= 8) || ((a0 == 1 || a0 == 2) && a1 >= 0x40))) { notPatch++; return; }
    if (open && (a0 != k0 || a1 != k1 || (len[b] && !at))) flush();
    if (!open) { init(p); memset(len, 0, sizeof len); open = true; k0 = a0; k1 = a1; }
    if (at != len[b] || at + k > (b ? TONE : COMMON)) { damaged++; return; }                    // a hole or too much: the patch stays incomplete
    memcpy(p.d + offset(b) + at, m + 9, k); len[b] += k;
  }
};
}  // namespace jvpatch
