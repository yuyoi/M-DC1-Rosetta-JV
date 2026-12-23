# Reconstructing sound from the Roland M-DC1’s factory wave ROMs

**Created and demonstrated on hardware on 23 December 2026 by JSW (JunkSmith Wizard / [yuyoi](https://github.com/yuyoi)), Rosetta JV-C.**

I wanted to make my M-DC1 play a sound of my choosing without adding sample RAM, replacing the wave ROMs or driving their data bus. On 23 December I got a chord playing on the real instrument using a list of addresses. The test used the Rosetta program ROM and an ESP32 to load test code into RAM. No new connection to the wave bus was needed.

## What makes the jump possible

The TC6116 sound chip adds successive waveform steps to a running sum. The crucial observation is that **the sum survives a jump from a voice’s end address to its loop address**. That lets a fragment elsewhere in the ROM continue the waveform where the previous fragment left off.

1. On a PC, decode the steps in a factory wave bank and index candidate four-byte fragments. Keep each fragment within a single 16-byte block because those steps share an exponent.
2. Starting from the current running sum, score each candidate against the next four target samples. Give the final sample extra weight. Carry the actual ending sum into the next search, so the next choice can correct accumulated error.
3. Store the selected addresses in order. For a repeating sound, choose the ending so the sum returns to its starting value.
4. During playback the Roland CPU programs the voice’s next loop destination and end point. Wait for the jump before moving the end point forward. Moving it too early can let the voice run past the intended fragment.

## First hardware demonstration

| Measurement | Result |
|---|---|
| Instrument | Roland M-DC1 with Rosetta JV-C |
| Playback | One voice at normal pitch, normal firmware playback paused |
| Jump sequence | 18,000 jumps in approximately 2.25 seconds |
| Sampled voice positions | 300 of 300 matched the intended fragment |
| Accumulator readback | 297 of 300 matched exactly. All 300 matched in the low 16 bits. |

These checks compare the chip with the prepared jump list. The list approximates the source audio. The looped chord scored about 25 dB signal-to-noise in the PC reconstruction. The hardware readback does not measure analog audio quality.

## Project credits

JSW proposed using the CPU and existing waveform data to avoid extra bus wiring, modified the instrument and directed the hardware experiment. Claude assisted with developing the jump-list algorithm, writing the search and playback code, and running the checks.

This entry records the date and scope of the Rosetta demonstration. Keyboard-triggered polyphony and simultaneous playback with ordinary Roland notes are separate milestones.

---

## 23 December 2026, evening: played from the keys, in the emulator

**Scope: an emulator of the M-DC1's CPU plus a software model of the sound chip. Not burned, not run and not heard on a real unit.**

`tools/build_keys.py` puts a small engine (about 2.9 KB) into the program ROM:

1. A patch uses a "marker" wave. Roland's firmware starts the voice as always, so pitch, filter, envelope and pan stay Roland's.
2. A hook at the voice start points that voice at a jump list instead of the marker wave.
3. A timer interrupt wakes just after each jump and writes the new end point and the next destination. It counts along from the pitch and looks at the chip every fourth jump.
4. A voice that ran past its fragment gets a new end point a few samples ahead and jumps on from there: a click, not a dead note.

| Emulator check | Result |
|---|---|
| 8 test cases, 1 to 4 voices, some next to a busy 9-channel pattern of Roland's own notes | 0 lost voices, 0 wrong running sums |
| The same with the CPU 14 % and 29 % slower than assumed, and at both possible chip rates (32000 / 33103 Hz) | 0 lost, 0 wrong |
| CPU 57 % slower than assumed | voices slip, every slip is caught |
| CPU cost | about 16 % a voice at normal pitch with 8-sample fragments |
| One key | sound within about 5 ms |
| Four keys hit together | about 65 % CPU, the sound comes about 110 ms late |

Not known until it runs on the unit: the chip's real sample rate (32000 or 33103 Hz, the engine has to be told), the real speed of the CPU, and whether a real boot behaves like the saved boot the tests start from. The search that makes the lists for the keys, and the tests, lean on a chip model that is not ours to ship, so they are not in this repo.

## More detail on the jump list

Quality on the PC, signal over noise, chords / drums, peak at 0.1 of full scale (where Roland's own waves sit):

| Bytes per fragment | dB |
|---|---|
| 2 | 57 / 51 |
| 3 | 44 (chords only) |
| 4 | 38 / 30 |
| 8 | 28 / 19 |

- Shorter fragments sound better and cost more CPU time.
- The bank matters: the same chord got 28 dB from bank 0 and 39 dB from bank 8.
- Louder is worse: at 0.3 of full scale the quality drops to 16-23 dB.
- Room: about 24 KB for a second of sound. The program ROM has about 410 KB free.
- Other synths with this sound chip: not tried.

To try it you need an M-DC1 with this project's ROM and ESP32, and your own copy of the wave ROMs (`tools/dump_waves.py`):

```
python tools/jump_list.py chord dumps/chord.npy
python tools/test_jumps.py                            # emulator
python tools/jump_play.py 192.168.4.1 dumps/chord.npy  # the real one, mind the volume
python tools/jump_list.py sound.wav out.npy           # your own sound, writes a preview .wav
```

A list holds addresses only, no Roland data.
