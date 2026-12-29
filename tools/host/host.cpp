// The ESP firmware (everything but Wi-Fi and updates) as a DLL. Built and driven by tools/esp_sim.py.
#include <WebServer.h>
#include "phones.h"
#include "config.h"
#include "midiio.h"
#include "jv.h"
#include "library.h"
#include "panel.h"
#include "ui.h"
#include "web.h"
#include "libweb.h"
HardwareSerial Serial, Serial1; ESPClass ESP; FatShim FFat; bool hostDiskUsed = false; WebServer http(80); Phones ws(81);
typedef void (*Wait)(uint32_t); typedef void (*Tx)(const uint8_t*, uint32_t); static Wait cbWait; static Tx cbTx;
extern "C" __declspec(dllexport) uint32_t h_ms = 1000, h_baud = 31250;
namespace host { std::deque<uint8_t> rx; std::string root; long diskLeft = -1; void wait(uint32_t n) { cbWait(n); h_ms += n; } void tx(const uint8_t* b, size_t n) { cbTx(b, (uint32_t)n); h_ms += (uint32_t)(n * 320 / 1000 + 1); } }
#define X extern "C" __declspec(dllexport)
X void h_setup(const char* root, Wait w, Tx t, int used) { host::root = root; cbWait = w; cbTx = t; hostDiskUsed = used; midiio::begin(); lib::begin(); panel::begin(); ui::address = [] { return String("192.168.4.1"); }; ui::begin(); web::begin(); libweb::begin(); http.heads.clear(); }
X void h_loop() { midiio::poll(); panel::poll(); lib::poll(); ui::poll(); web::push(); }
X void h_rx(const uint8_t* b, uint32_t n) { host::rx.insert(host::rx.end(), b, b + n); }
X void h_disk(int left) { host::diskLeft = left; }
X void h_arg(const char* k, const char* v) { if (!k) { http.args.clear(); http.heads.clear(); } else http.args[k] = v; }
X void h_head(const char* k, const char* v) { http.heads[k] = v; }
X int h_req(const char* path, int post, const char* fname, const uint8_t* b, uint32_t n, int cut) {
  auto i = http.routes.end(); if (post) i = http.routes.find(std::string("POST ") + path); if (i == http.routes.end()) i = http.routes.find(path); if (i == http.routes.end()) i = http.routes.find(std::string("POST ") + path); http.code = 0; http.out.clear(); http.disposition.clear(); if (i == http.routes.end()) return 404; auto& r = i->second;
  if (r.m == HTTP_POST && !post) return 405;
  if (r.up && fname) { auto& u = http.u; u.filename = fname; u.totalSize = u.currentSize = 0; u.status = UPLOAD_FILE_START; r.up();
    for (uint32_t o = 0; o < n; o += sizeof u.buf) { if (cut >= 0 && o >= (uint32_t)cut) { u.status = UPLOAD_FILE_ABORTED; r.up(); return 0; } u.currentSize = min<size_t>(sizeof u.buf, n - o); memcpy(u.buf, b + o, u.currentSize); u.status = UPLOAD_FILE_WRITE; r.up(); u.totalSize += u.currentSize; }
    u.status = UPLOAD_FILE_END; r.up(); }
  else if (post && b) http.args["plain"] = String(std::string((const char*)b, n));
  r.f(); return http.code;
}
X uint32_t h_body(const char** p) { *p = http.out.data(); return (uint32_t)http.out.size(); }
X const char* h_type() { return http.type.c_str(); } X const char* h_disp() { return http.disposition.c_str(); }
