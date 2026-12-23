# Rosetta JV: the Roland M-DC1 mod (custom firmware + colour screen + patch library)

> **23 December 2026 · JSW (JunkSmith Wizard / [yuyoi](https://github.com/yuyoi))**
>
> Today I made a real M-DC1 play a new chord using four-byte fragments of its original wave ROMs. The voice made 18,000 jumps in about 2.25 seconds. The wave ROMs stayed untouched.
>
> [How the jump list works, hardware measurements and credits](docs/JUMP_LIST.md)

![Rosetta JV-C on a real Roland M-DC1](docs/unit.jpg)

*A real M-DC1 with our ROM in the socket and the ESP32-S3 screen in the window, 23 December 2026.*

**Roland M-DC1 / MDC1 Dance module** mod. New code in the firmware chip and an ESP32-S3 inside the case, so the module gets a
colour screen, a patch library and sound editing on its own buttons.

> **Work in progress.** The jump-list demonstration used one voice with normal firmware playback paused. The installation notes below describe an earlier build. Keep your original chip.

![Every screen](docs/screens.png)

*Drawn by the real ESP code on the PC. The patch names are made up.*

> **Made by JunkSmithWizard (JSW) together with Claude (Anthropic's AI).** Claude did the reverse engineering, the firmware, the
> emulator and the tests. JSW pulled and dumped the ROM, cut the panel, picked the parts and the look, and does the hardware.

**Legal:** no Roland code or ROM data in this repo. You dump your own chip and the tools patch it on your PC. Don't share dumps
or builds, share this repo.

## Status

| What | Status |
|---|---|
| The M-DC1 is a JV inside: answers JV-880 SysEx (model 46h), takes whole patches, 7 parts + rhythm | emulator |
| Patched ROM: the ESP gets the 11 buttons and LEDs over MIDI. If the ESP goes quiet, the stock panel comes back after about 5 s | emulator |
| Patch library: banks on the ESP, import JV-80 / JV-880 `.syx` and `.mid`, export, save from the unit | emulator, only with made-up patches |
| Colour screen: patch list, menus, sound editing with drawn filter and envelopes, 4 colour sets | simulated on the PC |
| Phone page over Wi-Fi: library, button setup, MIDI log | simulated on the PC |
| What the edits do to the **sound** | not known, the emulator makes no sound |
| Wiring the ESP to the unit's MIDI | planned, not tried ([docs/FINDINGS.md](docs/FINDINGS.md), last lines). It needs ESP TX inverted, which the firmware doesn't do yet |
| Copying the wave ROMs over MIDI (`tools/dump_waves.py`) | written, never run on a unit |

JV patches load, but they play the M-DC1's own waves, so they won't sound like the JV.

## Parts

- ESP32-S3 with 16 MB flash and 8 MB PSRAM (N16R8)
- 2.79" 428x142 colour bar screen, NV3007, SPI
- An EPROM for IC10: AM27C4096, DIP-40

![Screen wiring](docs/wiring_screen.png)

## Build

1. Read your own IC10 (AM27C4096, DIP-40), swap the bytes of every 16-bit word and save it as `dumps/mdc1_ic10_be.bin`.
2. `python tools/build_backend.py` writes `build/mdc1_backend_t48.bin`, ready to burn. It stops if your ROM isn't the version it knows.
3. ESP: install LovyanGFX and arduinoWebSockets, then `firmware/mdc1_panel/build.ps1 -Port COMx`. Hold BOOT the first time.

The panel's own Wi-Fi is open. Set `WIFI_PASS` in `config.h` to lock it.

## Try it without the hardware

Needs your own dump, LLVM and LovyanGFX.

- `python tools/esp_sim.py`: ESP and M-DC1 together, page at http://127.0.0.1:8099
- `python tools/test_screen.py`, `tools/test_library.py`, `tools/test_panel.py`: the tests

More: [what's inside the firmware](docs/FINDINGS.md), [the emulator](docs/EMU_NOTES.md), [third party](THIRD_PARTY.md). MIT licence.
