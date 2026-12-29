// g++ -std=c++17 tools/test_grain.cpp && ./a.out : the order tables of grain.h
#include "../firmware/mdc1_panel/grain.h"
#include <stdio.h>
#include <stdlib.h>
#include <set>
int main() { int bad = 0, n = 0; auto ok = [&](bool c, const char* t) { n++; if (!c) { bad++; printf("FAIL %s\n", t); } }; auto rnd = [](uint8_t k) { return (uint8_t)(rand() % k); };
  for (int cnt : {2, 7, 45, 48}) { uint16_t st[48], home[48], o[48]; for (int g = 0; g < cnt; g++) st[g] = 0xE900 + 84 * g; uint16_t end = 0xE900 + 84 * cnt + 2; for (int g = 0; g < cnt; g++) home[g] = g + 1 < cnt ? st[g + 1] : end; uint8_t m[16] = {'G', 'R', (uint8_t)cnt, 0, 0xE9, 0, (uint8_t)(end >> 8), (uint8_t)end, 0, 0, 0, 0, 0xE8, 0x80}; uint16_t sum = 0, s2[48]; for (int g = 0; g < cnt; g++) sum += home[g]; m[14] = sum >> 8; m[15] = sum;
    ok(grain::sane(m, home, s2) && !memcmp(st, s2, 2 * cnt), "a good table is taken, starts are right"); home[1] ^= 1; ok(!grain::sane(m, home, s2), "an odd pointer is refused"); home[1] ^= 1; m[15] ^= 1; ok(!grain::sane(m, home, s2), "a wrong sum is refused"); m[15] ^= 1;
    for (int md = 0; md < 4; md++) for (int len = 0; len < 25; len++) { grain::order(md, len, cnt, st, home, o, rnd); bool in = true; for (int g = 0; g < cnt; g++) { bool f = md == 0 && o[g] == end; for (int k = 0; k < cnt; k++) f |= o[g] == st[k]; in &= f; } ok(in, "every pointer is the start of a grain"); if (md == grain::MIX) { std::set<int> seen; int g = 0; for (int k = 0; k < cnt; k++) { seen.insert(g); g = (o[g] - 0xE900) / 84; } ok((int)seen.size() == cnt && g == 0, "MIX goes through every grain once, then round"); } }
    grain::order(grain::STUTTER, 2, cnt, st, home, o, rnd); ok(o[0] == st[1] && o[1] == st[0], "STUTTER 2: 0 1 0 1"); grain::order(grain::BACK, 2, cnt, st, home, o, rnd); ok(o[1] == st[0] && o[0] == st[cnt - 1], "BACK: 1 0 last"); }
  printf(bad ? "%d of %d FAILED\n" : "%d of %d checks passed\n", bad ? bad : n, n); return bad; }
