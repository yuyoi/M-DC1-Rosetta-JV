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
#include "ui.h"
#include "home.h"
#include "fwupdate.h"
#include "web.h"
#include "libweb.h"

#if ARDUINO_RUNNING_CORE != 0
#error "Build with LoopCore=0 (use build.ps1)"
#endif

WebServer http(80);
Phones ws(81);
static bool apUp = false;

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
  ui::address = [] { return home::up ? home::address() : WiFi.softAPIP().toString(); };
  ui::begin();
  web::begin();
  libweb::begin();
  fwupdate::begin(http);
  http.begin();
  ws.start();
  home::begin();
}

void loop() {
  http.handleClient();
  ws.loop();
  midiio::poll();
  panel::poll();
  lib::poll();
  ui::poll();
  web::push();
  home::serial(); home::poll(WiFi.softAPgetStationNum() > 0);
  fwupdate::poll(apUp);
  static uint32_t t = 0;
  if (millis() - t > 10000) {
    t = millis();
    Serial.println(String("version ") + fwupdate::VERSION + " in " + fwupdate::slot() + "  midi in " + midiio::nIn + " B out " + midiio::nOut + " B  home " +
                   (home::up ? home::address() : String("-")) + "  up " + String(millis() / 1000) + " s  heap " + String(ESP.getFreeHeap() / 1024) + " KB");
  }
}
