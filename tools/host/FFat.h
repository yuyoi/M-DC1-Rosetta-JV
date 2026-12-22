#pragma once
#include <Arduino.h>
#include <filesystem>
#include <memory>
#include <vector>
struct File {
  std::shared_ptr<FILE> f; std::string nm; size_t z = 0; std::shared_ptr<std::vector<std::filesystem::path>> dir; size_t at = 0;
  operator bool() const { return f || dir; }
  const char* name() { return nm.c_str(); } size_t size() { return z; } void close() { f.reset(); dir.reset(); }
  size_t read(uint8_t* b, size_t n) { return fread(b, 1, n, f.get()); }
  size_t write(const uint8_t* b, size_t n) { if (host::diskLeft >= 0) { n = min<size_t>(n, host::diskLeft); host::diskLeft -= (long)n; } return fwrite(b, 1, n, f.get()); }
  File openNextFile();
};
struct FatShim {
  std::string P(const String& p) { return host::root + p.c_str(); }
  bool begin(bool = false) { return std::filesystem::exists(host::root + "/ok"); } void end() {}
  bool format() { std::error_code e; std::filesystem::remove_all(host::root + "/lib", e); fclose(fopen((host::root + "/ok").c_str(), "wb")); return true; }
  size_t freeBytes() { return 7000000; }
  bool exists(const String& p) { return std::filesystem::exists(P(p)); } bool mkdir(const String& p) { return std::filesystem::create_directory(P(p)); }
  bool remove(const String& p) { std::error_code e; return std::filesystem::remove(P(p), e); }
  bool rename(const String& a, const String& b) { if (exists(b)) return false; std::error_code e; std::filesystem::rename(P(a), P(b), e); return !e; }      // like FAT: never over an existing file
  File open(const String& p, const char* m = "r") {
    File r; r.nm = p; std::string q = P(p);
    if (std::filesystem::is_directory(q)) { r.dir = std::make_shared<std::vector<std::filesystem::path>>(); for (auto& e : std::filesystem::directory_iterator(q)) r.dir->push_back(e.path()); return r; }
    FILE* f = fopen(q.c_str(), *m == 'w' ? "wb" : "rb"); if (f) { r.f = std::shared_ptr<FILE>(f, fclose); if (*m != 'w') r.z = (size_t)std::filesystem::file_size(q); } return r;
  }
};
extern FatShim FFat;
inline File File::openNextFile() { if (!dir || at >= dir->size()) return File(); return FFat.open("/lib/" + (*dir)[at++].filename().string()); }
