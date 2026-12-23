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
