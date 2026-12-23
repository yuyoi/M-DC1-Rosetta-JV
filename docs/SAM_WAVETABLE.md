# Rosetta SAM Artificial Wave Synthesis

**SAM = Small Audio Model.** Named by JSW (JunkSmith Wizard / [yuyoi](https://github.com/yuyoi)) on 23 December 2026. First called the SAM Wavetable technique, because the chip ends up playing a wavetable that a small model picked.

**Status: experiment passed in the emulator.** That means a CPU emulator of the M-DC1 running our ROM, wired to a software model of the sound chip. It has not run on a real unit yet.

## The idea

The [jump list](JUMP_LIST.md) plays any sound from Roland's own ROM bytes, but the CPU has to feed every jump. That is about 4 voices.

SAM Artificial Wave Synthesis gives up the exact copy and gets all the voices back:

1. **A free loop.** A stretch of wave ROM whose steps add up to zero. A voice that loops over it ends every lap exactly where it began, so the chip circles in it by itself. No CPU.
2. **A book of them.** One 10 MB set of wave ROMs holds about 2000 to 3000 free loops per bank for every length we counted. For lengths 97 to 145 that is 1.1 million.
3. **A small model on the PC** picks the loops whose harmonics fit the sound you want, step by step. The ROM is the vocabulary, the sound is a short row of picks.
4. **The firmware** only points a new voice at its loop. Roland's own code does pitch, envelope, filter and effects, as for any wave.

## What was checked

| Check | Where | Result |
|---|---|---|
| 28 voices, 28 different free loops (37 to 1024 long), 2 s, nobody touches the chip after key-on | chip model | no drift, 0 chip writes |
| 28 voices each walk through a row of loops, a new loop every 18 ms, the CPU side only looks once a millisecond | chip model | 4640 changes in 3 s, no voice left its path, no level moved. Also clean at 5 ms |
| 28 keys hit at the same instant on the whole M-DC1, loop 128 long | emulator | 28 voices in the loop, none wandered |
| 21 high keys, loop 37 long (pitch well above 1) | emulator | 21 of 21 clean |
| 24 keys 12 ms apart next to a busy 9-channel pattern of Roland's own notes | emulator | 25 notes of ours, up to 20 at once, none wandered |

Cost in the firmware: about 20 instructions once per note (`loops=` in `tools/build_keys.py`), nothing afterwards.

## How close the sound gets

PC only, four made-up instruments at 220 Hz (filter sweep, vowels, pluck, organ), 48 harmonics. The number is signal over error of the harmonics. `tools/sam_wavetable.py` prints it.

| Loops per key | Keys at once | One loop length (22357 loops) | Lengths 97 to 145 (1.1 million loops) |
|---|---|---|---|
| 1 | 28 | 6 to 8 dB | 8 to 11 dB |
| 4 | 7 | 10 to 13 dB | 15 to 18 dB |
| 4, each step with its own level | 7 | 11 to 14 dB | 16 to 21 dB |

So today it is the same family of sound, not the sample. The jump list is 28 to 38 dB, on about 4 voices.

## First real sound: a seagull

A public domain herring gull call (Wikimedia Commons, 3.7 s) was turned into a row of free loops and played by one voice of the chip model. A script stood in for the CPU and only acted once a millisecond.

| | |
|---|---|
| Loop changes | 302 in 3.7 s, a new loop about every 9 ms |
| Voice left its path, or its level moved | never |
| Chip bytes written | about 1150 a second per voice |
| Match against the recording, in heard bands | 8.4 dB |

It is clearly rough, but it is that gull's cry: the pitch and the loudness follow the recording, the tone colour comes from Roland's ROM.

Three rules this turned up:

- **A voice stays in one bank.** The bank is part of the address and cannot change at a jump. That costs about 2 dB.
- **Two loops in a row must not overlap** (except: same end, or same start), or the CPU cannot tell from the address when the voice has jumped.
- **Extra voices per key do not add up on the chip yet.** The table above adds the loops in phase. On the chip model the phases walk apart, and 2 or 4 voices matched no better than 1 (8.3 and 8.1 dB). The 4-loop rows of that table are PC arithmetic only, until the voices are kept in step.

## It runs on the real unit

The same seagull, on the real M-DC1, no ROM burn: 422 bytes of code and a table of 408 loop rows go into the unit's RAM over MIDI, one byte starts it, and voice 27 walks through 299 free loops of Roland's own wave ROM for 3.6 seconds. It is the gull. 8 plays out of 8 ran to the end.

One thing the real chip does that the chip model does not: right after a new loop address is written, the address read-back can still show that written value. The first version believed it, moved the end too early, and the voice ran off (2 plays out of 5 stopped early). The fix: wait about 100 microseconds after the write, 50 between asking and reading, and believe it only when two looks in a row agree.

## Not done yet

- Nothing of this on a real M-DC1.
- Tuning: a loop of length L sounds at (sample rate / L) Hz at pitch 1, and the patch has to be tuned to that.
- Pitch bend and vibrato on a free loop. Keys above the marker wave's key zone.
- Walking through a row of loops from the firmware (so far only in the chip model, driven by a script).
- Real recordings as targets. An exact attack from the jump list in front of the loops.
- More from the chip model, not tried on hardware: the chip can fade a voice by itself and restart a silent voice with one write. That would let two voices take turns and crossfade from loop to loop.

## Try it

You need your own copy of the wave ROMs (`tools/dump_waves.py`).

```
python tools/sam_wavetable.py 128 128
python tools/sam_wavetable.py 97 145 out.wav
```

The chip model used for the checks is somebody else's work under a non-commercial licence, so the chip-level tests are not in this repo.

**Who did what:** JSW asked for full polyphony, called it "a really fast wave sequencer and a translation layer" before it existed, and named it. Claude (Anthropic's AI) found the free loops, wrote the search and the firmware hook and ran the checks.
