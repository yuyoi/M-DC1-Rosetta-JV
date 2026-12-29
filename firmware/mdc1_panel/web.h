// The lab side of the web server (the library page at / is libweb.h): a lab page at /lab (log of everything on the MIDI cable, a raw SysEx box, an RQ1 builder, an Identity button),
// and the same things as plain endpoints so the PC can script them:
//   POST /sx    body = hex of one whole SysEx (F0 ... F7); ?wait=ms (default 600, max 3000) = how long to collect answers.
//               Replies with the SysEx messages that came in during the wait, one hex line each (also the 7D answers of our own ROM code).
//   GET  /rq    ?dev=10&model=XX&addr=HEX&size=HEX (3 or 4 bytes each, same width) builds an RQ1, sends it, same reply as /sx.
//   GET  /id    sends the MIDI Identity Request and says what answered.
//   GET  /panel  state as JSON; ?on=0|1 = give back / take the buttons; ?k=N&act=M = what button N does; ?tap=N = run it now.
//   GET  /peek   ?a=HEX&n=1..48   bytes of the M-DC1's RAM, hex.     GET /poke ?a=HEX&v=HEX
//   GET  /wave   ?a=HEX&n=1..127  n blocks of 56 bytes from the wave ROMs, binary (tools/dump_waves.py uses this)
//        /wave?a=HEX&n=1..127&fast=0..15   n blocks of 128 bytes at 312500 / (fast + 1) baud, needs our ROM version 2
//   POST /play   a file of samples (31250 a second, made by tools/play.py), header X-Rosetta: 1. Plays it on the M-DC1, answers when it is over (player.h)
//   GET  /slot   listens on the empty wave ROM slot's select wire (slot.h): ?us=2000 | ?test=1 | ?wave=A00000&n=8 | ?stand=A00000 (0 = stop). tools/listen_slot.py asks all of it
//   GET  /screen.bmp  what is on the colour screen now
//   GET  /log   the last messages, text.     GET /stat   counters.
//   GET  /scan  what the antenna hears: name, signal in dBm, channel (2 s).   /home = page to join the house router (name + password typed there, or WPS), state in /stat.
// Sending is always a message YOU asked for. Nothing here probes the M-DC1 by itself.
#pragma once
#include <WebServer.h>
#include "midiio.h"
#include "jv.h"
#include "phones.h"
#include "panel.h"
#include "boot.h"
#include "ui.h"
#include "player.h"
#include "slot.h"
#include "home.h"
#include "tb.h"
#include "pages.h"

extern WebServer http;
extern Phones ws;

namespace web {
static uint8_t* bootBuf = nullptr; static uint32_t bootLen = 0; static bool bootBad = false;   // a boot list on its way in
static const char HOME[] PROGMEM = R"MDC1(<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>Rosetta JV: home Wi-Fi</title>
<style>body{background:#06101f;color:#cfe6ff;font:17px/1.5 system-ui,sans-serif;max-width:30em;margin:1.2em auto;padding:0 1em}
h1{font-size:1.25em;color:#4db2ff}input,button{font:inherit;width:100%;box-sizing:border-box;margin:.3em 0;padding:.6em;border-radius:6px;border:1px solid #2a8cff;background:#0b1d36;color:#fff}
button{background:#2a8cff;border:0;font-weight:600}button.q{background:#0b1d36;border:1px solid #2a8cff}pre{background:#0b1d36;padding:.6em;border-radius:6px;white-space:pre-wrap}a{color:#4db2ff}</style>
<h1>Home Wi-Fi</h1><p>Now: <b>__STATE__</b></p>
<form method=post action=/home><input type=hidden name=do value=join>
<input name=name placeholder="Router name" maxlength=32 autocapitalize=off autocorrect=off required>
<input name=key type=password placeholder="Router password" maxlength=64>
<button>Join this router</button></form>
<form method=post action=/home><input type=hidden name=do value=wps><button class=q>Join with the router's WPS button</button></form>
<form method=post action=/home><input type=hidden name=do value=forget><button class=q>Forget the router</button></form>
<p><button class=q onclick="s.textContent='listening, 2 s';fetch('/scan').then(r=>r.text()).then(t=>s.textContent=t)">What does the antenna hear?</button></p><pre id=s></pre>
<p>2.4 GHz routers only. The password stays in this box, it is never shown again. <a href=/>Back</a> <a href=/home>Refresh</a></p></html>)MDC1";
static const char PAGE[] PROGMEM = R"MDC1(<!doctype html><html lang=en><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1"><title>MDC1 lab</title>
<style>body{margin:0;padding:14px;background:#07101c;color:#e6e8ea;font:15px system-ui,sans-serif;max-width:720px}
h1{font-size:19px;margin:0 0 10px;color:#1e8cff}input,textarea,button{box-sizing:border-box;font:inherit;color:inherit;background:#12233a;border:1px solid #234061;border-radius:6px;padding:9px;margin:4px 0}
textarea{width:100%;height:70px;font-family:ui-monospace,monospace}button{background:#1e8cff;color:#020812;border:0;padding:9px 14px;cursor:pointer}
.row{display:flex;gap:6px;flex-wrap:wrap}.row input{flex:1;min-width:70px}pre{background:#0d1013;border-radius:6px;padding:9px;height:300px;overflow:auto;font:12px ui-monospace,monospace;white-space:pre-wrap;word-break:break-all}
.k{display:flex;gap:8px;align-items:center;margin:3px 0}.k b{width:78px;padding:8px;border-radius:6px;background:#12233a;text-align:center}.k.d b{background:#1e8cff;color:#020812}select{font:inherit;color:inherit;background:#12233a;border:1px solid #234061;border-radius:6px;padding:8px;flex:1}.i{color:#7ee0a0}.o{color:#e0b07e}a{color:#1e8cff}small{color:#8a949c}</style>
<h1>M-DC1 lab</h1><p><small id=st>connecting</small> &middot; <a href="/">patch library</a> &middot; <a href="/update">update the panel</a></p>
<h3>Front panel</h3><p><button id=pon></button> <small id=pst></small></p><div id=keys></div>
<h3>MIDI</h3><button id=idb>Identity request</button>
<h3>RQ1 (ask for data)</h3><div class=row><input id=dev value=10 title="device ID"><input id=mod value=46 title="model ID"><input id=adr placeholder="address 3/4 bytes hex"><input id=siz placeholder="size, same width"></div><button id=rqb>Send RQ1</button>
<h3>Raw SysEx</h3><textarea id=raw placeholder="f0 41 ... f7"></textarea><button id=rawb>Send</button>
<h3>Cable</h3><pre id=log></pre>
<script>const $=i=>document.getElementById(i),L=$('log');
function add(d,h,t){const s=document.createElement('div');s.className=d;s.textContent=(d=='i'?'< ':'> ')+h;L.appendChild(s);L.scrollTop=L.scrollHeight}
async function post(u,b){const r=await fetch(u,{method:'POST',body:b});const t=await r.text();if(!r.ok)add('o','error: '+t)}
$('idb').onclick=async()=>{const r=await fetch('/id');add('i',await r.text())};
$('rqb').onclick=async()=>{const r=await fetch('/rq?dev='+$('dev').value+'&model='+$('mod').value+'&addr='+$('adr').value+'&size='+$('siz').value);if(!r.ok)add('o','error: '+await r.text())};
$('rawb').onclick=()=>post('/sx?wait=0',$('raw').value);
let P=null;async function pan(q){const r=await fetch('/panel'+(q||''));P=await r.json();$('pon').textContent=P.on?'Give the buttons back':'Take the buttons';
$('pst').textContent=!P.alive?'our ROM is not answering':P.on?'buttons come here, patch '+P.patch:'buttons go to the Roland';
if(!$('keys').children.length)for(const k of P.keys){const d=document.createElement('div');d.className='k';d.id='k'+k.k;const b=document.createElement('b');b.textContent='button '+k.k;const s=document.createElement('select');
P.acts.forEach((a,i)=>s.add(new Option(a,i)));s.onchange=()=>pan('?k='+k.k+'&act='+s.value);d.append(b,s);$('keys').append(d)}
for(const k of P.keys){const d=$('k'+k.k);d.classList.toggle('d',k.down);if(document.activeElement!=d.lastChild)d.lastChild.value=k.act}}
$('pon').onclick=()=>pan('?on='+(P&&P.on?0:1));setInterval(()=>pan().catch(()=>{}),400);
function open(){const w=new WebSocket('ws://'+location.hostname+':81');w.onopen=()=>$('st').textContent='live';w.onclose=()=>{$('st').textContent='reconnecting';setTimeout(open,1500)};
w.onmessage=e=>{const m=JSON.parse(e.data);add(m.d,m.h)}}open();</script></html>)MDC1";

static String since(uint32_t from) {                              // entries with number >= from, one hex line each (incoming only)
  String s; uint32_t first = midiio::seq > midiio::RING ? midiio::seq - midiio::RING : 0;
  for (uint32_t i = max(from, first); i < midiio::seq; i++) { const midiio::Entry& e = midiio::ring[i % midiio::RING]; if (e.dir == 'i' && e.hex.startsWith("f0")) { s += e.hex; s += '\n'; } }
  return s;
}
static String collect(uint32_t from, uint32_t waitMs) {           // wait for answers, then hand them back
  for (uint32_t t = millis(); millis() - t < waitMs;) { midiio::poll(); delay(2); }
  midiio::poll(); return since(from);
}
static bool hexArg(const String& a, uint8_t* out, int& n, int room) {
  int k = midiio::unhex(a, out, room); if (k < 0) return false; n = k;
  for (int i = 0; i < n; i++) if (out[i] & 0x80) return false;
  return true;
}
static void begin() {
  http.on("/tb", [] { http.send_P(200, "text/html", pages::TB); });          // the TB-style bass line (web_src/page_tb.html, clock + knobs in tb.h)
  http.on("/pads", [] { http.send_P(200, "text/html", pages::PADS); });      // 16 pads on a part (web_src/page_pads.html)
  http.on("/space", [] { http.send_P(200, "text/html", pages::SPACE); });    // the parts around you (web_src/page_space.html)
  http.on("/lab", [] { http.sendHeader("Cache-Control", "no-store"); http.send_P(200, "text/html", PAGE); });
  http.on("/sx", HTTP_POST, [] {
    static uint8_t buf[8192]; int n = midiio::unhex(http.arg("plain"), buf, sizeof buf);
    if (n < 0) { http.send(400, "text/plain", "That is not hex"); return; }
    const char* why = midiio::checkSx(buf, n); if (why) { http.send(400, "text/plain", why); return; }
    uint32_t from = midiio::seq, w = constrain(http.hasArg("wait") ? http.arg("wait").toInt() : 600, 0, 3000);
    midiio::back = ""; midiio::grab = true; midiio::send(buf, n); from = midiio::seq; String got = collect(from, w); midiio::grab = false;
    http.send(200, "text/plain", got + midiio::back); midiio::back = "";
  });
  http.on("/rq", [] {
    uint8_t dev[1], model[1], addr[4], size[4], out[32]; int nd, nm, na, ns;
    if (!hexArg(http.arg("dev"), dev, nd, 1) || nd != 1 || !hexArg(http.arg("model"), model, nm, 1) || nm != 1 ||
        !hexArg(http.arg("addr"), addr, na, 4) || !hexArg(http.arg("size"), size, ns, 4) || na != ns || (na != 3 && na != 4)) {
      http.send(400, "text/plain", "Needs dev (1 byte), model (1 byte), addr and size (3 or 4 bytes each, same width, each byte 00-7F)"); return; }
    uint32_t n = jv::rq1(dev[0], model[0], addr, size, na, out), w = constrain(http.hasArg("wait") ? http.arg("wait").toInt() : 900, 0, 3000);
    midiio::send(out, n); http.send(200, "text/plain", collect(midiio::seq, w));
  });
  http.on("/id", [] {
    midiio::send(jv::IDENTITY_REQUEST, sizeof jv::IDENTITY_REQUEST); uint32_t from = midiio::seq;
    String r = collect(from, 800), out;
    if (!r.length()) { http.send(200, "text/plain", "No Identity Reply. This unit may not support it: use the RQ1 box once we know its model ID."); return; }
    uint8_t b[64]; int n = midiio::unhex(r.substring(0, r.indexOf('\n')), b, sizeof b);
    String d = n > 0 ? jv::describeIdentity(b, n) : String(); http.send(200, "text/plain", (d.length() ? d + "\n" : String()) + r);
  });
  http.on("/panel", [] {
    if (http.hasArg("on")) panel::setOn(http.arg("on") == "1");
    if (http.hasArg("k") && http.hasArg("act")) { int k = http.arg("k").toInt(), a = http.arg("act").toInt();
      if (k < 0 || k > 15 || a < 0 || a >= panel::NACT) { http.send(400, "text/plain", "No such button or action"); return; } panel::act[k] = a; panel::saveActs(); }
    if (http.hasArg("tap")) { int k = http.arg("tap").toInt(); if (k < 0 || k > 15) { http.send(400, "text/plain", "No such button"); return; }
      panel::press(k, true); delay(60); panel::press(k, false); }
    String s = String("{\"alive\":") + (panel::alive() ? "true" : "false") + ",\"rom\":" + panel::version + ",\"on\":" + (panel::on ? "true" : "false") + ",\"patch\":" + panel::patch + ",\"acts\":[";
    for (int i = 0; i < panel::NACT; i++) s += String(i ? ",\"" : "\"") + panel::ACT[i] + "\"";
    s += "],\"keys\":[";
    for (int i = 0; i < panel::NKEYS; i++) { int k = panel::KEYS[i]; s += String(i ? "," : "") + "{\"k\":" + k + ",\"act\":" + panel::act[k] + ",\"down\":" + (panel::held >> k & 1 ? "true" : "false") + "}"; }
    http.send(200, "application/json", s + "]}");
  });
  http.on("/peek", [] {
    uint8_t b[48]; long a = strtol(http.arg("a").c_str(), nullptr, 16); int n = http.hasArg("n") ? http.arg("n").toInt() : 16;
    if (a < 0 || a > 0xFFFF || n < 1 || n > 48) { http.send(400, "text/plain", "a = 0-FFFF, n = 1-48"); return; }
    if (panel::peek(a, b, n)) http.send(200, "text/plain", midiio::hex(b, n)); else http.send(504, "text/plain", "The M-DC1 did not answer");
  });
  http.on("/poke", [] {
    long a = strtol(http.arg("a").c_str(), nullptr, 16), v = strtol(http.arg("v").c_str(), nullptr, 16);
    if (!http.hasArg("a") || !http.hasArg("v") || a < 0 || a > 0xFFFF || v < 0 || v > 255) { http.send(400, "text/plain", "a = 0-FFFF, v = 0-FF"); return; }
    panel::poke(a, v); http.send(200, "text/plain", "sent");
  });
  http.on("/wave", [] {
    static uint8_t buf[127 * panel::FAST_BLOCK]; long a = strtol(http.arg("a").c_str(), nullptr, 16); int n = http.arg("n").toInt();
    if (!http.hasArg("a") || a < 0 || a > 0xFFFFFF || n < 1 || n > 127) { http.send(400, "text/plain", "a = 0-FFFFFF, n = 1-127"); return; }
    if (http.hasArg("fast")) {
      if (panel::version < 2) { http.send(501, "text/plain", "The M-DC1 has no fast link: its ROM is older"); return; }
      if (!panel::fast(a, n, http.arg("fast").toInt(), buf)) { http.send(504, "text/plain", "No answer, or a damaged block: ask again"); return; }
      http.setContentLength((size_t)n * panel::FAST_BLOCK); http.send(200, "application/octet-stream", ""); http.client().write(buf, (size_t)n * panel::FAST_BLOCK); return;
    }
    if (!panel::wave(a, n, buf)) { http.send(504, "text/plain", "No answer, or a damaged block: ask again"); return; }
    http.setContentLength((size_t)n * panel::WAVE_BLOCK); http.send(200, "application/octet-stream", ""); http.client().write(buf, (size_t)n * panel::WAVE_BLOCK);
  });
  http.on("/play", HTTP_POST, [] {
    if (http.header("X-Rosetta") != "1") { http.send(403, "text/plain", "Not from one of our own pages"); return; }
    if (player::full || !player::len) { http.send(400, "text/plain", player::len ? "Too long" : "No sound came in"); return; }
    uint32_t took; uint8_t bad; const char* why = player::play(took, bad); if (why) { http.send(504, "text/plain", why); return; }
    http.send(200, "text/plain", String("played ") + took + " of " + player::len + ", damaged " + bad);
  }, [] {
    HTTPUpload& u = http.upload();
    if (u.status == UPLOAD_FILE_START) { player::len = 0; player::full = false; player::ours = http.header("X-Rosetta") == "1"; }
    else if (u.status == UPLOAD_FILE_WRITE && player::ours) player::add(u.buf, u.currentSize);
    else if (u.status == UPLOAD_FILE_ABORTED) player::len = 0;
  });
  http.on("/slot", [] {
    if (http.hasArg("stand") || http.hasArg("wave")) {
      bool st = http.hasArg("stand"); long a = strtol(http.arg(st ? "stand" : "wave").c_str(), nullptr, 16); int n = http.hasArg("n") ? http.arg("n").toInt() : 8;
      if (a < 0 || a > 0xFFFFFF || n < 1 || n > 32) { http.send(400, "text/plain", "address = 0-FFFFFF, n = 1-32"); return; }
      if (st) { const char* why = slot::stand(a >> 20); http.send(why ? 504 : 200, "text/plain", why ? why : a ? "standing" : "stopped"); return; }
      int c = 0; bool ok = slot::whileReading(a, n, c); http.send(ok ? 200 : 504, "text/plain", ok ? String(c) : String("The M-DC1 did not answer")); return;
    }
    http.send(200, "text/plain", slot::listen(http.hasArg("us") ? constrain((int)http.arg("us").toInt(), 50, 5000) : 2000, http.arg("test") == "1"));
  });
  http.on("/screen.bmp", [] {                                     // 16-bit BMP, top row first
    if (!ui::ready) { http.send(503, "text/plain", "No screen"); return; }
    constexpr uint32_t N = ui::W * ui::H * 2; uint8_t h[66] = {'B', 'M'}; auto put = [&](int o, uint32_t v) { for (int i = 0; i < 4; i++) h[o + i] = v >> 8 * i; };
    put(2, 66 + N); put(10, 66); put(14, 40); put(18, ui::W); put(22, -ui::H); h[26] = 1; h[28] = 16; put(30, 3); put(34, N); put(54, 0xF800); put(58, 0x07E0); put(62, 0x001F);
    http.setContentLength(66 + N); http.send(200, "image/bmp", ""); http.client().write(h, 66);
    static uint8_t row[ui::W * 2]; const uint8_t* p = (const uint8_t*)ui::pic.getBuffer();
    for (int y = 0; y < ui::H; y++, p += sizeof row) { for (int x = 0; x < (int)sizeof row; x += 2) { row[x] = p[x + 1]; row[x + 1] = p[x]; } http.client().write(row, sizeof row); }
  });
  http.on("/log", [] {
    String s; uint32_t first = midiio::seq > midiio::RING ? midiio::seq - midiio::RING : 0;
    for (uint32_t i = first; i < midiio::seq; i++) { const midiio::Entry& e = midiio::ring[i % midiio::RING]; s += String(e.ms) + (e.dir == 'i' ? " < " : " > ") + e.hex + "\n"; }
    http.send(200, "text/plain", s);
  });
  http.on("/scan", [] { http.sendHeader("Cache-Control", "no-store"); http.send(200, "text/plain", home::scan()); });
  http.on("/home", HTTP_GET, [] {
    String p = FPSTR(HOME); p.replace("__STATE__", home::state());
    http.sendHeader("Cache-Control", "no-store"); http.send(200, "text/html", p);
  });
  http.on("/home", HTTP_POST, [] {
    String what = http.arg("do"), name = http.arg("name"), key = http.arg("key");
    if (what == "join" && (!name.length() || name.length() > 32 || key.length() > 64)) { http.send(400, "text/plain", "Name 1 to 32 letters, password up to 64"); return; }
    http.sendHeader("Location", "/home"); http.send(303, "text/plain", "ok"); delay(150);
    if (what == "wps") home::wps(); else if (what == "forget") home::forget(); else if (what == "join") home::set(0, name, key);
  });
  // The boot list (boot.h): GET = what happened, ?run=1 sends it now if the RAM differs, ?run=2 sends it anyway, ?forget=1 removes it. POST = a new list, stored and then run.
  http.on("/boot", HTTP_GET, [] {
    if (http.hasArg("forget")) boot::forget(); else if (http.hasArg("run")) boot::run(http.arg("run").toInt() == 2);
    http.sendHeader("Cache-Control", "no-store"); http.send(200, "text/plain", String("list ") + boot::len + " bytes: " + boot::last);
  });
  http.on("/boot", HTTP_POST, [] {
    if (http.header("X-Rosetta") != "1") { http.send(403, "text/plain", "Not from one of our own pages"); return; }
    if (bootBad || !bootLen) { http.send(400, "text/plain", bootBad ? "Too long" : "No list came in"); return; }
    if (const char* why = boot::store(bootBuf, bootLen)) { http.send(400, "text/plain", why); return; }
    boot::run(); http.send(200, "text/plain", String("list ") + boot::len + " bytes: " + boot::last);
  }, [] {
    HTTPUpload& u = http.upload();
    if (u.status == UPLOAD_FILE_START) { bootLen = 0; bootBad = http.header("X-Rosetta") != "1"; if (!bootBuf) bootBuf = (uint8_t*)heap_caps_malloc(boot::MAXLEN, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT); if (!bootBuf) bootBad = true; }
    else if (u.status == UPLOAD_FILE_WRITE && !bootBad) { if (bootLen + u.currentSize > boot::MAXLEN) bootBad = true; else { memcpy(bootBuf + bootLen, u.buf, u.currentSize); bootLen += u.currentSize; } }
    else if (u.status == UPLOAD_FILE_ABORTED) bootLen = 0;
  });
  http.on("/stat", [] {
    int up = 0; for (int i = 0; i < 1000; i++) { up += gpio_get_level((gpio_num_t)PIN_MIDI_RX); delayMicroseconds(40); }   // the wire from the M-DC1: idle MIDI = high, loose = low (the 2k)
    http.send(200, "text/plain", String("in ") + midiio::nIn + " B, out " + midiio::nOut + " B, sense " + midiio::nSense + ", sysex cut short " + midiio::nCut +
                                    ", overflow " + midiio::nOver + ", logged " + midiio::seq + ", heap " + ESP.getFreeHeap() / 1024 + " KB, wire high " + up / 10 + "%, rom " + panel::version + ", fast ok " + panel::fastOk + " bad " + panel::fastBad + ", boot " + boot::last + ", home " + home::state() + ", phones " + WiFi.softAPgetStationNum() + ", from pages: notes " + tb::nNotes + " knobs " + tb::nKnobs + " refused " + tb::nBad + ", bass line " + (tb::run ? "runs" : "stopped") + ", latest note " + String((double)tb::lateMax / 1000.0, 1) + " ms, over 3 ms late: " + tb::lateN);
  });
}
static void push() {                                              // new log entries to every open page
  static uint32_t sent = 0; if (sent == midiio::seq) return;
  uint32_t first = midiio::seq > midiio::RING ? midiio::seq - midiio::RING : 0; if (sent < first) sent = first;
  for (; sent < midiio::seq; sent++) { const midiio::Entry& e = midiio::ring[sent % midiio::RING]; ws.tell(String("{\"d\":\"") + e.dir + "\",\"h\":\"" + e.hex + "\"}"); }
}
}  // namespace web
