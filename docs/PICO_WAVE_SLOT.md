# Potential mod: a Pico 2 as a wave ROM

**Status: an idea. Nothing is built, soldered or measured.** Idea by JSW (JunkSmith Wizard / [yuyoi](https://github.com/yuyoi)), 29 December 2026.

The M-DC1 board has five 2 MB wave ROMs and **two empty wave ROM footprints** (IC1 and IC2, next to the battery). The sound chip already has address room for them: `A00000` and `C00000` read `FF`.

The plan: a Raspberry Pi Pico 2 (RP2350) on one empty footprint, answering like a wave ROM. Roland's five ROMs stay where they are and keep working. Own sounds load into the Pico's RAM, no burning.

## You don't need a whole ROM

A full 2 MB ROM needs 21 address lines, 8 data lines and a select. That is 30 pins and the Pico 2 brings out 26.

The firmware is ours, so it can stay inside the part the Pico answers. Only decode the lower address lines and fix the rest in firmware:

| Window | Address | Data | Select | Pins |
|---|---|---|---|---|
| **64 KB** | 16 | 8 | 1 | **25 of 26** |
| 128 KB | 17 | 8 | 1 | 26 of 26, none left for loading |
| 256 KB | 18 | 8 | 1 | 27, too many |

The Pico has 520 KB of RAM, so it can hold several 64 KB blocks and swap which one the window shows. The last pin takes the blocks and the swap command from the ESP32.

The same 64 KB shows up again and again across the slot, because the upper address lines are not connected. That does no harm.

## Why it suits SAM

[Rosetta SAM Artificial Wave Synthesis](SAM_WAVETABLE.md) builds a sound out of pieces that already exist in the wave ROMs. Today it has to take what Roland recorded.

With a window of our own, the pieces that are hard to find can be put there on purpose: one hand-picked 64 KB block, shared by many sounds. How much closer the sound gets is not known yet.

Plain samples work too: 64 KB is about 2 seconds of 8-bit sound at the chip's own rate (calculated).

## What has to be true first

1. **Speed.** The Pico must put the byte out in time. A published [SR-JV80 flash card](https://github.com/connorzheng97/srjv) asks for 70 ns or faster on this kind of bus. The M-DC1's real timing has not been measured. The sounds must be served from RAM; the Pico's flash is most likely too slow.
2. **5 V.** The voltage of the wave bus has not been measured. If it is 5 V:
   - Raspberry Pi calls the RP2350 5 V tolerant from chip revision **A4** on. Check the marking on the chip, older Pico 2 boards have A2.
   - The Pico's 3.3 V must be up whenever 5 V is on a pin, or the pin can be damaged.
   - GP26, GP27 and GP28 are the ADC pins and do **not** take 5 V. That leaves 23 pins (GP0-22) for 25 signals, so two address lines need a divider, or use an RP2350B board (48 GPIO).
3. **Off the bus.** The Pico may only drive the data lines while its own slot is selected, also while it starts up. The five ROMs share those lines.
4. **Pinout.** From a photo of the board, not measured: the footprint follows the 44-pin NEC uPD23C16000L, 8-bit wide, pin 12 is the select.
5. **Roland's sample table** is in one of the wave ROMs. SAM gives the chip its addresses directly and doesn't need it. Normal patches on own samples need a firmware change as well.

## First steps

1. Measure on the unit: the voltage on a wave ROM's supply pin, then the select and address timing on a scope.
2. Pico alone on the bench: answer reads from RAM and measure how long it takes.
3. Only if both numbers fit: solder it in with the 64 KB window and play one loop from it.

Others already use the Pico 2 as a ROM in older computers, for example [Pico2ROMEmu](https://hackaday.com/2025/12/06/emulate-roms-at-12mhz-with-pico2-pio).

Sources: [RP2350 A4 and 5 V](https://www.raspberrypi.com/news/rp2350-a4-rp2354-and-a-new-hacking-challenge/), [Pico 2 datasheet](https://datasheets.raspberrypi.com/pico/pico-2-datasheet.pdf). Board facts: [FINDINGS](FINDINGS.md).
