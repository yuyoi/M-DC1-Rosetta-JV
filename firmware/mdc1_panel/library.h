// The patch library on the ESP's own disk (8 MB, about 15000 patches). The M-DC1 has no patch memory, so this is it.
// A bank = one file /lib/<name>.jvb: 16 bytes of header + up to 128 patches of 512 bytes, each with its own checksum.
// Loading writes a patch into one part (1-7) of the M-DC1; saving reads that part back. A bank is always written to a new file first,
// so pulling the power mid-save leaves the old bank or the new one, never half of one.
#pragma once
#include <Arduino.h>
#include <FFat.h>
#include <Preferences.h>
#include <esp_partition.h>
#include <vector>
#include <algorithm>
#include "midiio.h"
#include "jvpatch.h"

namespace lib {
using jvpatch::Patch;
constexpr int PER_BANK = 128, NAME_MAX_LEN = 24;
static const char DIR[] = "/lib", MAGIC[] = "RJVB";
static Patch *cur = nullptr, *inbox = nullptr;                    // the open bank, and the one an import fills
static String openName; static int count = 0;                     // what is in cur
static String bank; static int slot = -1, part = 0;               // the patch last loaded or saved, and the part we work on (0-6)
static bool disk = false; static String why;                      // why = the last thing that went wrong, in words
static uint32_t dirtyAt = 0, loads = 0, saves = 0, rev = 1;                            // rev goes up when a bank changes, so an open page knows to read the list again
static bool fail(const String& s) { why = s; return false; }
static String path(const String& n, const char* ext = ".jvb") { return String(DIR) + "/" + n + ext; }

static String clean(String s) {                                   // letters, digits, space - _ : a name every disk takes
  String o; for (unsigned i = 0; i < s.length() && (int)o.length() < NAME_MAX_LEN; i++) { char c = s[i]; if (isalnum((unsigned char)c) || c == ' ' || c == '-' || c == '_') o += c; }
  o.trim(); return o;
}
static int sizeToCount(size_t z) { return z >= 16 && (z - 16) % sizeof(Patch) == 0 && (z - 16) / sizeof(Patch) <= PER_BANK ? (z - 16) / sizeof(Patch) : -1; }
struct Info { String name; int n; };
static std::vector<Info> banks() {
  std::vector<Info> v; if (!disk) return v;
  File d = FFat.open(DIR); if (!d) return v;
  for (File f = d.openNextFile(); f; f = d.openNextFile()) { String n = f.name(); n = n.substring(n.lastIndexOf('/') + 1); if (n.endsWith(".jvb")) v.push_back({n.substring(0, n.length() - 4), sizeToCount(f.size())}); }
  std::sort(v.begin(), v.end(), [](const Info& a, const Info& b) { String x = a.name, y = b.name; x.toLowerCase(); y.toLowerCase(); return x < y; });
  return v;
}
static bool have(const String& n) { return n.length() && FFat.exists(path(n)); }
static String freeName(const String& want) { String b = clean(want); if (!b.length()) b = "Bank"; String n = b; for (int i = 2; have(n); i++) { String t = String(" ") + i; n = b.substring(0, NAME_MAX_LEN - t.length()) + t; } return n; }

static bool write(const String& n, const Patch* p, int k) {
  if (!disk) return fail("No disk"); rev++;
  size_t want = 16 + k * sizeof(Patch); if (FFat.freeBytes() < want + 8192) return fail("The disk is full");
  uint8_t h[16] = {}; memcpy(h, MAGIC, 4); h[4] = 1; h[5] = k;
  String t = path(n, ".new"); File f = FFat.open(t, "w"); if (!f) return fail("Can't write to the disk");
  size_t got = f.write(h, 16); if (k) got += f.write((const uint8_t*)p, k * sizeof(Patch)); f.close();
  if (got != want) { FFat.remove(t); return fail("The disk stopped writing"); }
  if (have(n)) FFat.remove(path(n));
  return FFat.rename(t, path(n)) || fail("Can't finish the bank file");
}
static bool readFile(const String& p, Patch* to, int& k) {
  File f = FFat.open(p, "r"); if (!f) return fail("No such bank");
  uint8_t h[16]; k = sizeToCount(f.size()); bool good = k >= 0 && f.read(h, 16) == 16 && !memcmp(h, MAGIC, 4) && h[4] == 1 && h[5] == k && (!k || f.read((uint8_t*)to, k * sizeof(Patch)) == k * sizeof(Patch));
  f.close(); if (!good) k = 0; return good || fail("That bank file is damaged");
}
static bool open(const String& n) {
  if (!disk) return fail("No disk");
  if (n.length() && n == openName) return true;
  openName = ""; if (!have(n)) return fail("No such bank"); if (!readFile(path(n), cur, count)) return false;
  openName = n; return true;
}
static bool commit() { if (write(openName, cur, count)) return true; openName = ""; return false; }        // on failure the next open() reads the old bank again
static bool pick(const String& n, int i) { if (!open(n)) return false; return (i >= 0 && i < count) || fail("No such patch"); }

// ---- talking to the unit
static const uint8_t* askAddr = nullptr; static uint8_t* askOut = nullptr; static int askLen = 0; static bool answered = false;
static void heard(const uint8_t* b, uint32_t n) {
  if (askOut && n == (uint32_t)askLen + 11 && b[3] == jvpatch::MODEL && jv::dt1ok(b, n) && !memcmp(b + 5, askAddr, 4)) { memcpy(askOut, b + 9, askLen); answered = true; askOut = nullptr; }
}
static bool ask(const uint8_t a[4], int n, uint8_t* out) {         // reads n bytes of the M-DC1's settings, 3 tries
  uint8_t size[4] = {0, 0, (uint8_t)(n >> 7), (uint8_t)(n & 127)}, m[24]; uint32_t k = jv::rq1(jvpatch::DEVICE, jvpatch::MODEL, a, size, 4, m);
  for (int t = 0; t < 3; t++) {
    askAddr = a; askOut = out; askLen = n; answered = false; midiio::send(m, k);
    for (uint32_t s = millis(); millis() - s < 400 && !answered;) { midiio::poll(); delay(1); }
    askOut = nullptr; if (answered) return true;
  }
  return fail("The M-DC1 did not answer");
}
static uint8_t chanOf[7] = {255, 255, 255, 255, 255, 255, 255};
static uint8_t channel() {                                        // the MIDI channel our part listens to (byte 16h of the part)
  if (chanOf[part] < 16) return chanOf[part];
  uint8_t a[4] = {0, 0, (uint8_t)(0x18 + part), 0x15}, v[2]; if (ask(a, 2, v) && v[1] < 16) return chanOf[part] = v[1];
  return part;                                                    // no answer: the usual setup, not remembered
}
static bool toUnit(const Patch& src) {
  Patch p = src; jvpatch::fit(p); uint8_t m[160];
  for (int b = 0; b < 5; b++) midiio::send(m, jvpatch::dt1(p, b, 0, part, jvpatch::TONE, m));
  return true;
}
static bool fromUnit(Patch& p) {
  jvpatch::init(p);
  for (int b = 0; b < 5; b++) { uint8_t a[4] = {0, (uint8_t)part, (uint8_t)(b ? 0x27 + b : 0x20), 0}; if (!ask(a, b ? jvpatch::TONE : jvpatch::COMMON, p.d + jvpatch::offset(b))) return false; }
  p.toneLen = jvpatch::TONE; jvpatch::seal(p); return true;
}

// ---- what the buttons, the web page and later the screen do
static void moved(const String& b, int i) { bank = b; slot = i; dirtyAt = midiio::stamp(); }
static bool load(const String& b, int i) {
  if (!pick(b, i)) return false; if (!jvpatch::intact(cur[i])) return fail("That patch is damaged");
  toUnit(cur[i]); loads++; moved(b, i); return true;
}
static bool step(int d) {                                         // next/previous patch, round and round
  if (!have(bank)) { auto v = banks(); if (v.empty()) return fail("The library is empty"); return load(v[0].name, 0); }
  if (!open(bank)) return false; if (!count) return fail("That bank is empty");
  return load(bank, slot < 0 ? 0 : ((slot + d) % count + count) % count);
}
static bool stepBank(int d) {                                     // first patch of the next/previous bank that has any
  auto v = banks(); int n = v.size(), at = -1; for (int i = 0; i < n; i++) if (v[i].name == bank) at = i;
  if (at < 0 && d < 0) at = 0;
  for (int i = 1; i <= n; i++) { int k = ((at + d * i) % n + n) % n; if (v[k].n > 0) return load(v[k].name, 0); }
  return fail("The library is empty");
}
static bool create(const String& want, String& got) { got = freeName(want); return write(got, nullptr, 0); }
static bool save(const String& b, int i, const String& nm) {       // i = -1: add at the end, else replace
  if (!open(b)) return false; if (i < 0) { if (count >= PER_BANK) return fail("That bank is full (128)"); } else if (i >= count) return fail("No such patch");
  Patch p; if (!fromUnit(p)) return false; if (nm.length()) jvpatch::setName(p, nm);
  int at = i < 0 ? count++ : i; cur[at] = p; if (!commit()) return false; saves++; moved(b, at); return true;
}
static bool rename(const String& b, int i, const String& nm) { if (!pick(b, i)) return false; if (!jvpatch::intact(cur[i])) return fail("That patch is damaged"); jvpatch::setName(cur[i], nm); return commit(); }
static bool drop(const String& b, int i) {
  if (!pick(b, i)) return false; memmove(cur + i, cur + i + 1, (count - i - 1) * sizeof(Patch)); count--; if (!commit()) return false;
  if (b == bank && slot >= i) moved(b, slot == i ? -1 : slot - 1); return true;
}
static bool renameBank(const String& b, const String& want, String& got) {
  if (!have(b)) return fail("No such bank"); String w = clean(want); if (!w.length()) return fail("That name is empty"); if (w == b) { got = b; return true; }
  bool caseOnly = w.equalsIgnoreCase(b); if (have(w) && !caseOnly) return fail("There is already a bank with that name");
  if (!FFat.rename(path(b), path(w))) return fail("Can't rename it"); rev++; if (openName == b) openName = w; if (bank == b) moved(w, slot); got = w; return true;
}
static bool dropBank(const String& b) { if (!have(b)) return fail("No such bank"); rev++; if (openName == b) openName = ""; if (bank == b) moved("", -1); return FFat.remove(path(b)) || fail("Can't delete it"); }
static bool setPart(int p) { if (p < 0 || p > 6) return fail("Parts 1 to 7"); part = p; chanOf[p] = 255; dirtyAt = midiio::stamp(); return true; }

// ---- import: never touches a bank that is already there; more than 128 patches become several banks
static jvpatch::Reader reader; static int inN = 0; static String inName, inError; static std::vector<String> inBanks; static int inFitted = 0;
static void inFlush() { if (!inN || inError.length()) return; String n = freeName(inName); if (write(n, inbox, inN)) inBanks.push_back(n); else inError = why; inN = 0; }
static void inPatch(Patch& p) { if (inError.length()) return; Patch q = p; if (jvpatch::fit(q)) inFitted++; inbox[inN++] = p; if (inN == PER_BANK) inFlush(); }
static void importStart(const String& n) { inError = disk ? "" : "No disk"; inName = n; inN = inFitted = 0; inBanks.clear(); reader.begin(inPatch); }
static void importBytes(const uint8_t* b, size_t n) { if (!inError.length()) for (size_t i = 0; i < n; i++) reader.feed(b[i]); }
static void importCancel() { for (auto& n : inBanks) dropBank(n); inBanks.clear(); inN = 0; }
static bool importEnd() {
  reader.end(); inFlush();
  if (inError.length()) { importCancel(); return fail(inError); }
  if (inBanks.empty()) return fail(reader.otherModel ? "Those patches are for another synth, not the JV-80 / JV-880 family" : reader.partial ? "Only pieces of patches in there" : reader.damaged ? "Every message in there is damaged" : "No JV patches in that file");
  return true;
}

static bool mount() {
  disk = cur && inbox && FFat.begin(false); if (!disk) return false;
  if (!FFat.exists(DIR)) FFat.mkdir(DIR);
  std::vector<String> left; File d = FFat.open(DIR);              // a save that the power cut: keep the new file only if the old one is already gone
  if (d) for (File f = d.openNextFile(); f; f = d.openNextFile()) { String n = f.name(); n = n.substring(n.lastIndexOf('/') + 1); if (n.endsWith(".new")) left.push_back(n.substring(0, n.length() - 4)); }
  d.close();
  for (auto& n : left) { int k; if (!have(n) && readFile(path(n, ".new"), inbox, k)) FFat.rename(path(n, ".new"), path(n)); else FFat.remove(path(n, ".new")); }
  why = ""; return true;
}
static bool format() { openName = ""; bank = ""; slot = -1; FFat.end(); return (FFat.format() && mount()) || fail("Can't format the disk"); }
static void begin() {
  size_t z = PER_BANK * sizeof(Patch); cur = (Patch*)heap_caps_malloc(z, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT); inbox = (Patch*)heap_caps_malloc(z, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
  if (!mount()) {
    // only a disk that was never used gets formatted by itself; anything else waits for the button on the web page
    const esp_partition_t* p = esp_partition_find_first(ESP_PARTITION_TYPE_DATA, ESP_PARTITION_SUBTYPE_DATA_FAT, "ffat"); static uint8_t b[512]; bool blank = p;
    for (uint32_t o = 0; blank && o < 8192; o += sizeof b) { if (esp_partition_read(p, o, b, sizeof b) != ESP_OK) blank = false; for (uint8_t x : b) if (x != 0xFF) blank = false; }
    if (blank && cur && inbox) format(); else why = "The library disk can't be read";
  }
  Preferences q; q.begin("lib", true); bank = q.getString("bank", ""); slot = q.getInt("slot", -1); part = constrain(q.getInt("part", 0), 0, 6); q.end();
  if (!have(bank)) { bank = ""; slot = -1; }
  midiio::onSysex = heard;
  Serial.printf("library: %s, %u banks\n", disk ? "disk ok" : why.c_str(), (unsigned)banks().size());
}
static void poll() {                                              // remember the place 5 s after the last change, not on every step
  if (dirtyAt && millis() - dirtyAt > 5000) { dirtyAt = 0; Preferences q; q.begin("lib", false); q.putString("bank", bank); q.putInt("slot", slot); q.putInt("part", part); q.end(); }
}
}  // namespace lib
