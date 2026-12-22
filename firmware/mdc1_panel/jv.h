// Roland SysEx framing (the JV family way): F0 41 <device> <model> <command> <address...> <data or size...> <checksum> F7.
// 11h = RQ1 (ask for data), 12h = DT1 (data). The checksum covers everything after the command and makes the sum a multiple of 128.
// The M-DC1 is model 46h with 4-byte addresses, device 10h (from its ROM, tools/test_jv.py): the JV-80 / JV-880 family.
#pragma once
#include <Arduino.h>

namespace jv {
static const uint8_t IDENTITY_REQUEST[] = {0xF0, 0x7E, 0x7F, 0x06, 0x01, 0xF7};   // any unit that knows the MIDI standard answers it

static uint8_t checksum(const uint8_t* p, uint32_t n) { uint32_t s = 0; for (uint32_t i = 0; i < n; i++) s += p[i]; return (128 - (s & 127)) & 127; }

static uint32_t frame(uint8_t dev, uint8_t model, uint8_t cmd, const uint8_t* body, uint32_t n, uint8_t* out) {
  uint32_t i = 0; out[i++] = 0xF0; out[i++] = 0x41; out[i++] = dev; out[i++] = model; out[i++] = cmd;
  memcpy(out + i, body, n); i += n; out[i++] = checksum(body, n); out[i++] = 0xF7; return i;
}
// RQ1: address and size are w bytes each (3 or 4).
static uint32_t rq1(uint8_t dev, uint8_t model, const uint8_t* addr, const uint8_t* size, int w, uint8_t* out) {
  uint8_t body[8]; memcpy(body, addr, w); memcpy(body + w, size, w); return frame(dev, model, 0x11, body, 2 * w, out);
}
// For a message we received: is it a DT1 with a good checksum? Gives the address width guess only if told w.
static bool dt1ok(const uint8_t* b, uint32_t n) {
  if (n < 9 || b[0] != 0xF0 || b[1] != 0x41 || b[4] != 0x12 || b[n - 1] != 0xF7) return false;
  uint32_t s = 0; for (uint32_t i = 5; i + 1 < n; i++) s += b[i]; return (s & 127) == 0;
}
// An Identity Reply is F0 7E dev 06 02 41 <family 2> <member 2> <revision 4> F7 for Roland.
static String describeIdentity(const uint8_t* b, uint32_t n) {
  if (n < 15 || b[0] != 0xF0 || b[1] != 0x7E || b[3] != 0x06 || b[4] != 0x02) return "";
  char t[96]; snprintf(t, sizeof t, "maker %02X, family %02X %02X, member %02X %02X, revision %02X %02X %02X %02X, device %02X",
                       b[5], b[6], b[7], b[8], b[9], b[10], b[11], b[12], b[13], b[2]);
  return t;
}
}  // namespace jv
