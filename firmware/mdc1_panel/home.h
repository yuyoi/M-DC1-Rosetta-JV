// The house router, next to the panel's own network. Logins live in the ESP's settings memory, never in the code.
// Set over USB serial: home<TAB>1 or 2<TAB>name<TAB>password   ("home<TAB>clear" forgets both)
// or without typing a login: home<TAB>wps, then press the WPS button on the router
#pragma once
#include <WiFi.h>
#include <ESPmDNS.h>
#include <Preferences.h>
#include <esp_wifi.h>
#include <esp_wps.h>

namespace home {
static String ssid[2], pass[2]; static int at = 0, tried = 0;
static bool up = false, trying = false; static uint32_t since = 0;

static void load() {
  Preferences p; p.begin("home", true);
  for (int i = 0; i < 2; i++) { ssid[i] = p.getString(i ? "s1" : "s0", ""); pass[i] = p.getString(i ? "p1" : "p0", ""); }
  p.end();
}
static bool any() { return ssid[0].length() || ssid[1].length(); }
static void connect() {
  if (!ssid[at].length()) at ^= 1;
  trying = true; since = millis(); tried++;
  WiFi.begin(ssid[at].c_str(), pass[at].c_str());
}
// The router's WPS button. The events come from another task, so they only leave a note for poll().
static volatile int wpsSays = 0; static uint32_t wpsAt = 0;   // 1 = got a login, 2 = nothing yet, ask again; wpsAt = when it began, 0 = off
constexpr uint32_t WPS_MS = 20 * 60 * 1000;
static void wpsStop() { esp_wifi_wps_disable(); wpsSays = 0; }
static bool wpsGo() {
  esp_wps_config_t c = WPS_CONFIG_INIT_DEFAULT(WPS_TYPE_PBC); strlcpy(c.factory_info.device_name, "MDC1", sizeof c.factory_info.device_name);
  wpsSays = 0; esp_err_t e = esp_wifi_wps_enable(&c); if (e == ESP_OK) e = esp_wifi_wps_start(0);
  if (e != ESP_OK) { Serial.printf("home: wps did not start (%s)\n", esp_err_to_name(e)); esp_wifi_wps_disable(); }
  return e == ESP_OK;
}
static void wps() {
  if (wpsAt) wpsStop();
  WiFi.disconnect(false); up = trying = false; delay(100); wpsAt = millis() ? millis() : 1;
  if (wpsGo()) Serial.println("home: press the WPS button on the router"); else wpsAt = 0;
}
static bool wpsPoll() {                              // true = busy with it
  if (!wpsAt) return false;
  if (wpsSays == 1) {
    wpsStop(); wpsAt = 0; wifi_config_t c = {};
    if (esp_wifi_get_config(WIFI_IF_STA, &c) != ESP_OK || !c.sta.ssid[0]) { Serial.println("home: wps gave no network"); return false; }
    char s[33] = {}, k[65] = {}; memcpy(s, c.sta.ssid, 32); memcpy(k, c.sta.password, 64);
    Preferences p; p.begin("home", false); p.putString("s0", s); p.putString("p0", k); p.end();
    Serial.println("home: wps ok, network 1 saved"); load(); tried = 0; at = 0; connect(); return false;
  }
  if (millis() - wpsAt > WPS_MS) { wpsStop(); wpsAt = 0; Serial.println("home: wps gave up"); return false; }
  if (wpsSays == 2) { wpsStop(); delay(50); if (!wpsGo()) wpsAt = 0; else Serial.println("home: still waiting for the WPS button"); }
  return true;
}

static void begin() {                                // after softAP
  WiFi.onEvent([](arduino_event_id_t e) {
    if (e == ARDUINO_EVENT_WPS_ER_SUCCESS) wpsSays = 1;
    else if (e == ARDUINO_EVENT_WPS_ER_FAILED || e == ARDUINO_EVENT_WPS_ER_TIMEOUT || e == ARDUINO_EVENT_WPS_ER_PBC_OVERLAP) wpsSays = 2;
  });
  WiFi.setAutoReconnect(false);                      // its endless scanning would make the phone's notes stutter
  if (any()) connect();
}
static String address() { return up ? WiFi.localIP().toString() : String(""); }

static void poll(bool phoneOn) {
  if (wpsPoll() || !any()) return;
  bool now = WiFi.status() == WL_CONNECTED;
  if (now && !up) {
    up = true; trying = false; tried = 0;
    MDNS.end(); MDNS.begin("mdc1"); MDNS.addService("http", "tcp", 80);
    Serial.println("home: connected, http://" + address() + "  http://mdc1.local");
  }
  if (!now && up) { up = false; trying = false; since = millis(); Serial.println("home: lost"); }
  if (!now && trying && millis() - since > 12000) {
    Serial.printf("home: network %d did not answer (status %d)\n", at + 1, (int)WiFi.status());
    WiFi.disconnect(false); trying = false; since = millis();
    if (tried < 2) { at ^= 1; connect(); }
  }
  if (!now && !trying && millis() - since > 60000 && !phoneOn) { tried = 0; at = 0; connect(); }
}

// The same from the web page (/home in web.h): the login is typed there by the owner, or the WPS button is used.
static void set(int n, const String& name, const String& key) {
  Preferences p; p.begin("home", false); p.putString(n ? "s1" : "s0", name); p.putString(n ? "p1" : "p0", key); p.end();
  if (wpsAt) { wpsStop(); wpsAt = 0; }
  load(); up = false; tried = 0; at = 0; WiFi.disconnect(false); if (any()) connect();
}
static void forget() {
  Preferences p; p.begin("home", false); p.clear(); p.end();
  if (wpsAt) { wpsStop(); wpsAt = 0; }
  load(); up = trying = false; WiFi.disconnect(false);
}
static String state() {                              // one line, no login in it
  if (wpsAt) return "waiting for the WPS button on the router";
  if (up) return String("on ") + WiFi.SSID() + ", " + address() + ", signal " + WiFi.RSSI() + " dBm, channel " + WiFi.channel();
  if (trying) return String("joining ") + ssid[at];
  return any() ? String("not joined (") + ssid[at] + ")" : String("no router set");
}
static String scan() {                               // what this antenna hears: name, signal, channel. About 2 s, the panel's own network may stutter
  if (wpsAt || trying) return "busy joining, try again in a moment\n";
  int n = WiFi.scanNetworks(false, false, false, 120); String s;
  if (n < 0) return String("scan failed (") + n + ")\n";
  for (int i = 0; i < n; i++) s += WiFi.SSID(i) + "\t" + WiFi.RSSI(i) + " dBm\tchannel " + WiFi.channel(i) + "\n";
  WiFi.scanDelete(); return n ? s : String("nothing heard\n");
}

static void serial() {
  static String line;
  while (Serial.available()) {
    char c = Serial.read();
    if (c != '\n') { if (c != '\r' && line.length() < 160) line += c; continue; }
    if (line == "home\twps") wps();
    else if (line.startsWith("home\t")) {
      Preferences p; p.begin("home", false);
      int a = line.indexOf('\t', 5), b = a < 0 ? -1 : line.indexOf('\t', a + 1);
      if (line == "home\tclear") { p.clear(); Serial.println("home: forgotten"); }
      else if (b > 0 && (line[5] == '1' || line[5] == '2')) {
        bool two = line[5] == '2';
        p.putString(two ? "s1" : "s0", line.substring(a + 1, b)); p.putString(two ? "p1" : "p0", line.substring(b + 1));
        Serial.printf("home: network %d saved\n", two ? 2 : 1);
      } else Serial.println("home: not understood");
      p.end(); load(); up = false; tried = 0; at = 0; WiFi.disconnect(false); if (any()) connect();
    }
    line = "";
  }
}
}
