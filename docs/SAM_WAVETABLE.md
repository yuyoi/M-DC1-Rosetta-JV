# Rosetta SAM Artificial Wave Synthesis

**SAM = Small Audio Model.** Named by JSW (JunkSmith Wizard / [yuyoi](https://github.com/yuyoi)) on 23 December 2026. First called the SAM Wavetable technique, because the chip ends up playing a wavetable that a small model picked.

**Status:** one voice plays a seagull on the **real unit** from RAM, no burn. As the wave of a normal patch, played from the keys, 16 at once: **works in the emulator** (a CPU emulator of the M-DC1 running our ROM, wired to a software model of the sound chip), ROM image ready, not burned yet.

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

## The chip says when it jumped

Walking a row of loops needs one thing from the CPU at the right moment: once the voice has jumped into its new loop, the new end has to be written before the lap is over. The first players kept asking the chip where the voice was, which costs CPU for every voice that waits.

The sound chip has a signal for exactly this, the one Roland uses for one-shot samples: it pulls a wire low when a voice reaches its loop address, and a register then names the voice. Checked on the real M-DC1 with a silent test from RAM (no burn, one voice at level zero, interrupts off, the code watches the wire):

- The signal comes when the voice lands in the new loop, 1 to 2 bytes in, and the register names the right voice.
- It comes once per jump, not once per lap. Reading the voice number lets the wire go.
- It works for a new loop that lies **above** the old one. For a loop below, the chip signals at once, long before the jump, so those steps keep the old way.
- One thing the real chip does that the chip model does not: the write that arms the signal again is sometimes lost when it comes straight after the loop-address write (about 4 steps in 10 at some step spacings). With a short wait in between (about 20 microseconds): **136 of 136** steps up gave the signal, with 2 to 60 ms between steps.

Not shown yet: the real interrupt (the test only watched the wire), several voices signalling at once, sound while it happens.

## As the wave of a normal patch (emulator, ROM build ready, not burned yet)

The goal is a SAM wave that you pick like any other wave in a patch, with Roland's filter, envelopes, LFO and effects on top. The ROM build does this now. A marker wave in a tone starts the SAM table on that voice. The key's pitch and the patch's level carry over, the patch's filter can close it further, and normal notes play next to it.

Everything in this part: CPU emulator + chip model, a flat 7 cycles per instruction, the image booted from reset, the seagull, one voice per key. "Match" = 20 heard bands against the recording. **Not on a real unit yet: it needs a burn.**

| Test | Result |
|---|---|
| Key 60, flat patch (filter off, no effects) | match **11.5 dB**, 6.4 % CPU |
| Key 60, the default patch | 11.2 dB |
| 8 keys 60 to 72 | clean, 30 % CPU |
| 8 keys 48 to 60 | clean, 39 % |
| 8 keys 36 to 48 | clean, 49 % |
| 16 keys 43 to 72 | clean, 53 % |
| 2 SAM keys + 2 normal notes | clean, 11 % |

Clean = no voice dropped, no sample played outside a loop of the table, and a voice's running sum has the same range with 8 keys as with one.

The match went 5.2 dB (first ROM build) to 11.5 dB. What moved it:

| Step | Match after |
|---|---|
| First ROM build | 5.2 dB |
| **Pitch.** Roland plays the marker wave 58 cents flat at key 60, so every harmonic sat 3.5 % low. The table now corrects it | 8.2 dB |
| **Short loops.** One period of the sound per loop instead of four, and a pitch finder that reaches 1 kHz | 9.1 dB |
| **A filter per step.** Each row also sets the chip's own voice filter (28 cutoffs x 5 dampings) | 10.9 dB |
| **Closed-loop pick.** For every step the PC plays the 32 best loops in that step's place, with the engine's real timing, and keeps the one that sounds closest | 11.5 dB |

### How a step works now

The chip's own signal does the timing, the CPU never asks where the voice is:

1. The 1 ms tick puts the loop address K bytes before the **end** of the loop the voice is in, and arms the signal.
2. The voice gets there, the chip signals, the handler writes the real new loop.
3. The voice reaches the end and lands on byte 0 of the new loop. The handler writes the new end, pitch, level and filter (in 3 to 5 samples).

If the handler is late, the chip plays the last K + 1 bytes again and leaves then. So the translator only keeps loops whose **last K + 1 bytes sum to zero**: a repeat changes nothing.

### Things the chip does (chip model + Roland's code)

- **Voice filter:** state-variable, per voice. `low += F*band; high = in - low - q*band; band += F*high`, F = target byte / 128, q = damping byte / 64. Order in the chip: loop at full size, then filter, then level.
- **Block rule.** Wave data is 8-bit steps with one exponent per 16-byte block. At pitch above 1 a voice that wraps in the wrong place reads the loop start with the wrong exponent, and its running sum walks off for good (key 72: +2400 a lap). Rule for a loop S..E at up to 4 bytes a sample: `E & 15 >= 3`, and `S & 15 <= 12` or the next block has the same exponent. The book only holds such loops.
- **Effect sends** are not scaled by the pan registers, so quiet steps stayed loud in the reverb. The engine scales them with the row's level.
- **Level bytes:** a straight line down to 3; 1 and 2 are silent.
- **The tick** is 32.0128 chip samples in the emulator, not 32. On the real unit: not measured.

### What gave nothing (measured)

Two voices per key (10.6 dB), gliding levels (10.5), 150 candidates a step, no penalty for changing loop (fit 18 to 20 dB on paper, 9.3 to 10.3 heard).

### Where it stands

Every table variant lands at 11.7 to 11.8 dB on the chip model. About 0.8 dB is lost because a jump can only happen at a lap end, so its time scatters by up to a lap. With perfect loops this method tops out near 13 to 14 dB. It is clearly the gull, with Roland's tone colour, and you can still tell it from the recording.

Limits: 2 octaves under the root is the floor (key 24 drops). One SAM sound, on keys up to 72. The table ends, held notes do not loop yet. About 3 to 6 % CPU a voice in this model.

## One visit per step: the direct jump (emulator)

A step used to take two or three handler visits. Now it takes one. The tick puts the signal point a byte or two before the end of the loop the voice is in. When the chip signals, the handler stops the voice (pitch 0), writes the new loop, end, exponent and live address, sets the running sum to 0 and lets it go. The zero-sum rule for loop ends is no longer needed.

Same image, booted from reset, same model as above:

| Test | Before | Direct jump |
|---|---|---|
| Key 60, flat patch | 11.7 dB, 6.4 % CPU | 11.4 dB, 3.9 % |
| 8 keys 60 to 72 | 30 % | 14 % |
| 8 keys 36 to 48 | 49 % | 16 % |
| 16 keys 43 to 72 | 53 % | 20 % |
| Longest wait from signal to handler | 3.1 ms | 0.35 ms |

All runs clean. The sound is the same, the cost is under half.

## No loops: pieces played once (emulator)

![The gull rebuilt from ROM pieces. Part 1: six thousandths of a second, the recording against what the sound chip played, one colour per piece. Part 2: where the pieces sit in the nine banks of wave ROM. Part 3: the whole call as two sound pictures.](sam_pieces.png)

*Drawn from the emulator run of 25 December 2026, after a first timing fix: length off by 0.02 %, 24 dB in heard bands as it came, 6753 of 6840 pieces exact to the sample.*

JSW asked: "how can we eliminate the loops?" This is the answer. A loop repeats one shape, and a real sound never repeats. So nothing repeats any more.

- A **piece** is 16 bytes of Roland's wave ROM, from any of the 9 banks, played **once**.
- At the end of a piece the CPU puts the voice on the next piece and **sets the running sum** to where the recording is at that moment.
- So a piece only has to have the right shape for 16 samples, and no error piles up. The PC picks every piece (all 9 MB tried for each one).

The wave ROMs are not touched. The pieces are Roland's own bytes, the list of where they are sits in the program ROM.

Emulator + chip model, flat 7 cycles per instruction, the seagull, flat patch. The plan the PC made reads 25.2 dB in 20 heard bands and 18.7 dB on the wave itself. The numbers below are what came out of the chip model **as it played**, nothing laid back in place afterwards:

| | Loops | Pieces played once |
|---|---|---|
| Match, 20 heard bands, key 60, from a real boot of the image | 11.5 dB | **24.3 dB** |
| Match, the wave itself, sample by sample | about 0 dB | about 16 dB with the slipped samples allowed for (best run, none slipped: **18.4 dB**) |
| CPU per voice at key 60 | 3.9 % | 13 % |
| ROM space for the gull (3.6 s) | 6 KB | 56 KB |

6964 pieces, 6964 signals, none dropped, in every run. The length is right to 0.01 %.

Shorter pieces are closer, and cost more CPU (PC plan, wave match): 8 bytes 31 dB, 16 bytes 19 dB, 24 bytes 14 dB, 32 bytes 11 dB. Accuracy is jumps per second.

### What changed on 25 December

**A correction first.** This page said that 6 % of the pieces came late "because Roland's own code holds our interrupt up". That was wrong. Measured, the late pieces came from **our own** 1 ms tick (the voice was still on its list) and from the panel timer routine, which blocked every interrupt while it also ran our backend. Roland's own share is the task switch: about 2 % of the pieces, one sample each.

- A piece voice leaves the tick after its first piece. From there only the chip's own signal works on it.
- The chip's signal gets the top interrupt level, and the panel timer routine no longer blocks it (four small patches in the program ROM).
- The handler looks where the voice stands. Too far or too short against where it should stand, and the next piece is made that much shorter or longer. Time never drifts.
- **A piece that is a whole sample late:** for one sample the voice gets its own pitch plus one byte per byte it is late. The chip walks the late bytes itself and adds them up, so the piece goes on at the right place with the right level. It needs no extra list space.
- The pitch is corrected per key, because every jump holds one sample.

| Run, key 60 voice, 20 heard bands as it played | Match | CPU |
|---|---|---|
| Key 60, one voice | 24.3 dB | 13 % |
| Keys 60 and 67 together | 21 to 22 dB | 33 % |
| Four voices on key 60 | 21.6 to 22.6 dB | 49 % |
| Chord 60 64 67 72 | 12.3 dB | 68 % |

Every key lands within 1 cent alone (keys 48, 60, 67, 72 tried) and within about 3 cents inside the chord. At key-off Roland only turns the level down; the pieces go on to the end of the list.

For comparison, **Roland's own waves**: 1 key (3 voices) and 4 keys (12 voices) both come out 99.95 to 100 % exact against the wave ROM. The chip walks the ROM alone there and the CPU does nothing per sample, so voices cannot get in each other's way. A piece voice needs a CPU visit about 1900 times a second. That is the whole difference.

**What is not right yet:**

- **Chords of different keys.** A visit takes 1.7 samples. Voices on different keys end their pieces at different rates, so the visits keep running into each other and pieces start late. Four different keys fall to about loop quality. Repairing late pieces does not fix this (tried). The plan: pieces of the same length in time for every key, and a time slot per voice, so two visits never meet. Not built.
- **Single samples slip.** The voice stands still for 315 CPU cycles per jump and a sample is 312.5. About 7 times in 7000 pieces it holds two samples and is one sample late from there. Not heard, but one slipped sample throws the plain sample-by-sample match off for the rest of the sound. One run had none: 18.4 dB.
- **Where the visit lands inside a sample matters.** If a sample ticks over between stopping the voice and writing its new level, that one sample shows the old level. From a real boot that happens on about 6 % of the pieces. The landing place will be different again on the real unit and has to be set there.
- **Nothing of this is shown on the real chip.** It writes the address, exponent and running sum of a sounding voice, stops it with pitch 0, runs it at up to 4 bytes a sample for one sample, and reads the address and the sub-sample phase back. The chip model takes all of that. The real chip: not tried. The same goes for the interrupt level patches.

## Not done yet

- **No loops on the real chip**, chords of different keys (time slots), exact pieces for the attack with loops for the tail.
- **The ROM build on a real M-DC1.** The image is ready, the burn is next. Not shown on the real chip: a signal point inside the loop the voice is in, the handler's own looks, the filter rows, the block rule, the real tick and CPU speed.
- Held notes (looping tables), more than one SAM wave, keys above 72, a table per key zone.
- A row's filter cutoff does not follow the key.
- More voices per key do not add up on the chip (their phases walk apart).
- Real recordings as targets beyond the seagull. An exact attack from the jump list in front of the loops.
- The engine and the translator live in a lab folder that is not in this repo yet.

## Try it

You need your own copy of the wave ROMs (`tools/dump_waves.py`).

```
python tools/sam_wavetable.py 128 128
python tools/sam_wavetable.py 97 145 out.wav
```

The chip model used for the checks is somebody else's work under a non-commercial licence, so the chip-level tests are not in this repo.

**Who did what:** JSW asked for full polyphony, called it "a really fast wave sequencer and a translation layer" before it existed, and named it. JSW also asked for the kernel that became the direct jump, and asked how to get rid of the loops. Claude (Anthropic's AI) found the free loops, wrote the search and the firmware hook and ran the checks.
