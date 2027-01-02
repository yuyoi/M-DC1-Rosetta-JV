<p align="center"><a href="https://yuyoi.github.io/"><img src="https://yuyoi.github.io/img/rosetta-os-banner.png" width="100%" alt="Rosetta OS, new firmware for old gear: pixel art of the Hex Girl in a dragon hoodie"></a></p>

<p align="center"><a href="https://www.facebook.com/profile.php?id=61598448387037"><img src="https://img.shields.io/badge/Facebook-follow%20Rosetta%20OS-0866FF?logo=facebook&logoColor=white" alt="Follow Rosetta OS on Facebook"></a></p>

# Rosetta JV: the Roland M-DC1 mod (custom firmware + colour screen + patch library)

> **23 December 2026 · JSW (JunkSmith Wizard / [yuyoi](https://github.com/yuyoi))**
>
> Today I made a real M-DC1 play a new chord using four-byte fragments of its original wave ROMs. The voice made 18,000 jumps in about 2.25 seconds. The wave ROMs stayed untouched.
>
> [How the jump list works, hardware measurements and credits](docs/JUMP_LIST.md)
>
> **29 December 2026:** your own sample now plays on the keys, up to 8 voices, built from pieces of Roland's own wave ROM. On the real unit, no extra chip.
>
> [Your own sample on the keys](docs/SAMPLES_ON_THE_KEYS.md)

![Rosetta JV-C: the Roland M-DC1 closed up, colour screen in the display window](docs/unit_closed.jpg)

![The colour screen close up](docs/screen_closeup.jpg)

*The real unit closed up on 25 December 2026: our ROM in the socket, the ESP32-S3 colour screen in the display window, the antenna in.*

![Rosetta JV-C in the rack, top slot](docs/unit_rack.jpg)

*And in the rack the same day, top slot.*

![The same unit with the lid off](docs/unit.jpg)

*Two days earlier, with the lid off.*

**Roland M-DC1 / MDC1 Dance module** mod. New code in the firmware chip and an ESP32-S3 inside the case, so the module gets a
colour screen, a patch library and sound editing on its own buttons.

> **Work in progress.** The status table says what runs on a real unit and what is only tested on the PC. Keep your original chip.

![Every screen](docs/screens.png)

*Drawn by the real ESP code on the PC. The patch names are made up.*

> **Made by JunkSmithWizard (JSW) together with Claude (Anthropic's AI).** Claude did the reverse engineering, the firmware, the
> emulator and the tests. JSW pulled and dumped the ROM, cut the panel, picked the parts and the look, and does the hardware.

**Legal:** no Roland code or ROM data in this repo. You dump your own chip and the tools patch it on your PC. Don't share dumps
or builds, share this repo.

## Status

| What | Status |
|---|---|
| New sounds from Roland's own ROM bytes ([jump list](docs/JUMP_LIST.md)) | **real unit**, one voice, firmware paused |
| [Your own sample on the keys](docs/SAMPLES_ON_THE_KEYS.md), 8 voices (28 in a rougher mode), next to Roland's own sounds | **real unit**, under 1 small click per 100 notes in short tests |
| Grain effects on a sample: stutter, freeze, back, mix | **real unit**, tested over the same socket the phone buttons use |
| Phone pages: 16 pads (`/pads`), TB-style bass line (`/tb`) | **real unit** |
| Phone page: parts around you (`/space`) | its messages run on the **real unit**, the page itself not tried on a phone yet |
| The sample comes back after a power-up | the ESP loads it from its own disk: **real unit**. The patch settings that go with it: not tested with a real power cycle yet |
| [Rosetta SAM Artificial Wave Synthesis](docs/SAM_WAVETABLE.md), the first form: a seagull as the wave of a normal patch | **real unit**, in the ROM we burned on 25 December |
| Our ROM in the IC10 socket, ESP32 talking to it over the MIDI lines | **real unit** |
| Fast link, 312500 baud both ways (MIDI is 31250) | **real unit**, about 21 KB/s, no damaged block |
| Copying the 10 MB of wave ROM over MIDI (`tools/dump_waves.py`) | **real unit** |
| Streaming a sound from the ESP into a voice (`tools/play.py`) | **real unit** took every byte. Not listened to yet |
| Colour screen in the front panel | **real unit** shows the start picture, the menus are tested on the PC |
| ESP updates over Wi-Fi | **real unit** |
| The ESP takes over the 11 buttons and LEDs, the stock panel comes back if the ESP goes quiet | emulator |
| Patch library: import JV-80 / JV-880 `.syx` and `.mid`, export, save from the unit | emulator, only with made-up patches |
| The M-DC1 is a JV inside: answers JV-880 SysEx (model 46h), takes whole patches, 7 parts + rhythm | emulator |
| What the sound edits do to the sound | not listened to yet |

JV patches load, but they play the M-DC1's own waves, so they won't sound like the JV.

## Potential mods

- [A Pico 2 as a wave ROM](docs/PICO_WAVE_SLOT.md) on one of the two empty wave ROM footprints: own sounds from RAM, Roland's ROMs stay in. **Idea only, nothing built or measured.**

## Parts

- ESP32-S3 with 16 MB flash and 8 MB PSRAM (N16R8)
- 2.79" 428x142 colour bar screen, NV3007, SPI
- An EPROM for IC10: AM27C4096, DIP-40

![Screen wiring](docs/wiring_screen.png)

## Build

1. Read your own IC10 (AM27C4096, DIP-40), swap the bytes of every 16-bit word and save it as `dumps/mdc1_ic10_be.bin`.
2. `python tools/build_backend.py` writes `build/mdc1_backend_t48.bin`, ready to burn. It stops if your ROM isn't the version it knows. To play your own samples, burn the bigger ROM from [this page](docs/SAMPLES_ON_THE_KEYS.md#try-it) instead.
3. ESP: install LovyanGFX and arduinoWebSockets, then `firmware/mdc1_panel/build.ps1 -Port COMx`. Hold BOOT the first time.
4. Later updates go over Wi-Fi at `/update`. `tools/home_wifi.ps1` puts the panel on your house Wi-Fi.

The panel's own Wi-Fi is open: anyone in range can join it and update the ESP. Set `WIFI_PASS` in `config.h` to lock it.

## Try it without the hardware

Needs your own dump, LLVM and LovyanGFX.

- `python tools/esp_sim.py`: ESP and M-DC1 together, page at http://127.0.0.1:8099
- `python tools/test_screen.py`, `tools/test_library.py`, `tools/test_panel.py`, `tools/test_fast.py`, `tools/test_jumps.py`: the tests

More: [your own sample on the keys](docs/SAMPLES_ON_THE_KEYS.md), [the jump list](docs/JUMP_LIST.md), [Rosetta SAM Artificial Wave Synthesis](docs/SAM_WAVETABLE.md), [what's inside the firmware](docs/FINDINGS.md), [the emulator](docs/EMU_NOTES.md), [third party](THIRD_PARTY.md). MIT licence.
