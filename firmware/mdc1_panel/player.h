// Plays sound that is in no wave ROM: our code goes into the M-DC1's RAM (tools/ram_player.py, no ROM burn), then we stream samples at 312500 baud and it hands
// every byte to one voice. 31250 samples a second, 8 bit, mono, as long as it fits in our PSRAM. The M-DC1 does nothing else meanwhile and carries on afterwards.
#pragma once
#include "panel.h"
#include "player_code.h"

namespace player {
static uint8_t* buf = nullptr; static uint32_t len = 0, cap = 0; static bool full = false, ours = false;
static bool room(uint32_t n) {                                     // PSRAM only, grows in steps
  if (n <= cap) return true;
  uint32_t c = max(n, cap + 512 * 1024); uint8_t* b = (uint8_t*)heap_caps_malloc(c, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT); if (!b) return false;
  if (buf) { memcpy(b, buf, len); free(buf); } buf = b; cap = c; return true;
}
static void add(const uint8_t* b, uint32_t n) { if (full || !room(len + n)) { full = true; return; } memcpy(buf + len, b, n); len += n; }
// Only the bytes that are not there yet are sent (one byte = one message, 28 ms), then everything is read back.
static bool put(uint16_t at, const uint8_t* want, uint32_t n) {
  uint8_t b[48]; bool good = false;
  for (int t = 0; t < 3 && !good; t++) { good = true;
    for (uint32_t i = 0; i < n; i += 48) { uint8_t k = min<uint32_t>(48, n - i); if (!panel::peek(at + i, b, k)) return false;
      for (int j = 0; j < k; j++) if (b[j] != want[i + j]) { good = false; panel::poke(at + i + j, want[i + j]); } } }
  return good;
}
// A POKE with a pause before its last byte: every byte wakes the MIDI task for a moment, and a start that comes while it is awake is overwritten
static const char* kick() {
  uint8_t v[2]; if (!panel::peek(SP_AT, v, 2) || (v[0] << 8 | v[1]) != SP_ASLEEP) return "The M-DC1 is busy, or its firmware is another version";      // asleep at its usual place, or the made-up frame does not fit
  midiio::poll(); const uint8_t m[] = {0xF0, 0x7D, 0x03, SP_AT >> 12, SP_AT >> 8 & 15, SP_AT >> 4 & 15, SP_AT & 15, SP_OURS >> 4, SP_OURS & 15}, last = 0xF7;
  panel::raw(m, sizeof m); delay(5); midiio::M.write(&last, 1); midiio::M.flush(); midiio::nOut++; return nullptr;
}
// null = played. The first time after power-on it takes about 12 s to load the code.
static const char* play(uint32_t& took, uint8_t& errors) {
  took = errors = 0; uint8_t v[12];
  if (!panel::alive()) return "The M-DC1 does not answer";
  if (!put(CODE_AT, CODE, sizeof CODE) || !put(FRAME_AT, FRAME, sizeof FRAME)) return "The code did not arrive in one piece";
  bool there = false;
  for (int go = 0; go < 3 && !there; go++) {
    if (const char* why = kick()) return why;
    midiio::M.updateBaudRate(312500);
    for (uint32_t t = millis(); !there && millis() - t < 100;) { while (midiio::M.available()) if (midiio::M.read() == 0xA5) there = true; if (!there) delay(1); }
    if (!there) { delay(200); midiio::M.updateBaudRate(31250); while (midiio::M.available()) midiio::M.read(); midiio::insx = false; midiio::run = 0; midiio::lastTx = millis(); }
  }
  if (!there) return "The player did not start";
  delay(1); midiio::M.write(buf, len); midiio::M.flush();
  delay(60); midiio::M.updateBaudRate(31250); while (midiio::M.available()) midiio::M.read();
  midiio::insx = false; midiio::run = 0; midiio::lastTx = panel::lastSeen = millis(); panel::lastHold = 0;
  if (!panel::peek(PAR, v, 12) || v[6] != 0xD0) return "No report from the player";
  took = (uint32_t)v[8] << 24 | v[9] << 16 | v[10] << 8 | v[11]; errors = v[7]; return nullptr;
}
}  // namespace player
