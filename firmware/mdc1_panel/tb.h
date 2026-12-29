// The TB-style bass line (page /tb) on the JV side, and the door for MIDI from the phone pages (/tb, /space).
// The clock is the S2000 panel's (bass.h there): the steps run HERE, a phone's timers and its Wi-Fi wobble by tens of ms.
// From the page (socket text): "303" (a bass line page opened)
//   "bass BPM10 CH LEN  T1 .. TLEN"   T = "r" rest, "t0"/"t1" tie, "N,V,0"/"N,V,1" note N at velocity V; last digit 1 = still held
//     when the next step comes (a slide, or a tie follows). A 4th number "N,V,H,D" = DECAY D for that note (set just before it).
//   "bplay"   "bstop"
// To the bass line pages: "brun 1" / "brun 0", "bstep K" (steps since PLAY), "bassbad" (a pattern we could not read).
// From any page (socket binary, 2 or 3 bytes): one MIDI channel message. Notes, bends, pan and volume go to the M-DC1 as they are.
//
// What is different from the S2000: a JV has no cutoff controller, so the knobs become Roland DT1 messages to tone 1 of the part
// the page names (its "channel" 1-8 is the PART; the notes go out on the channel that part listens to, see chan[]):
//   CC 74 CUTOFF -> tone 4Ah      CC 71 RESONANCE -> 4Bh      CC 12 ENV MOD -> 53h (64 = none .. 86)      CC 75 DECAY -> 56h (4 .. 48)
//   CC 70 WAVE: 0-42 Synth Saw 1 (wave 233), 43-85 Roland's own TB-303 Bass sample (186), 86-127 Synth Square (236)
//   CC 5 slide time -> patch common 21h, 5 .. 37 (emulator: 25 = about 60 ms, 45 = about 170 ms, 79 = far too slow).   CC 65 and CC 121 are swallowed: a slide is two overlapping notes on a mono legato patch.
// Scaled from the emulator + chip model, 2026-12-26 (key 36, saw): cutoff 20/40/60/80/100 = 530/900/1420/2170/2460 Hz centre,
// env 80 = a sweep, 100 and up = held open then dropped (so the knob stops at 86); decay 15/30/45 = about 0.1/0.25/0.5 s.
// Not heard on the real unit yet.
// arm(): before the first PLAY on a channel the part gets Roland's preset 240 "TB-303 Bs 1" (CC0 81, PC 111) as a base, tone 1 alone,
// low-pass with a hard peak, a filter envelope that only decays, mono + legato + glide. It replaces what that part was playing
// (the part's working copy only: nothing saved in the unit is touched).
#pragma once
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <ctype.h>
#ifndef TB_HOST
#include "midiio.h"
#include "jv.h"
#include "jvpatch.h"
#include "library.h"
#ifdef ESP_PLATFORM
#include <esp_timer.h>
#endif
#endif

namespace tb {
struct Step { uint8_t on, n, v, h, d; };              // on: 0 rest, 1 note, 2 tie; d: decay before the note, 255 = none
struct Pat { uint16_t bpm10 = 1200; uint8_t ch = 0, len = 0; Step s[16]; };
struct Msg { uint8_t b[32]; uint8_t n; };
struct Out { Msg m[10]; int n = 0;
  void add(uint8_t a, uint8_t b, uint8_t c) { if (n < 10) { m[n].b[0] = a; m[n].b[1] = b; m[n].b[2] = c; m[n].n = 3; n++; } }
  void raw(const uint8_t* p, int k) { if (n < 10 && k <= 32) { memcpy(m[n].b, p, k); m[n].n = k; n++; } } };
struct Voice { int held = -1; };                       // the note the M-DC1 is holding now
struct Knobs { uint8_t cut = 40, res = 100, env = 64, dec = 40, wave = 0, glide = 79; };

static bool parse(const char* c, Pat& p) {            // "bass ..." -> p; false if anything is off
  char* e; c += 5;
  long b = strtol(c, &e, 10); if (e == c || b < 200 || b > 3000) return false; c = e;
  long ch = strtol(c, &e, 10); if (e == c || ch < 0 || ch > 7) return false; c = e;          // the M-DC1 has 8 parts
  long n = strtol(c, &e, 10); if (e == c || n < 1 || n > 16) return false; c = e;
  Pat q; q.bpm10 = b; q.ch = ch; q.len = n;
  for (int i = 0; i < n; i++) {
    while (*c == ' ') c++;
    Step& s = q.s[i];
    if (*c == 'r') { s = {0, 0, 0, 0, 255}; c++; }
    else if (*c == 't') { c++; if (*c != '0' && *c != '1') return false; s = {2, 0, 0, (uint8_t)(*c - '0'), 255}; c++; }
    else {
      long no = strtol(c, &e, 10); if (e == c || no < 0 || no > 127 || *e != ',') return false; c = e + 1;
      long v = strtol(c, &e, 10); if (e == c || v < 1 || v > 127 || *e != ',') return false; c = e + 1;
      if (*c != '0' && *c != '1') return false; s = {1, (uint8_t)no, (uint8_t)v, (uint8_t)(*c - '0'), 255}; c++;
      if (*c == ',') { c++; long d = strtol(c, &e, 10); if (e == c || d < 0 || d > 127) return false; s.d = d; c = e; }
    }
    if (*c && *c != ' ') return false;
  }
  while (*c == ' ') c++;
  if (*c) return false;
  p = q; return true;
}

// ---- Roland DT1 for the part's working patch: address 00 <part> <20 common | 28 tone 1 .. 2B tone 4> <offset>
static int dt1(uint8_t part, uint8_t block, uint8_t at, const uint8_t* v, int n, uint8_t* out) {
  int i = 0; out[i++] = 0xF0; out[i++] = 0x41; out[i++] = 0x10; out[i++] = 0x46; out[i++] = 0x12;
  uint8_t s = 0; const uint8_t a[4] = {0, part, block, at};
  for (int k = 0; k < 4; k++) { out[i++] = a[k]; s += a[k]; }
  for (int k = 0; k < n; k++) { out[i++] = v[k] & 127; s += v[k] & 127; }
  out[i++] = (128 - (s & 127)) & 127; out[i++] = 0xF7; return i;
}
static uint8_t decay(uint8_t v) { return 4 + v * 44 / 127; }
static uint8_t envmod(uint8_t v) { return 64 + v * 22 / 127; }
static uint8_t glide(uint8_t v) { return 5 + v * 32 / 127; }
static int waveOf(uint8_t v) { return v < 43 ? 233 : v < 86 ? 186 : 236; }
static Knobs knobs[8];

// A controller from the page: true = it was a knob of ours (o gets the DT1, or nothing for the swallowed ones)
static bool knob(uint8_t ch, uint8_t cc, uint8_t v, Out& o) {
  if (ch > 7) return false;
  Knobs& k = knobs[ch]; uint8_t m[32], d[2];
  switch (cc) {
    // CUTOFF and RESONANCE are NOT parameter messages: the unit stalls about 45 ms on every DT1 and a note that comes meanwhile waits
    // (emulator: note starts 35 ms after its byte instead of 7; real unit, cutoff jerked: gaps between notes 82 .. 379 ms instead of 115).
    // arm() routes channel pressure -> cutoff and the mod wheel -> resonance in the tone; those cost the unit nothing and move a sounding note.
    case 74: k.cut = v; d[0] = 0xD0 | ch; d[1] = v; o.raw(d, 2); return true;
    case 71: k.res = v; o.add(0xB0 | ch, 1, v); return true;
    case 12: k.env = v; d[0] = envmod(v); o.raw(m, dt1(ch, 0x28, 0x53, d, 1, m)); return true;
    case 75: k.dec = v; d[0] = decay(v); o.raw(m, dt1(ch, 0x28, 0x56, d, 1, m)); return true;
    case 70: { k.wave = v; int w = waveOf(v) - 1; d[0] = w >> 4; d[1] = w & 15; o.raw(m, dt1(ch, 0x28, 0x01, d, 2, m)); return true; }
    case 5: k.glide = v; d[0] = glide(v); o.raw(m, dt1(ch, 0x20, 0x21, d, 1, m)); return true;
    case 65: case 121: return true;
  }
  return false;
}

// The part becomes the bass line's sound. emit(bytes, n) sends one message.
template <class E> static void arm(uint8_t ch, E emit) {
  if (ch > 7) return;
  const Knobs& k = knobs[ch]; uint8_t m[40]; int w = waveOf(k.wave) - 1;
  const uint8_t pc[3][3] = {{(uint8_t)(0xB0 | ch), 0, 81}, {(uint8_t)(0xB0 | ch), 32, 0}, {(uint8_t)(0xC0 | ch), 111, 0}};
  emit(pc[0], 3); emit(pc[1], 3); emit(pc[2], 2); emit(nullptr, 300);                       // nullptr = wait that many ms (the preset loads)
  const uint8_t off[1] = {0}, on[1] = {1};
  for (uint8_t t = 0x29; t <= 0x2B; t++) emit(m, dt1(ch, t, 0x03, off, 1, m));
  const uint8_t wave[3] = {0, (uint8_t)(w >> 4), (uint8_t)(w & 15)};            emit(m, dt1(ch, 0x28, 0x00, wave, 3, m));
  emit(m, dt1(ch, 0x28, 0x03, on, 1, m));
  const uint8_t lfo[3] = {64, 64, 64};                                           emit(m, dt1(ch, 0x28, 0x2A, lfo, 3, m)); emit(m, dt1(ch, 0x28, 0x35, lfo, 3, m));
  const uint8_t penv[1] = {64};                                                  emit(m, dt1(ch, 0x28, 0x40, penv, 1, m));
  // 49 type LOW, 4A cutoff, 4B resonance, 4C peak HARD, 4D key follow, 4E velocity curve, 4F velocity -> filter, 50 51 52 times by velocity / key, 53 env depth,
  // 54 attack, 55 level 1, 56 decay, 57 level 2, 58 time 3, 59 sustain, 5A release, 5B level 4, 5C tone level
  // 0A.. mod wheel slot 1-4 (where, how much), 12.. pressure slot 1-4. where: 0 OFF, 2 CUT, 3 RES. Emulator, cutoff 0 + pressure by 112:
  // pressure 0/20/40/60/80/100/127 = centre 256/430/708/1022/1436/1971/2490 Hz; wheel by 127 = resonance 1:1 (wheel 60 = resonance 60).
  const uint8_t ctl[16] = {3, 127, 0, 64, 0, 64, 0, 64, 2, 112, 0, 64, 0, 64, 0, 64};
  emit(m, dt1(ch, 0x28, 0x0A, ctl, 16, m));
  const uint8_t filt[20] = {1, 0, 0, 1, 5, 0, 76, 7, 7, 7, envmod(k.env), 0, 127, decay(k.dec), 0, 0, 0, 20, 0, 127};   // cutoff, resonance 0: the two controllers carry them
  emit(m, dt1(ch, 0x28, 0x49, filt, 20, m));
  const uint8_t vel[1] = {80};                                                   emit(m, dt1(ch, 0x28, 0x65, vel, 1, m));
  // 69 attack, 6A level 1, 6B time 2, 6C level 2, 6D time 3, 6E sustain, 6F release, 70 dry, 71 reverb send, 72 chorus send
  const uint8_t amp[10] = {0, 127, 0, 127, 0, 127, 8, 127, 0, 0};                emit(m, dt1(ch, 0x28, 0x69, amp, 10, m));
  const uint8_t feel[1] = {0};                                                   emit(m, dt1(ch, 0x20, 0x17, feel, 1, m));
  // 1C keys MONO, 1D legato on, 1E glide on, 1F = 0: glide only between overlapping notes (emulator: 1 glides every note), 20 by time, 21 glide time
  const uint8_t mono[6] = {1, 1, 1, 0, 0, glide(k.glide)};                              emit(m, dt1(ch, 0x20, 0x1C, mono, 6, m));
  const uint8_t pr[2] = {(uint8_t)(0xD0 | ch), k.cut}, wh[3] = {(uint8_t)(0xB0 | ch), 1, k.res}; emit(pr, 2); emit(wh, 3);
}

// One step: what goes out now, and which note (if any) lets go 55% into the step (-1: none)
static int step(Voice& v, const Pat& p, int i, Out& o) {
  const Step& s = p.s[i]; uint8_t ch = p.ch;
  if (s.on == 2 && v.held >= 0) return s.h ? -1 : v.held;                   // a tie: nothing new, it rings on
  if (s.on != 1) { if (v.held >= 0) { o.add(0x80 | ch, v.held, 0); v.held = -1; } return -1; }
  int old = v.held;
  if (old != s.n) {                                                         // the same note again while held: nothing, it rings on
    v.held = s.n;
    o.add(0x90 | ch, s.n, s.v); if (old >= 0) o.add(0x80 | ch, old, 0);     // a slide: the new note first, then the old one lets go
  }
  return s.h ? -1 : s.n;
}
static void let(Voice& v, uint8_t ch, int n, Out& o) { if (v.held == n) { o.add(0x80 | ch, n, 0); v.held = -1; } }
static void rest(Voice& v, uint8_t ch, Out& o) { if (v.held >= 0) o.add(0x80 | ch, v.held, 0); v.held = -1; }

// The clock's steps, in microseconds. tick() = everything up to and including step k at `grid`, in time order:
// at(t) waits for time t (false = STOP came: give up, nothing of it happened), out(t, o) sends o. Then grid moves one 16th on.
struct Run { Voice v; int offN = -1; int64_t offT = 0; uint8_t ch = 0; bool played = false; int dec = -1; };   // dec: the step decay the unit has now
template <class A, class F, class Mo> static bool tick(Run& r, const Pat& p, uint32_t k, int64_t& grid, A at, F out, Mo more) {
  if (r.ch != p.ch && r.played) { if (!at(grid)) return false; Out o; rest(r.v, r.ch, o); r.offN = -1; out(grid, o); }   // a new MIDI channel: let go on the old one
  r.ch = p.ch;
  int64_t dur = 150000000LL / p.bpm10;                                   // one 16th
  if (r.offN >= 0 && r.offT < grid) { if (!at(r.offT)) return false; Out o; let(r.v, r.ch, r.offN, o); r.offN = -1; out(r.offT, o); }
  if (!at(grid)) return false;
  auto dec = [&](const Step& s, Out& x) {                                  // a step with its own decay (DEVILFISH: every note has one), sent only when it changes
    if (s.on == 1 && s.d >= 128) r.dec = -1;                               // CLASSIC: the DECAY knob rules again
    if (s.on != 1 || s.d >= 128 || s.d == r.dec) return false;
    uint8_t m[32], d[1] = {decay(s.d)}; x.raw(m, dt1(r.ch, 0x28, 0x56, d, 1, m)); r.dec = s.d; return true;
  };
  if (!r.played) { Out x; if (dec(p.s[k % p.len], x)) out(grid, x); }      // the very first step: before its note (that one note is late once)
  Out o; int n = step(r.v, p, k % p.len, o); r.played = true;
  if (n >= 0) { r.offN = n; r.offT = grid + dur * 55 / 100; }
  out(grid, o);
  // Parameter messages go right AFTER a step's notes, at most one a step, so the unit's 45 ms stall falls between the notes:
  // the NEXT step's decay if it changes, else one waiting knob (more(x) adds it).
  Out x; if (!dec(p.s[(k + 1) % p.len], x)) more(x);
  if (x.n) out(grid, x);
  grid += dur; return true;
}
static void stopped(Run& r, Out& o) { if (r.played) rest(r.v, r.ch, o); r.played = false; r.offN = -1; r.dec = -1; }

#ifndef TB_HOST                                        // the panel part: sending, the clock task and the socket
static Pat now, next;
static volatile bool fresh = false, run = false;
static volatile uint32_t steps = 0;
static bool known = false; static uint8_t armed = 0;   // armed: bit per channel
static uint32_t nNotes = 0, nKnobs = 0, nBad = 0;
static volatile int64_t lateMax = 0; static volatile uint32_t lateN = 0;   // since PLAY: the latest a note left the panel (us), and how many were over 3 ms late

// The pages name PARTS: the low 3 bits of a status byte = part 1-8, and "CH" in the riff line is the part. What goes out on the wire is the
// channel that part listens to (byte 16h of the part, asked once). On JSW's unit 2026-12-26: parts 1-8 listen on channels 4 2 3 4 5 6 7 10.
static uint8_t chan[8] = {0, 1, 2, 3, 4, 5, 6, 9}; static bool learned = false;
static void learn() {
  for (int p = 0; p < 8; p++) { uint8_t a[4] = {0, 0, (uint8_t)(0x18 + p), 0x15}, v[2]; if (lib::ask(a, 2, v) && v[1] < 16) chan[p] = v[1]; }
  learned = true;
}
static void wire(const uint8_t* b, int n) {
  if (b[0] >= 0xF0) { midiio::send(b, n, false); return; }
  uint8_t m[3] = {(uint8_t)((b[0] & 0xF0) | chan[b[0] & 7]), b[1], (uint8_t)(n > 2 ? b[2] : 0)}; midiio::send(m, n, false);
}
static void send(const Out& o) { for (int i = 0; i < o.n; i++) wire(o.m[i].b, o.m[i].n); }
// Knob moves from a page: CUTOFF and RESONANCE go at once (pressure / wheel, see knob()). ENV MOD, DECAY, WAVE and SLIDE are parameter
// messages: the newest value of each waits in a slot. While the clock runs IT sends one after each step's notes (tick's more());
// when it is stopped knobsOut() (from loop()) sends one every KNOB_MS.
static const uint32_t KNOB_MS = 60;
static const uint8_t KCC[6] = {74, 71, 12, 75, 70, 5};
static uint8_t pendV[8][6], pendM[8] = {0}, sentV[8][6]; static bool sentInit = false;
#ifdef ESP_PLATFORM
static portMUX_TYPE mux = portMUX_INITIALIZER_UNLOCKED;
#define TB_IN portENTER_CRITICAL(&mux)
#define TB_OUT portEXIT_CRITICAL(&mux)
#else
#define TB_IN
#define TB_OUT
#endif
static uint8_t knobNow(uint8_t part, int i) { const Knobs& k = knobs[part]; return i == 0 ? k.cut : i == 1 ? k.res : i == 2 ? k.env : i == 3 ? k.dec : i == 4 ? k.wave : k.glide; }
static bool later(uint8_t part, uint8_t cc, uint8_t v) {             // true = it was one of the six knobs
  if (!sentInit) { memset(sentV, 255, sizeof sentV); sentInit = true; }
  for (int i = 0; i < 6; i++) if (KCC[i] == cc) {
    Out o; knob(part, cc, v, o);                                     // the value counts at once (arm() uses it)
    if (i < 2) { if (sentV[part][i] != v) { send(o); sentV[part][i] = v; } return true; }
    TB_IN; if (sentV[part][i] == v) pendM[part] &= ~(1 << i); else { pendV[part][i] = v; pendM[part] |= 1 << i; } TB_OUT;
    return true;
  }
  return false;
}
static bool popKnob(Out& o) {                                        // one waiting parameter knob -> its message
  static uint8_t at = 0; int p = -1, i = 0; uint8_t v = 0;
  TB_IN;
  for (int n = 0; n < 48 && p < 0; n++) { at = (at + 1) % 48; if (pendM[at / 6] >> (at % 6) & 1) { p = at / 6; i = at % 6; v = pendV[p][i]; pendM[p] &= ~(1 << i); sentV[p][i] = v; } }
  TB_OUT;
  return p >= 0 && knob(p, KCC[i], v, o);
}
static void knobsOut() {
  static uint32_t last = 0; if (run || millis() - last < KNOB_MS) return;
  Out o; if (popKnob(o)) { send(o); last = millis(); }
}
static void armNow(uint8_t ch) {
  if (!learned) learn();
  if (!sentInit) { memset(sentV, 255, sizeof sentV); sentInit = true; }
  arm(ch, [](const uint8_t* b, int n) { if (!b) delay(n); else wire(b, n); });
  TB_IN; for (int i = 0; i < 6; i++) sentV[ch][i] = knobNow(ch, i); pendM[ch] = 0; TB_OUT;      // arm() sent all six
  armed |= 1 << ch;
}
// One channel message from a page
static void midi(const uint8_t* p, size_t n) {
  if (n < 2 || n > 3 || p[0] < 0x80 || p[0] >= 0xF0 || (p[1] & 0x80) || (n == 3 && (p[2] & 0x80))) { nBad++; return; }
  uint8_t kind = p[0] & 0xF0; if ((kind == 0xC0 || kind == 0xD0) != (n == 2)) { nBad++; return; }
  if ((p[0] & 15) > 7) { nBad++; return; }                           // the pages only know the 8 parts
  if (!learned) learn();
  if (kind == 0xB0) { if (later(p[0] & 15, p[1], p[2]) || p[1] == 65 || p[1] == 121) { nKnobs++; return; } }   // 65, 121: swallowed
  nNotes++; wire(p, n);
}

#ifdef ESP_PLATFORM
static TaskHandle_t task = nullptr;
static void waitUntil(int64_t t) {
  for (;;) {
    int64_t d = t - esp_timer_get_time();
    if (d <= 0 || !run) return;
    if (d > 2500) ulTaskNotifyTake(pdTRUE, pdMS_TO_TICKS(d / 1000 - 1)); else if (d > 50) esp_rom_delay_us(d - 20); else esp_rom_delay_us(d);
  }
}
static void clock(void*) {
  Run r;
  auto at = [](int64_t t) { waitUntil(t); return (bool)run; };
  auto out = [](int64_t t, const Out& o) {                                // how late did the notes leave? (their own bytes not counted)
    send(o); if (!o.n || o.m[0].b[0] >= 0xF0) return;
    int bytes = 0; for (int i = 0; i < o.n; i++) bytes += o.m[i].n;
    int64_t l = esp_timer_get_time() - t - bytes * 320; if (l > lateMax) lateMax = l; if (l > 3000) lateN++;
  };
  for (;;) {
    if (!run) { Out o; stopped(r, o); send(o); ulTaskNotifyTake(pdTRUE, portMAX_DELAY); continue; }
    uint32_t k = 0; int64_t grid = esp_timer_get_time() + 3000;
    while (run) {
      if (fresh) { portENTER_CRITICAL(&mux); now = next; fresh = false; portEXIT_CRITICAL(&mux); }
      if (!tick(r, now, k, grid, at, out, [](Out& x) { popKnob(x); })) break;
      steps = k + 1; k++;
    }
  }
}
static void take(const Pat& q) { portENTER_CRITICAL(&mux); next = q; fresh = true; portEXIT_CRITICAL(&mux); }
static void play(bool on) { if (on && !run) { steps = 0; lateMax = 0; lateN = 0; } run = on; if (task) xTaskNotifyGive(task); }
static void begin() { xTaskCreatePinnedToCore(clock, "tb", 4096, nullptr, 4, &task, 1); }
#else                                                  // on the PC (tools/esp_sim.py) there is no clock task: the pattern is taken, PLAY arms the part
static void take(const Pat& q) { next = q; fresh = true; }
static void play(bool on) { if (on && !run) steps = 0; run = on; }
static void begin() {}
#endif

template <class Ws> static bool socket(Ws& ws, uint8_t id, const uint8_t* p, size_t n) {   // true if it was ours
  if (n == 3 && !memcmp(p, "303", 3)) { ws.basses |= 1u << id; learn(); String r = run ? "brun 1" : "brun 0"; ws.sendTXT(id, r); return true; }
  if (n > 5 && !memcmp(p, "bass ", 5)) {
    String s; for (size_t i = 0; i < n; i++) s += (char)p[i];
    Pat q;
    if (parse(s.c_str(), q)) { if (run && !(armed >> q.ch & 1)) armNow(q.ch); take(q); known = true; }
    else { String e = "bassbad"; ws.sendTXT(id, e); }
    return true;
  }
  if (n == 5 && !memcmp(p, "bplay", 5)) {
    if (known) { if (!(armed >> next.ch & 1)) armNow(next.ch); play(true); }
    String r = known ? "brun 1" : "brun 0"; ws.tellBass(r); return true;
  }
  if (n == 5 && !memcmp(p, "bstop", 5)) { play(false); String r = "brun 0"; ws.tellBass(r); return true; }
  return false;
}
template <class Ws> static void poll(Ws& ws) {          // from loop(): tell the bass line pages where it is
  static uint32_t told = 0;
  knobsOut();
  if (steps != told && run) { told = steps; String s = "bstep " + String(told - 1); ws.tellBass(s); }
}
#endif
}  // namespace tb
