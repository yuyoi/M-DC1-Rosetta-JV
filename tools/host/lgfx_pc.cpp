// LovyanGFX for the PC (compiled on its own: its millis/delay live in a namespace)
#include <lgfx/v1/lgfx_v1.cpp>
#include <lgfx/v1/LGFXBase.cpp>
#include <lgfx/v1/lgfx_fonts.cpp>
#define LGFX_V1_IMPLEMENTATION
#include <lgfx/v1/panel/Panel_Device.inl>
#undef LGFX_V1_IMPLEMENTATION
namespace lgfx { inline namespace v1 { unsigned long millis(void) { return 0; } unsigned long micros(void) { return 0; } void delay(unsigned long) {} void delayMicroseconds(unsigned int) {} void gpio_hi(uint32_t) {} void gpio_lo(uint32_t) {} void pinMode(int_fast16_t, pin_mode_t) {} void lgfxPinMode(int_fast16_t, pin_mode_t) {} bool gpio_in(uint32_t) { return false; } } }
