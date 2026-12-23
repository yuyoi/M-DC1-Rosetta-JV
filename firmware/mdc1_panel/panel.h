// The M-DC1's front panel, taken over. Talks to our code inside the M-DC1's own ROM (tools/build_backend.py, "backend v1") over the MIDI UART.
// While taken over, a button press comes here and the Roland firmware never sees it. The takeover has to be refreshed: if this ESP dies,
// the original panel works again after a few seconds. Everything here does nothing until that ROM answers (alive()).
#pragma once
#include <Arduino.h>
#include <Preferences.h>
#include "midiio.h"
#include "jv.h"
#include "library.h"

namespace panel {
constexpr uint16_t BASE = 0xF800, HOLD = BASE + 0x10, LEDON = BASE + 0x11, INJ = BASE + 0x12, LEDBUF = BASE + 0xC0, DIGITS = 0x248A;
constexpr uint8_t HOLD_TICKS = 24, WAVE_BLOCK = 56, FAST_BLOCK = 128;              // 24 ticks = about 5 s without us, refreshed every 1.5 s
constexpr uint8_t KEYS[] = {0, 1, 2, 3, 4, 5, 8, 9, 10, 11, 12}; constexpr int NKEYS = sizeof KEYS;   // which is which on the front: learn it on the web page
// What a button does. Order = the numbers saved in flash: only add at the end.
enum Act : uint8_t { NOTHING, PATCH_DN, PATCH_UP, PATCH_DN10, PATCH_UP10, PREVIEW, PANIC, REVERB, CHORUS, ROLAND, LIB_DN, LIB_UP, BANK_DN, BANK_UP, NAV_NEXT, NAV_PREV, NAV_OK, NAV_BACK, NAV_PART, NACT };
static const char* const ACT[NACT] = {"nothing", "built-in patch -", "built-in patch +", "built-in patch -10", "built-in patch +10", "preview note", "all notes off", "next reverb", "next chorus", "original button", "library patch -", "library patch +", "library bank -", "library bank +",
                                      "screen: next", "screen: previous", "screen: OK", "screen: back", "screen: part"};
constexpr int PATCHES = 255;                                      // the M-DC1's own list: 1-128 = CC0 80, 129-255 = CC0 81 (manual p.6)

static void (*onNav)(uint8_t action, bool down) = nullptr; static bool (*onKey)(uint8_t k, bool down) = nullptr;     // the screen (ui.h)
static bool on = true;                                            // we WANT the panel
static uint8_t version = 0, act[16] = {}, reverb = 0, chorus = 0; static uint16_t held = 0; static int patch = 1;
static uint32_t lastSeen = 0, lastHold = 0, lastAsk = 0, events = 0;
static uint8_t peekBuf[0x30], peekWant = 0; static bool peekOk = false;
static uint8_t* wOut = nullptr; static uint32_t wGot = 0, wWant = 0; static bool wBad = false;

static bool alive() { return version && millis() - lastSeen < 8000; }
static void raw(const uint8_t* b, uint32_t n) { midiio::send(b, n, false); }
static void poke(uint16_t a, uint8_t v) {
  uint8_t m[] = {0xF0, 0x7D, 0x03, (uint8_t)(a >> 12), (uint8_t)(a >> 8 & 15), (uint8_t)(a >> 4 & 15), (uint8_t)(a & 15), (uint8_t)(v >> 4), (uint8_t)(v & 15), 0xF7}; raw(m, sizeof m); }
static void ask(uint16_t a, uint8_t n) {
  uint8_t m[] = {0xF0, 0x7D, 0x02, (uint8_t)(a >> 12), (uint8_t)(a >> 8 & 15), (uint8_t)(a >> 4 & 15), (uint8_t)(a & 15), n, 0xF7}; peekWant = n; peekOk = false; raw(m, sizeof m); }
// Reads n (up to 48) bytes of the M-DC1's RAM. Waits up to 3 x 120 ms.
static bool peek(uint16_t a, uint8_t* out, uint8_t n) {
  if (!n || n > sizeof peekBuf) return false;
  for (int t = 0; t < 3; t++) { ask(a, n); for (uint32_t s = millis(); millis() - s < 120;) { midiio::poll(); if (peekOk) { memcpy(out, peekBuf, n); return true; } delay(1); } }
  return false;
}

// ---- things a button can do
static void cc(uint8_t c, uint8_t v) { uint8_t m[] = {(uint8_t)(0xB0 | lib::channel()), c, v}; midiio::send(m, 3); }
static void goPatch(int n) {
  patch = n < 1 ? PATCHES : n > PATCHES ? 1 : n;
  cc(0, patch > 128 ? 81 : 80); cc(32, 0); uint8_t m[] = {(uint8_t)(0xC0 | lib::channel()), (uint8_t)((patch - 1) & 127)}; midiio::send(m, 2);
}
static void setPerf(uint8_t offset, uint8_t v) {                  // one byte of the JV "performance common" block at 00 00 10 xx
  uint8_t body[] = {0, 0, 0x10, offset, v}, out[16]; midiio::send(out, jv::frame(0x10, 0x46, 0x12, body, sizeof body, out)); }
static void inject(uint8_t k, bool down) { static uint8_t v[2]; uint8_t c = k >> 3 & 1; if (down) v[c] |= 1 << (k & 7); else v[c] &= ~(1 << (k & 7)); poke(INJ + c, v[c]); }
static void doAct(uint8_t a, uint8_t k, bool down) {
  if (a >= NAV_NEXT) { if (onNav) onNav(a, down); return; }
  if (a == ROLAND) { inject(k, down); return; }
  if (a == PREVIEW) { static uint8_t ch = 0; if (down) ch = lib::channel(); uint8_t m[] = {(uint8_t)(0x90 | ch), 60, (uint8_t)(down ? 100 : 0)}; midiio::send(m, 3); return; }         // off on the channel it started on
  if (!down) return;
  switch (a) {
    case PATCH_DN: goPatch(patch - 1); break;      case PATCH_UP: goPatch(patch + 1); break;
    case PATCH_DN10: goPatch(patch - 10); break;   case PATCH_UP10: goPatch(patch + 10); break;
    case LIB_DN: lib::step(-1); break;             case LIB_UP: lib::step(1); break;
    case BANK_DN: lib::stepBank(-1); break;        case BANK_UP: lib::stepBank(1); break;
    case PANIC: cc(120, 0); cc(123, 0); break;
    case REVERB: reverb = (reverb + 1) & 7; setPerf(0x0D, reverb); break;                 // 0-5 rooms, 6 delay, 7 ping-pong
    case CHORUS: chorus = (chorus + 1) % 3; setPerf(0x11, chorus); break;
  }
}
static void press(uint8_t k, bool down) {
  if (k > 15) return;
  if (down) held |= 1 << k; else held &= ~(1 << k);
  events++; if (onKey && onKey(k, down)) return; doAct(act[k], k, down);
}

// ---- messages from the ROM. Runs inside midiio::poll(), so a button is only queued here and acted on in poll().
static uint8_t kq[16]; static uint8_t kh = 0, kt = 0;
static void rx(const uint8_t* b, uint32_t n) {
  lastSeen = millis();
  if (b[2] == 0x05 && n == 5) { kq[kh] = b[3]; kh = (kh + 1) & 15; }
  else if (b[2] == 0x02 && peekWant && n == 4u + 2 * peekWant) { for (int i = 0; i < peekWant; i++) peekBuf[i] = b[3 + 2 * i] << 4 | b[4 + 2 * i]; peekOk = true; }
  else if (b[2] == 0x07 && wOut) {
    uint32_t sum = 0; if (n == 70) for (int i = 4; i < 68; i++) sum += b[i];
    if (n != 70 || (sum & 127) != b[68] || b[3] != (wGot / WAVE_BLOCK & 127) || wGot + WAVE_BLOCK > wWant) { wBad = true; return; }
    for (int g = 0; g < 8; g++) for (int i = 0; i < 7; i++) wOut[wGot++] = b[5 + 8 * g + i] | (b[4 + 8 * g] >> i & 1) << 7;
  }
}
// Wave ROM bytes from the M-DC1, blocks x 56 of them (1-127). False = nothing came, or a block was damaged: just ask again.
static bool wave(uint32_t addr, uint8_t blocks, uint8_t* out) {
  if (!blocks || blocks > 127) return false;
  uint8_t m[] = {0xF0, 0x7D, 0x07, (uint8_t)(addr >> 20 & 15), (uint8_t)(addr >> 16 & 15), (uint8_t)(addr >> 12 & 15), (uint8_t)(addr >> 8 & 15), (uint8_t)(addr >> 4 & 15), (uint8_t)(addr & 15), blocks, 0xF7};
  wOut = out; wGot = 0; wWant = (uint32_t)blocks * WAVE_BLOCK; wBad = false; raw(m, sizeof m);
  uint32_t quiet = millis(), had = 0;
  while (wGot < wWant && !wBad && millis() - quiet < 400) { midiio::poll(); if (wGot != had) { had = wGot; quiet = millis(); } delay(1); }
  bool good = wGot == wWant; wOut = nullptr;
  if (!good) { m[9] = 0; raw(m, sizeof m); }                      // stop what is left
  return good;
}
// The same, ten times faster (ROM version 2 and up): blocks x 128 bytes, raw, at 312500 / (slow + 1) baud. The M-DC1 does nothing else meanwhile
// (4.3 ms a block) and goes back to MIDI speed by itself, so we always listen until it has gone quiet before we do the same.
static uint32_t fastBad = 0, fastOk = 0;
static bool fast(uint32_t addr, uint8_t blocks, uint8_t slow, uint8_t* out) {
  if (version < 2 || !blocks || blocks > 127 || slow > 15) return false;
  uint8_t m[] = {0xF0, 0x7D, 0x08, (uint8_t)(addr >> 20 & 15), (uint8_t)(addr >> 16 & 15), (uint8_t)(addr >> 12 & 15), (uint8_t)(addr >> 8 & 15), (uint8_t)(addr >> 4 & 15), (uint8_t)(addr & 15), blocks, slow, 0xF7};
  midiio::poll(); raw(m, sizeof m); midiio::M.updateBaudRate(312500 / (slow + 1));
  static uint8_t b[3 + FAST_BLOCK + 4]; uint32_t k = 0, got = 0, last = millis(); bool begun = false, bad = false;
  while (millis() - last < (begun ? 40u : 600u) && millis() - midiio::lastTx < 12000) {      // 600: it may first have to finish a message of its own
    if (!midiio::M.available()) { delay(1); continue; }
    while (midiio::M.available()) {
      uint8_t c = midiio::M.read(); last = millis(); midiio::nIn++;
      if (bad || got == blocks) continue;                         // just let the rest go by
      if (k == 0 && c != 0xA5) { if (begun) bad = true; continue; }      // before the first block there can be a leftover at the old speed
      if (k == 1 && c != 0x5A) { k = c == 0xA5; if (begun) bad = true; continue; }
      b[k++] = c;
      if (k < sizeof b) continue;
      uint16_t s1 = 0, s2 = 0; for (int i = 0; i < FAST_BLOCK; i++) { s1 += b[3 + i]; s2 += s1; }
      const uint8_t* t = b + 3 + FAST_BLOCK; k = 0; begun = true;
      if (b[2] != got || s1 != (t[0] << 8 | t[1]) || s2 != (t[2] << 8 | t[3])) { bad = true; continue; }
      memcpy(out + got++ * FAST_BLOCK, b + 3, FAST_BLOCK);
    }
  }
  midiio::M.updateBaudRate(31250); while (midiio::M.available()) midiio::M.read();
  midiio::insx = false; midiio::run = 0; midiio::lastTx = lastSeen = millis(); lastHold = 0;
  bool good = got == blocks && !bad; (good ? fastOk : fastBad)++; return good;
}
static void leds(const uint8_t v[5]) { for (int i = 0; i < 5; i++) poke(LEDBUF + 2 * i + 1, v[i]); poke(LEDON, 1); }

static void saveActs() { Preferences p; p.begin("panel", false); p.putBytes("act", act, 16); p.putBool("on", on); p.end(); }
static void setOn(bool v) { on = v; saveActs(); if (!v) { poke(HOLD, 0); held = 0; } lastHold = 0; }
static void begin() {
  Preferences p; p.begin("panel", true); p.getBytes("act", act, 16); on = p.getBool("on", true); p.end();
  for (uint8_t& a : act) if (a >= NACT) a = NOTHING;
  midiio::onBackend = rx;
}
static void poll() {
  uint32_t now = millis();
  while (kt != kh) { uint8_t e = kq[kt]; kt = (kt + 1) & 15; press(e & 0x3F, e & 0x40); }
  if (now - lastAsk > 2000) {                                     // is our ROM in there? version = the byte after the A5 mark
    lastAsk = now; uint8_t v[2]; if (peek(BASE + 0x0D, v, 2)) version = v[0] == 0xA5 ? v[1] : 0; }
  if (on && alive() && now - lastHold > 1500) { lastHold = now; poke(HOLD, HOLD_TICKS); }
}
}  // namespace panel
