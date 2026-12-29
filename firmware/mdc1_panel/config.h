// M-DC1 panel: pins and settings. Board: ESP32-S3 N16R8 (an external-antenna module or a U.FL socket on the board).
#pragma once
#include <Arduino.h>

// ---- MIDI to and from the M-DC1: UART1 at 31250 baud, 3.3 V signals.
// Inside the unit they share ground, so no opto. Plan, not measured or tried yet: docs/FINDINGS.md, MIDI ON THE JACK BOARD.
#define PIN_MIDI_RX   4
#define PIN_MIDI_TX   5
#define MIDI_TX_INVERT false  // false = through a Schottky diode (or straight), true = through an NPN transistor, which flips the signal
#define MIDI_GAP_MS   25      // quiet time between two messages we send: the JV family drops SysEx that comes faster

// ---- the empty wave ROM slot IC1 (docs/wiring_one_byte.png). Half one: only the select, through 1k / 2.2k. Not soldered yet.
#define PIN_SLOT_SEL  16
#define PIN_SLOT_TEST 17      // nothing connected: /slot?test=1 makes its own pulses here to check the listener

// ---- colour screen: same pins as the S2000 panel, so the same ribbon and screen drivers carry over.
#define PIN_TFT_SDA   13
#define PIN_TFT_SCL   14
#define PIN_TFT_CS    10
#define PIN_TFT_DC    11
#define PIN_TFT_RST   12
#define PIN_TFT_BL    9
#define TFT_HZ        40000000    // 20000000 if the wires are long
#define TFT_ROTATION  1       // 1 or 3: which way up it sits in the panel
#define TFT_INVERT    false
#define TFT_RGB       true
#define TFT_BRIGHT    200     // 0-255

// ---- Wi-Fi: the ESP makes its own network, open http://192.168.4.1 on the phone. The house router goes in over USB serial (home.h).
#define WIFI_NAME     "MDC1"
#define WIFI_PASS     ""      // "" = open network. 8+ characters to lock it
