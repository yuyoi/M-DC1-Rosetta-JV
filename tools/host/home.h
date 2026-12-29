// Stand-in for the house router part: no Wi-Fi on the PC.
#pragma once
#include <Arduino.h>
struct WiFiShim { int softAPgetStationNum() { return 0; } }; inline WiFiShim WiFi;
namespace home {
inline String said = "no router set"; inline bool up = false;
static String state() { return said; } static String scan() { return "nothing heard\n"; } static String address() { return "127.0.0.1"; }
static void wps() { said = "waiting for the WPS button on the router"; } static void forget() { said = "no router set"; } static void set(int, const String& n, const String&) { said = String("joining ") + n; }
}
