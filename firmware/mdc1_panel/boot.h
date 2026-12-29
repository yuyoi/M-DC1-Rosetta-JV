// What our ROM in the M-DC1 has to get again after every power-up: code and tables that live in its RAM (the SAM engine, a sound's rows).
// No burn: the PC makes the list (fx_lab/make_boot.py) and leaves it here as /boot.bin; once the ROM answers we check its RAM against the
// list and send only if something differs. Needs ROM version 3 or up (LOAD, message 04).
// File: "RBT1", the ROM version it was made for, then records until the end:
//   'L' addr(2) len(2) bytes   load, then read back        'P' addr(2) value   poke
//   'M' len(1) bytes          one Roland parameter message (DT1, F0 .. F7) into a part's temporary patch: the patch a sample plays through. Roland forgets it at
//                             power-off, so it goes out after the RAM part, but ONLY when the RAM differed (= the M-DC1 was restarted): an ESP restart leaves the sounds alone.
// Every address must lie in our own RAM (E000-F7FF, F900-FE7F): a list that writes anywhere else is refused whole.
#pragma once
#include <Arduino.h>
#include <FFat.h>
#include "panel.h"

namespace boot {
static const char* const PATH = "/boot.bin";
constexpr uint32_t MAXLEN = 24 * 1024; constexpr uint16_t WRS = 0xF8D4;
static uint8_t* img = nullptr; static uint32_t len = 0;           // the list, in memory
static String last = "no list"; static bool tried = false; static uint32_t goneSince = 0;

static bool ours(uint32_t a, uint32_t n) { return n && ((a >= 0xE000 && a + n <= 0xF800) || (a >= 0xF900 && a + n <= 0xFE80)); }
// null = a good list. Checks the whole shape before anything is sent.
static bool patchMsg(const uint8_t* m, uint32_t k) {          // F0 41 10 46 12 | 00 part 20..2B offset | data | sum | F7
  if (k < 12 || m[0] != 0xF0 || m[1] != 0x41 || m[2] != 0x10 || m[3] != 0x46 || m[4] != 0x12 || m[5] != 0 || m[6] > 7 || (m[7] != 0x20 && (m[7] < 0x28 || m[7] > 0x2B)) || m[k - 1] != 0xF7) return false;
  uint8_t sum = 0; for (uint32_t i = 5; i < k - 1; i++) { if (m[i] & 0x80) return false; sum += m[i]; }
  return !(sum & 0x7F);
}
static const char* check(const uint8_t* b, uint32_t n) {
  if (n < 6 || memcmp(b, "RBT1", 4)) return "Not a boot list";
  for (uint32_t i = 5; i < n;) {
    if (b[i] == 'P') { if (i + 4 > n || !ours(b[i + 1] << 8 | b[i + 2], 1)) return "A poke outside our RAM"; i += 4; }
    else if (b[i] == 'L') { if (i + 5 > n) return "Cut short"; uint32_t a = b[i + 1] << 8 | b[i + 2], k = b[i + 3] << 8 | b[i + 4]; if (!ours(a, k) || i + 5 + k > n) return "A load outside our RAM"; i += 5 + k; }
    else if (b[i] == 'M') { if (i + 2 > n || i + 2 + b[i + 1] > n) return "Cut short"; if (!patchMsg(b + i + 2, b[i + 1])) return "Not a patch message"; i += 2 + b[i + 1]; }
    else return "Unknown record";
  }
  return nullptr;
}
static void read() {
  free(img); img = nullptr; len = 0; File f = FFat.open(PATH); if (!f) { last = "no list"; return; }
  uint32_t n = f.size(); if (n > MAXLEN || !(img = (uint8_t*)malloc(n))) { f.close(); last = "list too big"; return; }
  len = f.read(img, n); f.close(); const char* why = len == n ? check(img, len) : "Can't read the list";
  if (why) { free(img); img = nullptr; len = 0; last = why; } else last = "list waits for the M-DC1";
}
static const char* store(const uint8_t* b, uint32_t n) {
  if (const char* why = check(b, n)) return why;
  File f = FFat.open("/boot.new", "w"); if (!f) return "Can't write to the disk";
  uint32_t got = f.write(b, n); f.close(); if (got != n) { FFat.remove("/boot.new"); return "The disk stopped writing"; }
  FFat.remove(PATH); if (!FFat.rename("/boot.new", PATH)) return "Can't rename on the disk";
  read(); return img ? nullptr : "Stored, but it does not read back";
}
static void forget() { FFat.remove(PATH); free(img); img = nullptr; len = 0; last = "no list"; }

// Is the M-DC1's RAM already as the list leaves it? A poke counts with its LAST value in the list (the hooks are switched off, then on).
static bool same(bool& answered) {
  uint8_t b[48]; answered = true;
  for (uint32_t i = 5; i < len;) {
    if (img[i] == 'M') { i += 2 + img[i + 1]; continue; }
    uint16_t a = img[i + 1] << 8 | img[i + 2];
    if (img[i] == 'P') {
      bool later = false; for (uint32_t j = i + 4; j < len;) { if (img[j] == 'P') { if ((img[j + 1] << 8 | img[j + 2]) == a) later = true; j += 4; } else if (img[j] == 'M') j += 2 + img[j + 1]; else j += 5 + (img[j + 3] << 8 | img[j + 4]); }
      if (!later) { if (!panel::peek(a, b, 1)) { answered = false; return false; } if (b[0] != img[i + 3]) return false; }
      i += 4;
    } else {
      uint32_t k = img[i + 3] << 8 | img[i + 4];
      for (uint32_t o = 0; o < k; o += 48) { uint8_t c = min<uint32_t>(48, k - o); if (!panel::peek(a + o, b, c)) { answered = false; return false; } if (memcmp(b, img + i + 5 + o, c)) return false; }
      i += 5 + k;
    }
  }
  return true;
}
// One block with LOAD, up to 128 bytes, checked with the ROM's own running sum.
static bool block(uint16_t a, const uint8_t* d, uint32_t k) {
  static uint8_t m[8 + 2 * 128]; uint8_t v[2]; uint16_t sum = 0; uint32_t n = 0;
  m[n++] = 0xF0; m[n++] = 0x7D; m[n++] = 0x04; m[n++] = a >> 12; m[n++] = a >> 8 & 15; m[n++] = a >> 4 & 15; m[n++] = a & 15;
  for (uint32_t i = 0; i < k; i++) { m[n++] = d[i] >> 4; m[n++] = d[i] & 15; sum += d[i]; } m[n++] = 0xF7;
  for (int t = 0; t < 3; t++) {
    panel::poke(WRS, 0); panel::poke(WRS + 1, 0); panel::raw(m, n);
    if (panel::peek(WRS, v, 2) && (v[0] << 8 | v[1]) == sum) return true;
  }
  return false;
}
// Sends the list if the RAM differs (always = send anyway). Blocks for some seconds.
static void run(bool always = false) {
  if (!img) { last = "no list"; return; }
  if (!panel::alive()) { last = "the M-DC1 does not answer"; return; }
  if (panel::version != img[4]) { last = String("list is for ROM ") + img[4] + ", the M-DC1 has ROM " + panel::version; return; }
  uint32_t t = millis(), sent = 0, kept = 0; bool ans;
  if (!always && same(ans)) { last = String("already there, checked in ") + (millis() - t) / 100 / 10.0 + " s"; return; }
  uint32_t msgs = 0;
  for (uint32_t i = 5; i < len;) {
    if (img[i] == 'M') { i += 2 + img[i + 1]; continue; }
    uint16_t a = img[i + 1] << 8 | img[i + 2];
    if (img[i] == 'P') { panel::poke(a, img[i + 3]); i += 4; continue; }
    uint32_t k = img[i + 3] << 8 | img[i + 4]; bool there = true; uint8_t b[48];          // a block that survived in the battery RAM is not sent again
    for (uint32_t o = 0; o < k && there; o += 48) { uint8_t c = min<uint32_t>(48, k - o); there = panel::peek(a + o, b, c) && !memcmp(b, img + i + 5 + o, c); }
    if (there) { kept += k; i += 5 + k; continue; }
    for (uint32_t o = 0; o < k; o += 128) { uint32_t c = min<uint32_t>(128, k - o); if (!block(a + o, img + i + 5 + o, c)) { last = String("FAILED: a block did not arrive at ") + String(a + o, HEX); return; } sent += c; }
    i += 5 + k;
  }
  bool good = same(ans);
  if (good) for (uint32_t i = 5; i < len;) {          // the patch last: the sample engine is whole before a note can reach it
    if (img[i] == 'M') { midiio::send(img + i + 2, img[i + 1]); delay(60); msgs++; i += 2 + img[i + 1]; }
    else i += img[i] == 'P' ? 4 : 5 + (img[i + 3] << 8 | img[i + 4]);
  }
  last = good ? String("loaded ") + sent + " bytes (" + kept + " were still there), " + msgs + " patch messages, in " + (millis() - t) / 100 / 10.0 + " s" : ans ? "FAILED: it does not read back" : "FAILED: the M-DC1 stopped answering";
  panel::lastHold = 0;
}

static void begin() { read(); }
// Once after the M-DC1 comes up (it and we get power together), and again if it was gone for a while.
static void poll() {
  uint32_t now = millis();
  if (!panel::alive()) { if (!goneSince) goneSince = midiio::stamp(); if (now - goneSince > 4000) tried = false; return; }
  goneSince = 0;
  if (tried || !img || panel::version < 3) return;
  tried = true; run();
}
}  // namespace boot
