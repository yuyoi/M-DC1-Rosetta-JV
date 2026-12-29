// The MIDI cable to the M-DC1: reads what it says, sends what we ask, and keeps the last messages for the web page.
// Active sensing and clock are counted but not logged. Messages we send go out one at a time with MIDI_GAP_MS between them.
#pragma once
#include <Arduino.h>
#include "config.h"

namespace midiio {
static HardwareSerial& M = Serial1;
static uint32_t stamp() { uint32_t t = millis(); return t ? t : 1; }      // a time that is never 0, for "0 = not running" timers
struct Entry { uint32_t ms; char dir; String hex; };           // dir: 'i' = from the M-DC1, 'o' = from us
constexpr int RING = 48, HEXMAX = 4096;                          // hex characters kept per entry
static Entry ring[RING]; static uint32_t seq = 0;               // seq = entries ever made, newest is ring[(seq - 1) % RING]
static uint8_t* sx = nullptr; static uint32_t sxn = 0, sxmax = 0; static bool insx = false;
static uint8_t run = 0, need = 0, have = 0, d[2];
static void (*onBackend)(const uint8_t* b, uint32_t n) = nullptr;   // SysEx with manufacturer ID 7D = our own code in the M-DC1, never logged
static bool grab = false; static String back;                 // /sx wants the 7D answers too: while grab is on they are also kept here, one hex line each
static void (*onSysex)(const uint8_t* b, uint32_t n) = nullptr;     // every other whole SysEx
static uint32_t nIn = 0, nOut = 0, nSense = 0, nOver = 0, nCut = 0, lastTx = 0;
static const char X[] = "0123456789abcdef";

static String hex(const uint8_t* b, uint32_t n) {
  String s; uint32_t k = min(n, (uint32_t)HEXMAX / 2); s.reserve(2 * k + 1);
  for (uint32_t i = 0; i < k; i++) { s += X[b[i] >> 4]; s += X[b[i] & 15]; }
  if (k < n) s += '+';                                          // cut short
  return s;
}
// "f0 7e 7f..." with or without spaces -> bytes. Returns the count, or -1 if a character isn't hex or the room is too small.
static int unhex(const String& h, uint8_t* out, uint32_t room) {
  uint32_t n = 0; int hi = -1;
  for (unsigned i = 0; i < h.length(); i++) {
    char c = h[i]; int v;
    if (c >= '0' && c <= '9') v = c - '0'; else if (c >= 'a' && c <= 'f') v = c - 'a' + 10; else if (c >= 'A' && c <= 'F') v = c - 'A' + 10;
    else if (c == ' ' || c == '\n' || c == '\r' || c == '\t') continue; else return -1;
    if (hi < 0) hi = v; else { if (n >= room) return -1; out[n++] = hi << 4 | v; hi = -1; }
  }
  return hi < 0 ? (int)n : -1;
}
static const char* checkSx(const uint8_t* b, uint32_t n) {       // null = fine
  if (n < 4 || b[0] != 0xF0 || b[n - 1] != 0xF7) return "A SysEx message starts with F0 and ends with F7";
  for (uint32_t i = 1; i + 1 < n; i++) if (b[i] & 0x80) return "A byte inside is above 7F";
  return nullptr;
}

static void note(char dir, const uint8_t* b, uint32_t n) {
  Entry& e = ring[seq % RING]; e.ms = millis(); e.dir = dir; e.hex = hex(b, n); seq++;
}

static void begin() {
  sxmax = 8192; sx = (uint8_t*)heap_caps_malloc(sxmax, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
  if (!sx) { sxmax = 2048; sx = (uint8_t*)malloc(sxmax); }
  M.setRxBufferSize(8192);                                      // the fast wave reader brings 31 KB a second
  M.begin(31250, SERIAL_8N1, PIN_MIDI_RX, PIN_MIDI_TX);
  if (MIDI_TX_INVERT && !M.setTxInvert(true)) Serial.println("midi: could not flip the output");
}

static void poll() {
  while (M.available()) {
    uint8_t c = M.read(); nIn++;
    if (c >= 0xF8) { if (c == 0xFE) nSense++; continue; }       // real-time bytes can sit inside anything: ignored
    if (c & 0x80) {
      if (insx) {
        if (c == 0xF7) { if (sxn < sxmax) sx[sxn++] = c; if (onBackend && sxn > 3 && sx[1] == 0x7D) { if (grab && back.length() < 20000) { back += hex(sx, sxn); back += '\n'; } onBackend(sx, sxn); } else { note('i', sx, sxn); if (onSysex) onSysex(sx, sxn); } } else nCut++;      // another status byte cuts a SysEx short
        insx = false;
      }
      if (c == 0xF0) { insx = true; sxn = 0; sx[sxn++] = c; run = 0; }
      else if (c >= 0xF1) { run = 0; }                           // other system messages: not used
      else { run = c; need = (c >= 0xC0 && c < 0xE0) ? 1 : 2; have = 0; }
      continue;
    }
    if (insx) { if (sxn < sxmax) sx[sxn++] = c; else nOver++; continue; }
    if (!run) continue;
    d[have++] = c;
    if (have == need) { uint8_t m[3] = {run, d[0], d[1]}; note('i', m, need + 1); have = 0; }
  }
}

// The quiet time is only kept between two SysEx messages (those are what the JV family drops): notes and controllers go at once,
// so the bass line's clock (tb.h, its own task) is not held up. One sender at a time.
#ifdef ESP_PLATFORM
static SemaphoreHandle_t txLock = nullptr;
static void lock() { if (!txLock) txLock = xSemaphoreCreateMutex(); xSemaphoreTake(txLock, portMAX_DELAY); }
static void unlock() { xSemaphoreGive(txLock); }
#else
static void lock() {} static void unlock() {}
#endif
// A SysEx waits for its quiet time (since the END of the last SysEx, whatever went in between) with the line FREE: a note is never held
// back by a waiting SysEx, only by one that is on the wire (12 bytes = 4 ms). Found 2026-12-26: the wait used to sit inside the lock, and
// the bass line stumbled whenever a knob moved.
// Two of OUR backend messages (F0 7D) in a row need no quiet time: the backend takes them back to back (boot.h and grain.h send them glued together).
static uint32_t lastSxTx = 0; static bool anySx = false, lastOurs = false;
static bool send(const uint8_t* b, uint32_t n, bool log = true) {
  if (!n) return false;
  bool sx = b[0] == 0xF0, ours = sx && n > 1 && b[1] == 0x7D;
  for (;;) {
    lock();
    if (!sx || !anySx || (ours && lastOurs) || millis() - lastSxTx >= MIDI_GAP_MS) break;
    unlock(); delay(1);
  }
  M.write(b, n); M.flush(); lastTx = millis(); if (sx) { lastSxTx = lastTx; anySx = true; lastOurs = ours; } nOut += n;
  unlock();
  if (log) note('o', b, n);
  return true;
}
}  // namespace midiio
