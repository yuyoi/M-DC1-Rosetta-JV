# Your own sample on the keys, out of Roland's wave ROM

**Runs on the real M-DC1.** No extra chip on the wave bus, no wire to it. The sound chip still only reads Roland's ROMs.

This is the next step of [Rosetta SAM Artificial Wave Synthesis](SAM_WAVETABLE.md) (SAM = Small Audio Model, idea and name by JSW).

## How it works

1. **The PC cuts your sample into pieces of 24 samples** and looks for each piece in the wave ROM: a spot whose steps add up to nearly the same shape. All pieces of one sample lie in one 64 KB stretch, so a piece is 2 bytes.
2. **The list goes into the M-DC1's RAM** over MIDI, about 4 KB for 2 to 3 seconds. The ESP32 keeps a copy and puts it back after a power-up.
3. **The sound chip joins the pieces by itself.** When a voice reaches its end address it jumps to its loop address and carries its level on. Our code only has to write the next end and loop address in time.
4. **Roland's own software does the rest**: keys, pitch, envelope, filter, effects.

The engine is `fx_lab/build_chain.py`. It runs from RAM, so a new version needs no burn. The ROM only has to have our backend and the hooks (`fx_lab/make_r5.py`).

## Voices

| Mode | Sample | Voices | Sound |
|---|---|---|---|
| normal | 16 kHz, pieces of 24 | **8** | good |
| many | 8 kHz, pieces of 24 | 28 | clearly rougher |
| fine | 16 kHz, pieces of 12 | 5 | closest |

Real unit. High keys cost more: 8 keys that all lie between key 60 and 72 leave about 4 sounding. Samples play on keys 36 to 72. Keys 36 to 51 are 16 chop pads that start the sample at different points.

## Clicks

If our code comes too late for a piece, you get a small click. The engine counts them. Real unit, silent test, grain piano, late pieces per 100 notes:

| Playing | 10 voices | 8 voices (now) |
|---|---|---|
| Fast rolls | 1.0 | 0.2 (2 in 915 notes) |
| Chords of 3 to 9 keys | 0.4 | 0 (0 in 641) |
| Rolls + grain buttons | 1.6 | 0.8 (7 in 915) |
| Chords + grain buttons | not measured | 0.8 (4 in 530) |

A 30 minute stress run with 8 voices (real unit, silent; wild pads, rolls, chords, bass line, grain buttons): 92,747 messages, 18,718 notes, no freeze, no lost MIDI byte, 0.9 late pieces per 100 notes. The same kind of run with 10 voices gave 2.7. Fine mode still has about 5 per 100 in rolls and chords.

What helped:
- **Count work, not notes.** A key an octave up needs twice the visits. The cap adds up the speed of every voice.
- **Never hold the interrupts for 320 us.** That is one MIDI byte. Lose one and Roland's software silences everything. The engine looks at the serial port before each voice and steps aside when a byte waits.
- **Fade a voice that is pushed out.** The chip's own level ramp takes it to zero in at most 7.7 ms.

## How close is it?

Made-up electric piano, 16 kHz, pieces of 24: about 16 dB match against the sample (calculated on the PC). Pieces of 12: about 19 dB. It is a copy with a character of its own, not an exact one.

## Grains

`fx_lab/grain_plan.py` cuts the sample into up to 48 grains that all start and end at level 0, so they can play in any order. The buttons on the `/pads` page change the order live: STUTTER, LONG STUT, FREEZE, BACK, MIX. BACK plays the grains in reverse order, not the wave backwards.

## Try it

You need our ROM in IC10, the ESP32 panel on your network, and your own two dumps:
- `dumps/mdc1_ic10_be.bin`: see the build steps in the [README](../README.md)
- `dumps/waves.bin`: `python tools/dump_waves.py http://192.168.4.1 dumps/waves.bin`

Python packages: `numpy`, `scipy`, `websockets`.

1. The ROM, once: `python tools/build_backend.py`, then `python fx_lab/make_r5.py`. Burn `build/mdc1_sam_r5_t48.bin`.
2. Plan a sound: `python fx_lab/grain_plan.py ep build/piano.pkl`. `ep` is a built-in piano, or name a `.wav`. Use `fx_lab/loop_plan.py` for a sound that rings as long as the key is held.
3. Load it. **Set `PLAN` to your file**, then `python fx_lab/live_chainp.py load`. It plays on MIDI channel 3 and on the `/pads` page.

The scripts look for the panel at `mdc1.local`. Set `UNIT=http://ADDRESS` for another address.

- `fx_lab/late_ab.py`: counts late pieces
- `fx_lab/live_load.py`: does the engine keep up?
- `fx_lab/live_release.py`: do notes end when the keys are let go?
- `fx_lab/quiet.py`: puts volumes back after a test you stopped halfway

`fx_lab/gull/` holds the seagull that is in our ROM image, as a list of ROM addresses. No Roland data in it.

## Limits

- One sample at a time, about 2 to 3 seconds.
- Changing the sample takes some seconds.
- Tested on one unit, with one ROM version. The build stops if your ROM is another one.
- The emulator tests for this engine use a model of the sound chip that is not in this repo.
