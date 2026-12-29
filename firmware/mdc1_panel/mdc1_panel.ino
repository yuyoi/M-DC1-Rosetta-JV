// Roland M-DC1 colour screen + phone panel backend, ESP32-S3. Part of Rosetta OS.
// So far: Wi-Fi (its own network + the house router), a lab web page, a MIDI/SysEx bridge, the front panel buttons (panel.h, needs our ROM
// in the M-DC1) and the patch library (library.h, works with any ROM). The colour screen is ui.h. Build with build.ps1.
#include <WiFi.h>
#include <WebServer.h>
#include "config.h"
#include "phones.h"
#include "midiio.h"
#include "jv.h"
#include "library.h"
#include "panel.h"
#include "boot.h"
#include "ui.h"
#include "home.h"
#include "fwupdate.h"
#include "tb.h"
#include "grain.h"
#include "web.h"
#include "libweb.h"

#if ARDUINO_RUNNING_CORE != 0
#error "Build with LoopCore=0 (use build.ps1)"
#endif

WebServer http(80);
Phones ws(81);
static bool apUp = false;

// What a phone page sends over the socket: a MIDI channel message (binary) or a line for the bass line's clock (text). tb.h
static void fromPhone(uint8_t id, WStype_t type, uint8_t* p, size_t n) {
  if (type == WStype_DISCONNECTED) ws.basses &= ~(1u << id);
  else if (type == WStype_BIN) tb::midi(p, n);
  else if (type == WStype_TEXT) { if (!grain::socket(ws, id, p, n)) tb::socket(ws, id, p, n); }
}

void setup() {
  Serial.begin(115200);
  WiFi.persistent(false);
  home::load();
  WiFi.setHostname("mdc1");
  WiFi.mode(WIFI_AP_STA);
  apUp = WiFi.softAP(WIFI_NAME, strlen(WIFI_PASS) ? WIFI_PASS : nullptr);
  WiFi.setSleep(false);
  Serial.printf("wifi \"%s\": %s, http://%s\n", WIFI_NAME, apUp ? "up" : "FAILED", WiFi.softAPIP().toString().c_str());
  midiio::begin();
  lib::begin();
  panel::begin();
  boot::begin();
  ui::address = [] { return home::up ? home::address() : WiFi.softAPIP().toString(); };
  ui::begin();
  web::begin();
  libweb::begin();
  fwupdate::begin(http);
  http.begin();
  tb::begin();
  ws.onEvent(fromPhone);
  ws.start();
  home::begin();
}

void loop() {
  http.handleClient();
  ws.loop();
  midiio::poll();
  panel::poll();
  boot::poll();
  lib::poll();
  ui::poll();
  web::push();
  tb::poll(ws);
  home::serial(); home::poll(WiFi.softAPgetStationNum() > 0);
  fwupdate::poll(apUp);
  static uint32_t t = 0;
  if (millis() - t > 10000) {
    t = millis();
    Serial.println(String("version ") + fwupdate::VERSION + " in " + fwupdate::slot() + "  midi in " + midiio::nIn + " B out " + midiio::nOut + " B  home " +
                   (home::up ? home::address() : String("-")) + "  up " + String(millis() / 1000) + " s  heap " + String(ESP.getFreeHeap() / 1024) + " KB");
  }
}
