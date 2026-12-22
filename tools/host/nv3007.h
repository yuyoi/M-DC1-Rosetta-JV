// The PC's stand-in for the screen driver: the picture stays in the sprite, /screen.bmp shows it.
#pragma once
#define LGFX_USE_V1
#include <lgfx/v1/LGFX_Sprite.hpp>
using lgfx::LGFX_Sprite;
struct Screen { bool init() { return true; } void setRotation(int) {} void setBrightness(int) {} void show(LGFX_Sprite&) {} };
