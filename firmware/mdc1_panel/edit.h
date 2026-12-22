// Sound editing: the patch the part plays now, its pages of settings, and one message to the M-DC1 per change.
// Which byte is what = the JV-880 layout (order from the open source editor Edisyn); every range agrees with the table in the M-DC1's own ROM.
// The values live in the M-DC1, nothing is stored until the sound is saved to the library.
#pragma once
#include "library.h"
#include "panel.h"

namespace edit {
enum Kind : uint8_t { NUM, SIGN, ONOFF, PAN, DELAY, WAVE, TEXT };      // PAN, DELAY and WAVE that sit in a tone are two bytes, 4 bits each
struct Param { const char* name; uint8_t at; Kind kind; const char* words; };
enum Where : uint8_t { TONE, PATCH, EFFECTS };                     // EFFECTS = one setting for the whole unit (performance mode)
enum Graph : uint8_t { NONE, FILTER, FILTER_ENV, VOLUME_ENV, PITCH_ENV };
struct Page { const char* title; Where where; Graph graph; uint8_t n; const Param* p; };
constexpr uint8_t NAME_AT = 0;                                    // the row that opens the name editor

static const char WAVES[] = "TRIANGLE|SINE|SAW|SQUARE|RANDOM 1|RANDOM 2";
static const Param MIX[] = {{"ON", 0x03, ONOFF}, {"LEVEL", 0x5C, NUM}, {"PAN", 0x5E, PAN}, {"WAVE", 0x01, WAVE}, {"DRY", 0x70, NUM}, {"REVERB SEND", 0x71, NUM}, {"CHORUS SEND", 0x72, NUM}, {"START DELAY", 0x62, DELAY}};
static const Param PITCH[] = {{"COARSE", 0x38, SIGN}, {"FINE", 0x39, SIGN}, {"ENV", 0x40, SIGN}, {"TIME 1", 0x41, NUM}, {"PITCH 1", 0x42, SIGN}, {"TIME 2", 0x43, NUM}, {"PITCH 2", 0x44, SIGN}, {"TIME 3", 0x45, NUM}, {"PITCH 3", 0x46, SIGN}, {"RELEASE", 0x47, NUM}, {"PITCH 4", 0x48, SIGN}};
static const Param FILT[] = {{"CUTOFF", 0x4A, NUM}, {"RESONANCE", 0x4B, NUM}, {"TYPE", 0x49, TEXT, "OFF|LOW|HIGH"}, {"PEAK", 0x4C, TEXT, "SOFT|HARD"}, {"ENV", 0x53, SIGN}, {"VELOCITY", 0x4F, SIGN}};
static const Param FENV[] = {{"ATTACK", 0x54, NUM}, {"LEVEL 1", 0x55, NUM}, {"TIME 2", 0x56, NUM}, {"LEVEL 2", 0x57, NUM}, {"TIME 3", 0x58, NUM}, {"SUSTAIN", 0x59, NUM}, {"RELEASE", 0x5A, NUM}, {"LEVEL 4", 0x5B, NUM}};
static const Param VENV[] = {{"ATTACK", 0x69, NUM}, {"LEVEL 1", 0x6A, NUM}, {"TIME 2", 0x6B, NUM}, {"LEVEL 2", 0x6C, NUM}, {"TIME 3", 0x6D, NUM}, {"SUSTAIN", 0x6E, NUM}, {"RELEASE", 0x6F, NUM}, {"VELOCITY", 0x65, SIGN}};
static const Param LFO1[] = {{"SHAPE", 0x22, TEXT, WAVES}, {"RATE", 0x25, NUM}, {"TO PITCH", 0x2A, SIGN}, {"TO FILTER", 0x2B, SIGN}, {"TO VOLUME", 0x2C, SIGN}, {"DELAY", 0x26, DELAY}, {"FADE", 0x29, NUM}, {"START AT NOTE", 0x24, ONOFF}};
static const Param LFO2[] = {{"SHAPE", 0x2D, TEXT, WAVES}, {"RATE", 0x30, NUM}, {"TO PITCH", 0x35, SIGN}, {"TO FILTER", 0x36, SIGN}, {"TO VOLUME", 0x37, SIGN}, {"DELAY", 0x31, DELAY}, {"FADE", 0x34, NUM}, {"START AT NOTE", 0x2F, ONOFF}};
static const Param WHOLE[] = {{"NAME", NAME_AT, TEXT}, {"LEVEL", 0x18, NUM}, {"PAN", 0x19, PAN}, {"KEYS", 0x1C, TEXT, "POLY|MONO"}, {"LEGATO", 0x1D, ONOFF}, {"GLIDE", 0x1E, ONOFF}, {"GLIDE TIME", 0x21, NUM}, {"ANALOG FEEL", 0x17, NUM}, {"BEND UP", 0x1B, NUM}, {"BEND DOWN", 0x1A, SIGN}};
static const Param FX[] = {{"REVERB", 0x0D, TEXT, "ROOM 1|ROOM 2|STAGE 1|STAGE 2|HALL 1|HALL 2|DELAY|PAN-DELAY"}, {"REVERB LEVEL", 0x0E, NUM}, {"REVERB TIME", 0x0F, NUM}, {"DELAY FEEDBACK", 0x10, NUM},
                           {"CHORUS", 0x11, TEXT, "CHORUS 1|CHORUS 2|CHORUS 3"}, {"CHORUS LEVEL", 0x12, NUM}, {"CHORUS DEPTH", 0x13, NUM}, {"CHORUS RATE", 0x14, NUM}, {"CHORUS FEEDBACK", 0x15, NUM}, {"CHORUS GOES TO", 0x16, TEXT, "OUTPUT|REVERB"}};
#define PG(t, w, g, a) {t, w, g, sizeof a / sizeof *a, a}
static const Page PAGES[] = {PG("FILTER", TONE, FILTER, FILT), PG("FILTER ENV", TONE, FILTER_ENV, FENV), PG("VOLUME ENV", TONE, VOLUME_ENV, VENV), PG("TONE MIX", TONE, NONE, MIX), PG("PITCH", TONE, PITCH_ENV, PITCH),
                             PG("LFO 1", TONE, NONE, LFO1), PG("LFO 2", TONE, NONE, LFO2), PG("WHOLE SOUND", PATCH, NONE, WHOLE), PG("EFFECTS", EFFECTS, NONE, FX)};
constexpr int NPAGES = sizeof PAGES / sizeof *PAGES, FX_PAGE = NPAGES - 1, FX_FIRST = 0x0D, FX_LAST = 0x16;      // the last page has its own line in the menu
static const uint8_t FX_TOP[] = {7, 127, 127, 127, 2, 127, 127, 127, 127, 1};                                    // highest values, from the same table (performance, number A6h up)

static lib::Patch now; static uint8_t fx[0x20]; static int havePart = -1; static uint32_t haveLoad = 0; static bool haveFx = false, touched = false;
static int tone = 0;                                              // 0 = all tones that are on, 1-4 = one

static uint32_t savesThen = 0;
static bool fresh() { return havePart == lib::part && haveLoad == lib::loads; }
static bool changed() { return touched && fresh() && savesThen == lib::saves; }                     // something here is not saved yet
static bool read() {                                              // what the part plays now, from the unit
  if (fresh()) return true;
  touched = false;
  havePart = -1; if (!lib::fromUnit(now)) return false; havePart = lib::part; haveLoad = lib::loads; return true;
}
static bool readFx() { const uint8_t a[4] = {0, 0, 0x10, FX_FIRST}; haveFx = lib::ask(a, FX_LAST - FX_FIRST + 1, fx + FX_FIRST); return haveFx; }
static bool two(const Page& g, const Param& p) { return g.where == TONE && (p.kind == PAN || p.kind == DELAY || p.kind == WAVE); }
static int base(int t) { return jvpatch::offset(t); }
static bool isOn(int t) { return now.d[base(t) + 0x03]; }
static int lead() { if (tone) return tone; for (int t = 1; t <= 4; t++) if (isOn(t)) return t; return 1; }                   // the tone the screen shows when all are meant
static bool meant(int t, const Param& p) { return tone ? t == tone : isOn(t) || p.at == 0x03; }
static int get(const Page& g, const Param& p, int t) {
  if (g.where == EFFECTS) return fx[p.at];
  const uint8_t* d = now.d + (g.where == TONE ? base(t) : 0) + p.at; return two(g, p) ? d[0] << 4 | d[1] : d[0];
}
static void range(const Page& g, const Param& p, int& lo, int& hi) {
  if (g.where == EFFECTS) { lo = 0; hi = FX_TOP[p.at - FX_FIRST]; return; }
  const uint8_t* l = (g.where == TONE ? patchdef::TONE : patchdef::COMMON)[p.at]; lo = l[1]; hi = l[2]; if (two(g, p)) { lo = 0; hi = hi == 8 ? 128 : 255; }
}
static void put(const Page& g, const Param& p, int t, int v) {
  if (g.where == EFFECTS) { fx[p.at] = v; panel::setPerf(p.at, v); return; }
  int o = (g.where == TONE ? base(t) : 0) + p.at, n = two(g, p) ? 2 : 1; if (n == 2) { now.d[o] = v >> 4; now.d[o + 1] = v & 15; } else now.d[o] = v;
  uint8_t body[6] = {0, (uint8_t)havePart, (uint8_t)(g.where == TONE ? 0x27 + t : 0x20), p.at, now.d[o], now.d[o + 1]}, m[16]; midiio::send(m, jv::frame(jvpatch::DEVICE, jvpatch::MODEL, 0x12, body, 4 + n, m)); touched = true; savesThen = lib::saves;
}
static void turn(const Page& g, const Param& p, int d) {          // numbers move together and keep their distance, words and switches become the same
  int lo, hi; range(g, p, lo, hi); if (hi - lo < 16) d = d > 0 ? 1 : -1; int v0 = constrain(get(g, p, lead()) + d, lo, hi);
  if (g.where != TONE) { if (v0 != get(g, p, 0)) put(g, p, 0, v0); return; }
  bool same = p.kind == ONOFF || p.kind == TEXT || p.kind == WAVE; bool to[5]; for (int t = 1; t <= 4; t++) to[t] = meant(t, p);
  for (int t = 1; t <= 4; t++) if (to[t]) { int was = get(g, p, t), v = same ? v0 : constrain(was + d, lo, hi); if (v != was) put(g, p, t, v); }
}
static String word(const char* w, int i) { while (i-- && *w) { while (*w && *w != '|') w++; if (*w) w++; } String s; while (*w && *w != '|') s += String(*w++); return s; }
static String shown(const Page& g, const Param& p, int v) {
  switch (p.kind) {
    case SIGN: v -= 64; return (v > 0 ? "+" : "") + String(v);
    case ONOFF: return v ? "ON" : "OFF";
    case PAN: return v == 128 ? String("RANDOM") : v == 64 ? String("CENTER") : v < 64 ? "L" + String(64 - v) : "R" + String(v - 64);
    case DELAY: return v == 128 ? String("KEY OFF") : String(v);
    case WAVE: return String(v + 1);
    case TEXT: return word(p.words, v);
    default: return String(v);
  }
}
static String value(const Page& g, const Param& p) {              // tones that differ: lowest..highest, or MIXED
  if (g.where == PATCH && p.at == NAME_AT) return jvpatch::name(now);
  if (g.where != TONE || tone) return shown(g, p, get(g, p, tone));
  int a = 999, b = -1; for (int t = 1; t <= 4; t++) if (meant(t, p)) { int v = get(g, p, t); a = min(a, v); b = max(b, v); }
  if (b < 0) return "--"; if (a == b) return shown(g, p, a); return p.kind == NUM || p.kind == SIGN ? shown(g, p, a) + ".." + shown(g, p, b) : String("MIXED");
}
static void nameTo(const char* c) {                               // 12 letters
  memcpy(now.d, c, jvpatch::NAME); uint8_t body[4 + jvpatch::NAME] = {0, (uint8_t)havePart, 0x20, 0}, m[24]; memcpy(body + 4, c, jvpatch::NAME); midiio::send(m, jv::frame(jvpatch::DEVICE, jvpatch::MODEL, 0x12, body, sizeof body, m)); touched = true; savesThen = lib::saves;
}
}  // namespace edit
