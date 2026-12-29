// The bass line's clock and knob translation (firmware/mdc1_panel/tb.h) on the PC:  clang++ -std=c++20 -DTB_HOST -I firmware/mdc1_panel tools/test_tb.cpp -o test_tb.exe
// Prints checks, and with an argument writes the timed MIDI of one pattern as text ("microseconds hexbytes" per line) for fx_lab/emu_tb.py stream.
#include <cstdio>
#include <vector>
#include <string>
#include "tb.h"
using namespace tb;
static int bad = 0; static void ok(bool c, const char* what) { printf("%s  %s\n", c ? "ok  " : "FAIL", what); bad += !c; }
static std::string hex(const uint8_t* b, int n) { std::string s; char t[4]; for (int i = 0; i < n; i++) { snprintf(t, 4, "%02x", b[i]); s += t; } return s; }
int main(int argc, char** argv) {
  Pat p; ok(parse("bass 1300 1 4 36,80,0 36,80,1 48,127,0,90 r", p) && p.bpm10 == 1300 && p.ch == 1 && p.len == 4 && p.s[2].d == 90 && p.s[3].on == 0, "pattern is read");
  ok(!parse("bass 1300 8 1 36,80,0", p), "channel 9 and up is refused (8 parts)");
  ok(!parse("bass 1300 1 2 36,80,0", p), "a short pattern is refused");
  uint8_t m[40]; uint8_t d[1] = {60}; int n = dt1(1, 0x28, 0x4A, d, 1, m);
  ok(hex(m, n) == "f041104612000128" "4a3c" "51f7", ("cutoff DT1 for part 2: " + hex(m, n)).c_str());
  Out o; ok(knob(1, 74, 60, o) && knob(1, 71, 90, o) && o.n == 2 && hex(o.m[0].b, o.m[0].n) == "d13c" && hex(o.m[1].b, o.m[1].n) == "b1015a", "CUTOFF = channel pressure, RESONANCE = mod wheel (no DT1)");
  Out o2; ok(knob(1, 65, 127, o2) && o2.n == 0 && knob(1, 121, 0, o2) && o2.n == 0, "CC 65 and CC 121 are swallowed");
  Out o3; ok(!knob(1, 10, 64, o3) && !knob(1, 7, 100, o3), "pan and volume are not ours");
  Out o4; knob(0, 70, 127, o4); ok(hex(o4.m[0].b, o4.m[0].n) == "f041104612000028" "010e0b" "3ef7", ("WAVE square = wave 236: " + hex(o4.m[0].b, o4.m[0].n)).c_str());
  Out o5; knob(0, 12, 127, o5); knob(0, 75, 0, o5); ok(o5.m[0].b[9] == 86 && o5.m[1].b[9] == 4, "ENV MOD 127 -> 86, DECAY 0 -> 4");
  // every DT1 that arm() sends has a good checksum and only 7-bit bytes
  int sx = 0, wrong = 0, waits = 0, bytes = 0; arm(1, [&](const uint8_t* b, int k) { if (!b) { waits += k; return; } bytes += k; if (b[0] != 0xF0) return; sx++; int s = 0; for (int i = 5; i < k - 1; i++) { s += b[i]; wrong += b[i] > 127; } wrong += (s & 127) != 0 || b[k - 1] != 0xF7; });
  printf("     arm: %d DT1, %d bytes, %d ms waited\n", sx, bytes, waits); ok(sx >= 10 && !wrong, "arm() messages are well formed");
  // the clock: order and times for a slide and an accent with its own decay
  parse("bass 1200 1 4 36,80,1 48,100,0 r 43,127,0,30", p); Run r; int64_t grid = 0; std::vector<std::pair<int64_t, std::string>> ev;
  for (uint32_t k = 0; k < 8; k++) tick(r, p, k, grid, [](int64_t) { return true; }, [&](int64_t t, const Out& q) { for (int i = 0; i < q.n; i++) ev.push_back({t, hex(q.m[i].b, q.m[i].n)}); }, [](Out&) {});
  Out fin; stopped(r, fin); for (int i = 0; i < fin.n; i++) ev.push_back({grid, hex(fin.m[i].b, fin.m[i].n)});
  for (auto& e : ev) printf("     %8lld us  %s\n", (long long)e.first, e.second.c_str());
  ok(ev.size() >= 6 && ev[0].second == "912450" && ev[1].second == "913064" && ev[2].second == "812400" && ev[1].first == 125000 && ev[2].first == 125000, "slide: new note on, then the old one off, same moment");
  ok(ev[3].second == "813000" && ev[3].first == 125000 + 68750, "a note that is not held lets go 55% into its step");
  ok(ev[4].second.substr(0, 20) == "f04110461200012856" + std::string("0e") && ev[5].second == "912b7f", "accent decay DT1 comes before its note");
  int dts = 0; for (auto& e : ev) dts += e.second.substr(0, 2) == "f0";
  ok(ev[4].first == 250000 && dts == 2, "the decay DT1 goes right after the notes of the step before");
  { Pat q; parse("bass 1200 1 4 36,80,0,30 38,80,0,30 40,127,0,60 r", q); Run r2; int64_t g2 = 0; int n2 = 0;
    for (uint32_t k = 0; k < 8; k++) tick(r2, q, k, g2, [](int64_t) { return true; }, [&](int64_t, const Out& x) { for (int i = 0; i < x.n; i++) n2 += x.m[i].b[0] == 0xF0; }, [](Out&) {});
    ok(n2 == 5, "a step's decay is sent only when it differs from the last one (5 for 6 notes)"); }
  if (argc > 2) {                                                   // a longer run for the emulator: argv[1] = pattern line, argv[2] = file, argv[3] = bars
    Pat q; if (!parse(argv[1], q)) { printf("pattern not read\n"); return 2; }
    FILE* f = fopen(argv[2], "w"); Run rr; int64_t g = 0; int bars = argc > 3 ? atoi(argv[3]) : 2;
    knobs[q.ch] = Knobs(); knobs[q.ch].env = 90; knobs[q.ch].dec = 50; knobs[q.ch].res = 105; knobs[q.ch].cut = 30;       // the page's knobs before PLAY
    arm(q.ch, [&](const uint8_t* bb, int k) { if (!bb) { g += k * 1000LL; return; } fprintf(f, "%lld %s\n", (long long)g, hex(bb, k).c_str()); g += bb[0] == 0xF0 ? 29000 : 1000; });
    g += 200000;
    for (uint32_t k = 0; k < (uint32_t)(bars * 16); k++) tick(rr, q, k, g, [](int64_t) { return true; }, [&](int64_t t, const Out& x) { for (int i = 0; i < x.n; i++) fprintf(f, "%lld %s\n", (long long)t, hex(x.m[i].b, x.m[i].n).c_str()); }, [](Out&) {});
    Out e2; stopped(rr, e2); for (int i = 0; i < e2.n; i++) fprintf(f, "%lld %s\n", (long long)g, hex(e2.m[i].b, e2.m[i].n).c_str()); fclose(f);
  }
  printf(bad ? "\n%d FAILED\n" : "\nall passed\n", bad); return bad;
}
