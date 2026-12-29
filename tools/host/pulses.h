// Stand-in for the pulse hardware: the test hands over the changes (ns) and the count.
#pragma once
#include <vector>
namespace pulses {
constexpr int MOST = 4096; inline std::vector<uint32_t> fake; inline int fakeCount = 0; inline bool fakeHigh = true, opened = false;
static bool open(int, bool) { return opened = true; } static void close() { opened = false; } static void clear() {} static int count() { return fakeCount; }
static int watch(uint32_t* t, int us, bool& high, int& c) { int n = 0; for (uint32_t e : fake) if (e < (uint32_t)us * 1000 && n < MOST) t[n++] = e; high = fakeHigh; c = fakeCount; return n; }
}
extern "C" __declspec(dllexport) void h_pulses(const uint32_t* t, int n, int count, int high) { pulses::fake.assign(t, t + n); pulses::fakeCount = count; pulses::fakeHigh = high; }
