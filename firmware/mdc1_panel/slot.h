// Half one of the one-byte wave ROM (docs/wiring_one_byte.png): listens on the select of the empty slot. When does the sound chip read it, how often, for how long?
// Nothing here drives a wire of the M-DC1. stand() makes one silent voice stay on one address, with code in the M-DC1's RAM (tools/ram_stand.py): gone after a power cycle.
#pragma once
#include "player.h"
#include "pulses.h"

namespace slot {
static const char* stand(uint8_t bank) {                           // bank = address / 100000h, 0 = stop
  if (!panel::alive()) return "The M-DC1 does not answer";
  const uint8_t where[2] = {bank, (uint8_t)(bank ? 27 : 0)};
  if (!player::put(player::STAND_AT, player::STAND, sizeof player::STAND) || !player::put(player::FRAME_AT, player::FRAME, sizeof player::FRAME) || !player::put(player::PAR + 4, where, 2)) return "The code did not arrive in one piece";
  for (int go = 0; go < 3; go++) {
    panel::poke(player::PAR + 6, 0); if (const char* why = player::kick()) return why;
    delay(60); uint8_t d; if (panel::peek(player::PAR + 6, &d, 1) && d == 0xD0) return nullptr;
  }
  return "It did not start";
}
// Pulses while the CPU reads n x 56 wave ROM bytes through the sound chip: tells which address belongs to this slot
static bool whileReading(uint32_t addr, uint8_t n, int& count) {
  static uint8_t b[32 * panel::WAVE_BLOCK]; if (!pulses::open(PIN_SLOT_SEL, false)) return false;
  pulses::clear(); bool ok = panel::wave(addr, n, b); count = pulses::count(); pulses::close(); return ok;
}
// "counted N in U us, starts high|low, cut 0|1" and then the time of every change in ns, one line
static String listen(int us, bool test) {
  static uint32_t t[pulses::MOST]; if (!pulses::open(test ? PIN_SLOT_TEST : PIN_SLOT_SEL, test)) return "no pulse counter";
  bool high = false; int c = 0, n = pulses::watch(t, us, high, c); pulses::close();
  String s = String("counted ") + c + " in " + us + " us, starts " + (high ? "high" : "low") + ", cut " + (n == pulses::MOST ? 1 : 0) + "\n"; s.reserve(s.length() + n * 9);
  for (int i = 0; i < n; i++) { s += t[i]; s += ' '; }
  return s;
}
}  // namespace slot
