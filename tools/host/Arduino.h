// Just enough Arduino to run the ESP code on the PC (tools/esp_sim.py). Time only moves when the code waits; the emulated M-DC1 runs in that time.
#pragma once
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cctype>
#include <string>
#include <deque>
#include <algorithm>
using std::min; using std::max;
#define PROGMEM
#define FPSTR(p) String(p)
#define constrain(x, a, b) ((x) < (a) ? (a) : (x) > (b) ? (b) : (x))
struct String : std::string {
  using B = std::string; String() {} String(const char* s) : B(s ? s : "") {} String(const B& s) : B(s) {} explicit String(char c) : B(1, c) {}
  String(int v) : B(std::to_string(v)) {} String(unsigned v) : B(std::to_string(v)) {} String(long v) : B(std::to_string(v)) {} String(unsigned long v) : B(std::to_string(v)) {} String(unsigned long long v) : B(std::to_string(v)) {}
  String(unsigned v, int base) : String((long)v, base) {}
  String(long v, int base) { char t[24]; snprintf(t, 24, base == 16 ? "%lx" : "%ld", v); assign(t); } String(double v, int d = 2) { char t[32]; snprintf(t, 32, "%.*f", d, v); assign(t); }
  void replace(const String& a, const String& b) { for (size_t p = 0; (p = find(a, p)) != npos; p += b.size()) B::replace(p, a.size(), b); }
  unsigned length() const { return (unsigned)size(); } int toInt() const { return atoi(c_str()); }
  String substring(int a) const { return substr(min<size_t>(a, size())); } String substring(int a, int b) const { return substr(min<size_t>(a, size()), b > a ? b - a : 0); }
  int indexOf(char c) const { size_t p = find(c); return p == npos ? -1 : (int)p; } int lastIndexOf(char c) const { size_t p = rfind(c); return p == npos ? -1 : (int)p; }
  bool startsWith(const String& s) const { return !compare(0, s.size(), s); } bool endsWith(const String& s) const { return size() >= s.size() && !compare(size() - s.size(), s.size(), s); }
  void toLowerCase() { for (char& c : *this) c = (char)tolower((unsigned char)c); } bool equalsIgnoreCase(const String& o) const { String a = *this, b = o; a.toLowerCase(); b.toLowerCase(); return a == b; }
  void trim() { size_t a = 0, b = size(); while (a < b && isspace((unsigned char)(*this)[a])) a++; while (b > a && isspace((unsigned char)(*this)[b - 1])) b--; *this = substr(a, b - a); }
  template <class T> String& operator+=(const T& v) { append(String(v)); return *this; }
};
template <class T> String operator+(const String& a, const T& b) { String r = a; r += b; return r; }
inline String operator+(const char* a, const String& b) { return String(a) + b; }
extern "C" __declspec(dllexport) uint32_t h_ms, h_baud;
namespace host {
extern std::deque<uint8_t> rx; void wait(uint32_t n); void tx(const uint8_t* b, size_t n);
extern std::string root; extern long diskLeft;                    // diskLeft >= 0: the disk stops taking bytes after that many
}
inline uint32_t millis() { return h_ms; }
inline void delay(uint32_t n) { host::wait(n); }
inline void delayMicroseconds(uint32_t) {} typedef int gpio_num_t; inline int gpio_get_level(gpio_num_t) { return 1; }
constexpr int HEX = 16, SERIAL_8N1 = 0, MALLOC_CAP_SPIRAM = 0, MALLOC_CAP_8BIT = 0;
inline void* heap_caps_malloc(size_t n, int) { return malloc(n); }
struct HardwareSerial {
  void setRxBufferSize(int) {} void begin(...) {} void flush() {} void updateBaudRate(uint32_t b) { h_baud = b; } bool setTxInvert(bool) { return true; }
  int available() { return (int)host::rx.size(); } int read() { int c = host::rx.front(); host::rx.pop_front(); return c; }
  void write(const uint8_t* b, size_t n) { host::tx(b, n); }
  template <class... A> void printf(const char* f, A... a) { ::printf(f, a...); fflush(stdout); } void println(const String& s) { ::printf("%s\n", s.c_str()); }
};
extern HardwareSerial Serial, Serial1;
struct ESPClass { uint32_t getFreeHeap() { return 200000; } }; extern ESPClass ESP;
