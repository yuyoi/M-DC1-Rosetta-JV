#pragma once
#include <Arduino.h>
struct Preferences {                                                // one small file per key, so it survives a "reboot"
  std::string ns; void begin(const char* n, bool) { ns = n; } void end() {}
  std::string P(const char* k) { return host::root + "/nvs_" + ns + "_" + k; }
  void put(const char* k, const std::string& v) { FILE* f = fopen(P(k).c_str(), "wb"); fwrite(v.data(), 1, v.size(), f); fclose(f); }
  bool get(const char* k, std::string& v) { FILE* f = fopen(P(k).c_str(), "rb"); if (!f) return false; char b[256]; size_t n = fread(b, 1, 256, f); fclose(f); v.assign(b, n); return true; }
  void putBytes(const char* k, const void* b, size_t n) { put(k, std::string((const char*)b, n)); } size_t getBytes(const char* k, void* b, size_t n) { std::string v; if (!get(k, v)) return 0; memcpy(b, v.data(), min(n, v.size())); return v.size(); }
  void putBool(const char* k, bool v) { put(k, v ? "1" : "0"); } bool getBool(const char* k, bool d) { std::string v; return get(k, v) ? v == "1" : d; }
  void putInt(const char* k, int v) { put(k, std::to_string(v)); } int getInt(const char* k, int d) { std::string v; return get(k, v) ? atoi(v.c_str()) : d; }
  void putString(const char* k, const String& v) { put(k, v); } String getString(const char* k, const char* d) { std::string v; return get(k, v) ? String(v) : String(d); }
};
