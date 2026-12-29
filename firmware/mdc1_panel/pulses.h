// Fast pulses on one pin, two ways at once: the pulse counter (80 MHz hardware, misses nothing longer than about 25 ns) and the time of every change (the CPU looks
// about every 40 ns, with interrupts off for a few ms). The two must agree, or pulses are too short for the second one.
#pragma once
#include <Arduino.h>
#include <driver/pulse_cnt.h>
#include <driver/dedic_gpio.h>
#include <hal/dedic_gpio_cpu_ll.h>

namespace pulses {
constexpr int MOST = 4096;
static pcnt_unit_handle_t unit = nullptr; static pcnt_channel_handle_t ch = nullptr; static dedic_gpio_bundle_handle_t eye = nullptr; static uint32_t bit = 0; static int made = -1;
static void close() {
  if (unit) { pcnt_unit_stop(unit); pcnt_unit_disable(unit); if (ch) pcnt_del_channel(ch); pcnt_del_unit(unit); } unit = nullptr; ch = nullptr;
  if (eye) dedic_gpio_del_bundle(eye); eye = nullptr; if (made >= 0) { ledcDetach(made); pinMode(made, INPUT); made = -1; }
}
static bool open(int pin, bool test) {                             // test = the pin makes 1 MHz itself, low for 7/8 of the time: 125 ns pulses
  close(); pinMode(pin, INPUT);
  if (test) { if (!ledcAttach(pin, 1000000, 6)) return false; ledcWrite(pin, 8); made = pin; gpio_input_enable((gpio_num_t)pin); }
  pcnt_unit_config_t u = {}; u.low_limit = -1; u.high_limit = 32767; pcnt_chan_config_t c = {}; c.edge_gpio_num = pin; c.level_gpio_num = -1;
  int g[1] = {pin}; dedic_gpio_bundle_config_t d = {}; d.gpio_array = g; d.array_size = 1; d.flags.in_en = 1; uint32_t off = 0;
  if (pcnt_new_unit(&u, &unit) != ESP_OK || pcnt_new_channel(unit, &c, &ch) != ESP_OK || pcnt_channel_set_edge_action(ch, PCNT_CHANNEL_EDGE_ACTION_HOLD, PCNT_CHANNEL_EDGE_ACTION_INCREASE) != ESP_OK ||
      pcnt_unit_enable(unit) != ESP_OK || pcnt_unit_clear_count(unit) != ESP_OK || pcnt_unit_start(unit) != ESP_OK || dedic_gpio_new_bundle(&d, &eye) != ESP_OK || dedic_gpio_get_in_offset(eye, &off) != ESP_OK) { close(); return false; }
  bit = 1u << off; return true;
}
static void clear() { pcnt_unit_clear_count(unit); }
static int count() { int v = 0; pcnt_unit_get_count(unit, &v); return v; }      // falling edges: selected = low
static int IRAM_ATTR look(uint32_t* t, uint32_t cycles, uint32_t& first) {
  uint32_t t0 = esp_cpu_get_cycle_count(), now, v, last = dedic_gpio_cpu_ll_read_in() & bit; int n = 0; first = last;
  while (n < MOST && (now = esp_cpu_get_cycle_count() - t0) < cycles) if ((v = dedic_gpio_cpu_ll_read_in() & bit) != last) { t[n++] = now; last = v; }
  return n;
}
static int watch(uint32_t* t, int us, bool& high, int& c) {
  uint32_t mhz = getCpuFrequencyMhz(), first; look(t, 20 * mhz, first);          // once for the cache
  static portMUX_TYPE m = portMUX_INITIALIZER_UNLOCKED; portENTER_CRITICAL(&m); pcnt_unit_clear_count(unit); int n = look(t, (uint32_t)us * mhz, first); pcnt_unit_get_count(unit, &c); portEXIT_CRITICAL(&m);
  for (int i = 0; i < n; i++) t[i] = (uint64_t)t[i] * 1000 / mhz;
  high = first != 0; return n;
}
}  // namespace pulses
