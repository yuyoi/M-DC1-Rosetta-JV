# M-DC1 firmware findings (from the IC10 dump, 2026-12-21)

Not in the public repo: `dumps/`, `docs/disasm.txt`, `docs/photos/`, the manual, `fx_lab/`, `tools/ref_*`.

Files: `dumps/mdc1_ic10_a/b/c.bin` = 3 identical raw reads (T48, AM27C4096@DIP40, 524288 B, MD5 0da51a48...). `dumps/mdc1_ic10_be.bin` = same, bytes swapped to the H8's big-endian order (MD5 454209da...). Always use `_be`.
Tools: `tools/h8500.py` (disassembler, port of MAME's h8500dasm, BSD-3), `tools/analyze.py` (recursive descent -> `docs/disasm.txt`, only ~1000 instructions: most code is reached through the task tables and dispatch tables, not followed yet).
`tools/ref_mame/` = MAME's H8/500 sources, reference only.

## Image
- JV-80 family firmware: strings "Roland JV-80", "JV-1000 Internal", "Use M-256E only!", expansion names (POP/ORC/Pno Exp). 4 used areas: 0x00000-0x0FC00, 0x1F400-0x21F00, 0x30000-0x34D00, 0x40000-0x41200. The rest (~450 KB) is 0xFF.
- Vector table at 0x0000, 4 bytes per entry (max mode: page byte, then 16-bit PC). Reset = 0:01F6. Default handler 0:01F4 = RTE.
- Memory map seen in code: pages 0-4 ROM, page 0x88 RAM (stack 0x88:1F14), page 0xA0 = the sound chip (TC6116AF; registers in 0x10-0x3E blocks per channel via EP=A0), page 0xC7 = another device (not identified).
- H8/510 on-chip register map: `tools/ref_mame/h8510.cpp`. SCI0 (FEC8..) is set up at boot: SMR 04, BRR 09, SCR 30 = receiver + transmitter on (this is the MIDI port). SCI1 (FED0..) gets the same SMR/BRR but SCR 00 = off, never turned on in the code seen so far.

## Front panel (found)
Timer interrupt at **0:0940** scans the panel straight from the CPU ports, no panel CPU:
- **P5DR (FE8A)** = segment / LED data byte, taken from a table of 5 words in RAM at 0x88:24AA (the display buffer).
- **P3DR (FE86)** = column select, one bit low at a time (bit 7 - index), 5 columns.
- **P6DR (FE8B)** = key inputs, inverted and masked with 0x3F (6 lines), stored at 0x88:24BA.
- **P4DR (FE87)** = second strobe (7F with one bit cleared, ORed with the byte at 0x88:2457).
- Port directions set at 0:022A: P3 = F8 (bits 3-7 out), P4 = FF (all out), P5 = FF (all out), P6 = 00 (all in), P8 = C0.
- Timer constant written to FEC2: 0x40 or 0xFF depending on the byte at 0x88:246E.
So: the display text lives in RAM (0x88:24AA), which is also where a patched firmware can copy it out to the ESP (SCI1 or MIDI SysEx), no hardware tap needed. A hardware tap would read P5 + P3 at 5 V.

## Not known yet
- Whether any 3.3 V rail exists on the board, and the Vcc of the wave ROMs / sound chip (see the research results below).
- Where SCI1's pins go on the board.

## Research results (2026-12-21, web)
- No service notes or schematic found for the M-DC1 / M-VS1 / M-SE1 / M-OC1 / JV-80 / JV-880 (Polynominal's "service MANUAL" links are dead). Saved: `polynominal_mdc1_manual/manual.pdf` (owner's manual, 26 page scans, no text layer; the last pages are errata, the MIDI implementation chart is earlier).
- Wave ROM voltage: NOT KNOWN. NEC's 3 V parts are the "L" suffix (uPD23C16000L, Vcc 2.7-3.6 V, saved datasheet in `nec_upd23c16000L_datasheet/`); the D23C16026 is NOT that part, so no conclusion. Measure Vcc at a wave ROM pin.
- IC10 (HN62444B): Vcc 5 V +/-10%, TTL-level in and out, 100 ns (Hitachi data book). LH5P832: 5 V.
- SysEx: JV-880 model ID 46h, 4-byte addresses (DT1 = F0 41 dev 46 12 aa bb cc dd data sum F7). M-OC1 manual lists the Sound Expansion series at model ID 46h, so the M-DC1 is probably 46h too: not seen on its own chart. Device ID is set from the front panel (Roland article: SELECT x3 for Master, F2, VALUE).

## Chips read off the board photos (docs/photos/board_*.jpg, 2026-12-21)
- IC (CPU): Hitachi HD6415108F10, H8/510, 5 V. IC10: HN62444B firmware ROM, 5 V. 2x Hitachi HM62256BLFP-7T (32K x 8 SRAM, 70 ns, 5 V), LH5P832N-10 (Sharp pseudo-SRAM, 5 V). Sound: Roland R15239229 = Toshiba TC6116AF. Wave ROMs: NEC D23C16026-354/342/343/344/355 (Roland R007886xx), SOP-44, voltage not read.
- IC7: **Toshiba TD62503F** (7-channel Darlington sink driver, SOP-16) right next to the panel connectors: this is the front panel's LED driver, matches the port scan at 0:0940.
- X2: 24.000 MHz oscillator can (SMD), left of the sound chip: the sound chip clock. A second crystal-shaped can sits above the CPU (CPU clock).
- Unreadable at this resolution: IC12 (8-pin SOIC next to the battery, probably the battery/reset circuit), IC21 (8-pin SOIC next to the HM62256s), IC18, IC4/IC5/IC8/IC9/IC11/IC17 (small SMD), RA3/RA4/RA6 resistor networks. Macro photos needed.
- Every part whose number is readable is a 5 V part: the board looks like one 5 V logic rail.

## Backend patch v0 (2026-12-21, replaced by v1, see PANEL TAKEOVER)
- MIDI RX ISR 0:07DD stores every byte (except F8/FE) in a ring at 0x88:2128 (write ptr 2228, read ptr 222A) and posts a task message (JMP 0:04AC). MIDI TX is interrupt driven: next byte in 0x88:233A, ISR 0:086C writes TDR (FECB), clears TDRE, sets SCR=70.
- Panel/timer ISR 0:0940 (8-bit timer compare A, vector 0x30) is the scan.
- Patch = 2 hooks (0:0823 RX, 0:0950 timer) + 463 bytes at 4:4000: SysEx `F0 7D 02 a3 a2 a1 a0 nn F7` = PEEK 0x88:aaaa nn bytes (reply nibble-encoded), `F0 7D 03 a3 a2 a1 a0 vh vl F7` = POKE. Scratch RAM 0x88:F800-F8FF is an ASSUMPTION (firmware clears RAM only up to 9D96, variables seen to D57B; not checked against the battery-backed patch area).
- Output: build/mdc1_backend_be.bin and build/mdc1_backend_t48.bin (byte-swapped, same form as the T48 read).
- Open: emulator run (done since, see below), EP=0x88 assumption inside ISRs, scratch RAM address.

## Backend v0 in the emulator (tools/h8emu.py, tools/test_backend.py, tools/test_poke.py)
- Patched image boots exactly like the stock one in the emulator (same display buffer `24 03`, same interrupt counts). Emulator caveat: needs --spoof-chip-id (boot reads 32 signature bytes from the WAVE ROM through the sound chip via 0:BEC4 and compares 16 with ROM 0:D724; with zeros it hangs at a startup barrier).
- PEEK returned the right bytes (matched RAM), POKE wrote 0x88:0200 and PEEK read it back, normal MIDI queue still drains, F800-FFFF untouched by the stock firmware in 14.5M steps.
- BUGS FOUND BY THE EMULATOR: (1) byte loads leave the register's high byte alone, so index regs need CLR.W first; (2) @R0-R3 use DP, @R4/R5 use EP (EP=00 in main code), so R4/R5 must never be pointers.
- Display buffer 0x88:248A.. = `00 00 00 00 00 24 00 03` = digits "24" and "03" on the 3-digit LED (bytes 5 and 7).

## EFFECTS (redone 2026-12-22, replaces the earlier 'inconclusive' section, which was wrong)
**Algorithm = hard-wired in the sound chip. Presets = data in IC10, freely replaceable.**
- Chip = 32 slots (select with reg 3E): 0-1B = 28 voices, 1C-1F = effects. Same layout as the PCM chip in Nuked-SC55 (`tools/ref_nuked/pcm.cpp`, reference only, NON-COMMERCIAL licence: never ship its code). Its ram2[28..31] = pages 1C-1F, index k = reg 10+2k (k<8) / 30+2(k-8).
- Signal path there: reverb = 4 chained allpass-style stages -> 2 cross-coupled damped loops -> 4 taps per side; chorus = one modulated delay line, 2 read points, stereo out, send to reverb. No free routing (the D-70's RCC has routable steps, this one does not) -> no ready-made crush / drive / mix filter; see the chorus tricks below for how to fake them.
- Reverb preset table 0:F8BA = 8 pointers: 0-5 reverbs at F8CA F906 F942 F97E F9BA F9F6 (60 bytes each), 6 delay FA32, 7 ping-pong FA6A (56 bytes). Record: 12 tap words (page 1C) + 9 tap words (1D) + 1E.12 target + 5 coefficient words (1E.18 1A 1C 1E 30) + feedback / level scale bytes at +36/+38.
- Delay memory = 16K words (tap mask 3FFF; matches the LH5P832 32Kx8). Delay presets reach 3CF0 = 15600 samples, ~0.49 s IF the rate is 32 kHz (not verified).
- Firmware: apply reverb 0:577D (load 864B, feedback 8729, level 8751, delay time 87BA), chorus 0:5885 (889F..89AC), effect task 0:594F, mute 85AF / 8889. Parameter IDs B3 reverb type, B4 level, B5 time, B6 feedback, B7 chorus type (table DCEE), B8 level, B9 depth, BA rate, BB feedback, BC output. Settings struct RAM 88:D402 (or 88:D410), active pointer 88:253E.
- PROVEN in the emulator (tools/test_fxtype.py): DT1 `F0 41 10 46 12 00 00 10 0D <type> cs F7` changes the reverb type and the 21 taps reaching the chip equal the ROM preset for types 1-5; types 6/7 load the preset, then overwrite the delay taps from the time setting. So **model ID 46h, 4-byte address, device 10h are confirmed** for this firmware.
- Corrections: (a) the '256 x 3-byte clear, like the D-70 program' was the chorus start-address handshake at 0:894F retrying 256x because the stub reads back 0; (b) 'no chip writes after DT1' was my test reading a log capped at 20000 entries; (c) 0:BEC4 / 3:4AAB do NOT read a chip ID, they read the WAVE ROM through the chip (address in regs 21-23, data in 3F). The boot check is a wave ROM signature.
- Consequence of (c): the CPU can read the wave ROMs byte by byte, so the backend can dump them over MIDI, no desoldering. The demo-song table also lives in wave ROM.

## FX ideas, PARKED until the unit is wired (2026-12-22)
- Drive and bitcrush first, then new reverbs and choruses. Next step is testing on the live unit, not more reading.
- Per the chip model (unheard): reverb out -> chorus in and chorus out -> reverb in are both available (low bytes of 1E.14/16 and 1F.14-1A), so shimmer / freeze / resonator / flanger are candidates. True reverse delay is not (moving read point steps at most 1 sample per sample).
- Drive theory to test: the mix sums saturate at 20 bits (hard clip) instead of wrapping, so overdriving the voice levels into the mix may clip. (Checked since: see SECOND FILTER / DRIVE and LO-FI ROUTE.)
- **LO-FI ROUTE (JSW's idea: push the DSP to an extreme), 2026-12-22:** corrects "no bitcrush route". Chorus read point stepped exactly 1 sample/sample (1F.10 = 4000h) and looped over N addresses (no ping-pong) = sample-and-hold decimator, 32 kHz/N. Checked in `fx_lab/decimate_sim.py`, a small Python copy of the chorus part of the model: exact holds for N = 1-32. Uses the moving-up read point (1F.18/1A levels), mute the mirrored one (1F.14/16). Costs the chorus, mono, dry voice level must be muted separately. Sample-rate reduction only, no bit-depth reduction. Not tried on hardware.

## FILTER (2026-12-22, `fx_lab/filter_sim.py`, model only, not heard on hardware)
- Per VOICE, before the effects: state-variable, low-pass or high-pass (reg 1C bit 1). Cutoff = ram2[11] (15 bit), damping = high byte of reg 1C (page = voice), LOWER = more resonance. There is no filter on the mix.
- Stock tables in IC10: 0:E2CA / 0:E3CA = cutoff ceiling per resonance value (soft / hard mode), 0:E4CA / 0:E5CA = damping words (128 each). Read at 0:3CB0, table pointer in voice struct +60. Damping floor: soft 16 (~+12 dB peak), hard 4 (~+24 dB) in the sim.
- Below the stock floor: damping 2 = ~+30 dB, 0 = nearly self-oscillating (+69 dB, still ringing after 0.4 s). Needs only table edits. The ceiling tables must stay: high cutoff with low resonance goes unstable in the sim. Real-chip overflow at extremes is unknown (the model uses 32-bit maths there on purpose).
- 'Master filter' idea: firmware moves the cutoff of all sounding voices together. Order is filter -> chorus decimator, so filter + crush works together.

## SECOND FILTER ON THE WHOLE MIX = chorus turned into a 2-pole resonant low-pass (2026-12-22, `fx_lab/bus_filter_sim.py`, sim only)
- Chorus input stage is one-pole with SIGNED /64 coefficients (1F.12: high byte = a, low byte = b). Chorus read points parked 1 sample behind the write point (1F.10 = 0) + negative feedback (low bytes of the chorus output words, 2 of them = up to -4) gives w[n] = a*w[n-1] + b*(in + g*w[n-2]).
- Integer-exact port of the Nuked model: cutoff 200 Hz-6.4 kHz hits the target, Q 4 = ~+12 dB, Q 12 = ~+16..22 dB, ~-20 dB two octaves above cutoff. Register steps get coarse below ~400 Hz, and low cutoffs need the mix fed in very quietly (in-gain ~0.003 at 200 Hz) or it clips/distorts.
- Setup: dry voice level muted, voices to chorus send. Mono. Uses up the chorus, so it is this filter OR the crusher, not both. The per-voice filters still work in front of it.
- DRIVE: both chorus read points into the same side at unity sum = x2 with a real hard clip. A coefficient above 64 near full scale WRAPS instead (harsh). Only a hot mix clips; how hot real patches run is unknown.
- Depends on the exact 1-sample timing in the model, so this one needs the real chip more than the others.

## PANEL TAKEOVER = backend v1 (2026-12-22, tools/build_backend.py, emulator only, NOT burned)
- Panel = 11 buttons, no knob in the CPU's reach (the only ADC use found is AN0, looks like the battery check: thresholds 84h / B2h). Scan at 0:09EA: 2 columns x 6 rows. Our button number = column*8 + row = 0-5 and 8-12. Roland's own key codes (4:0280): 0>8 1>5 2>A 3>9 4>7 5>6, 8>0 9>3 10>2 11>1 12>4. Which number is which physical button: unknown until wired, the ESP web page shows presses.
- 7 hooks, 1211 bytes at 4:4000. Protocol + RAM map: top of tools/build_backend.py. PEEK, POKE, KEY events, WAVE reader, LED override, injected buttons, takeover timeout (~5 s) so the stock panel comes back if the ESP dies.
- Our RAM F800-F8FF is battery backed, so it is cleared at every boot (hook 0:0299).
- Sending is now interrupt driven at full MIDI speed and never mixes with Roland's own SysEx.
- tools/test_panel.py: 19/19. About 6 % more instructions than stock in the emulator (CPU load on the real chip not measured).
- WAVE reader: 56-byte blocks with checksum, est. ~1.9 KB/s = ~90 min for 10 MB. tools/dump_waves.py (PC, over the ESP) resumes and spot-checks; tested only against a pretend ESP. The real wave ROMs have never been read.
- ESP: firmware/mdc1_panel/panel.h + web page (button map, give back / take panel). NOT flashed. Tested together with our ROM in the simulation, see PATCH LIBRARY.

## IT IS A JV (2026-12-22, tools/test_jv.py, emulator)
- Answers RQ1 and takes DT1 on the JV-880 map (46h, device 10h): system 00 00 00 00, performance common 00 00 10 00, parts 00 00 18-1F 00, perf-mode part patches 00 0n 20 00 + tones 28-2B, patch-mode temp patch 00 08 20 00 + tones 00 08 28-2B 00, temp rhythm 00 07 40 00 up. Name written and read back OK.
- NOT there: internal (01 ..) and card (02 40 ..) patch memory. So there is no user storage in the unit: the ESP is the patch library and writes the temp patch.
- CORRECTED: the tone wave group can only be 1 in this unit (limit table), 0 and 2 are ignored. One list of 256 waves (number 0-255). ROM has SR-JV80-01/02/03 names. A JV patch loads but plays this unit's own wave with that number until JV waves are fitted.
- Chorus types 0/1/2 = 00 00 10 11 -> records DCF4 / DCFE / DD08.
- Program change (CC0 80/81, manual p.6) is accepted, but the patch it loads was not checked: the presets are probably in the undumped wave ROMs (not proven).

## Parameter tables in IC10 (2026-12-22, read from the ROM)
- 0:C904, 3 bytes per parameter: default, lowest, highest. Lowest with the top bit set = signed, sent as value + 40h. Parameter numbers: performance A6 (31), part C5 (37), patch common EE (34), tone 110 (117).
- A value outside its range is IGNORED, the old one stays. Velocity low above high: both become the high value. Range check at 0:6416.
- Address map at 0:CF66. Areas: 00 00 00 00 system, 00 00 10 00 performance, 00 0n 20 00 patch of part n+1 (n = 0-6), 00 07 40 00 rhythm, 00 08 20 00 patch-mode patch, 00 20 38 00 unknown.
- Block sizes: patch common 34, tone 117, part 37. Tones are 116 in a JV-880 and 115 in a JV-80 (from memory, not checked against a manual or a real dump); what the extra last byte (0-1, default 0) does is not known.
- After boot in the emulator the unit is in performance mode: a note on channel 1 reads part 1's patch, channel 2 part 2's, channel 8 the rhythm part. A part's receive channel = byte 16h, receive on/off = 15h.

## PATCH LIBRARY (2026-12-22, ESP: library.h, jvpatch.h, libweb.h)
- Banks of up to 128 patches as files on the ESP's 8 MB disk, 512 bytes per patch (about 15000). Page at http://192.168.4.1/ (the lab moved to /lab).
- Import .syx or .mid (JV-80/880 family, model 46h), export .syx, load into part 1-7, save from a part, rename, replace, delete. Buttons can be set to library patch +/- and bank +/-.
- Loading takes about 0.3 s (SysEx, 5 messages). Works with the stock ROM too, only the buttons need ours.
- The wave group of the original is kept in the file, so it is right the day JV waves are fitted.
- Tests: tools/test_library.py = the real ESP code built for the PC (tools/host) + our ROM in the emulator, 44/44. tools/esp_sim.py = the same as a live web page on the PC, tools/ui_click.mjs clicks through it.
- NOT tested: a real ESP, a real M-DC1, a real JV .syx file (none on this PC, the test patches are made up), sound.

## COLOUR SCREEN (2026-12-22, ESP: ui.h, nv3007.h copied from the S2000 panel)
- Pick: the 2.79" 428x142 bar (NV3007) behind the teal piece, not a small one in the dark window. From a photo, about +-10 %: teal piece 100 x 27 mm, dark window 38 x 16 mm. Lit part 67 x 22 mm, board 82 x 26 mm. What is behind the teal piece (size of the hole in the metal) is NOT known. Pictures: docs/wiring_screen.png (8 wires, same pins as the S2000), docs/screens.png (all screens).
- Six buttons: NEXT, PREVIOUS, OK, BACK, PART, PLAY A NOTE. It asks for them on the first start, because which button number is which is still unknown. Also on the lab page.
- Patch list (the sound loads 0.2 s after you stop), menu: bank, part, save, reverb, chorus, play a note, all notes off, teach the buttons, address for the phone. /screen.bmp = the picture right now.
- tools/test_screen.py: real ESP code + the real drawing library, buttons pressed on the emulated panel. Not seen on a real screen from this firmware; the driver itself works in the S2000.
- Mounting plan, 2026-12-22: teal piece is off, screen goes BEHIND the metal and flush, no bezel: hole cut to the glass (tape, Dremel 0.5 mm inside, hand file). The 82 x 26 board also fits in the recess on the front. Three screw tabs behind the panel: check the board clears them. The flat ribbon folds over at the screw-hole end of the glass.
- Panel print, all 11 buttons (2026-12-22): Patch, Mute/Exit, Monitor/Enter, Part, Value left, Value right, Select, F1, F2, F3, F4. Select steps through four rows: Part Param 1, Part Param 2, Master, MIDI Rx. Button numbers still not traced.
- Done 2026-12-22: window cut (about 68 x 23 mm, estimated from the photo) and the old LED display desoldered. One screw tab at the bottom now shows in the window, about a quarter in from the left; the ribbon plug of the front board sits behind the left part. Screen not mounted or wired yet.
- Look: like the S2000's screen but bluer. theme.h: OCEAN (default), MIDNIGHT, GLACIER, S2000 PURPLE, chosen in the menu under COLOURS. The phone pages have the same blue.
- SOUND EDITING on the screen (edit.h): filter, filter/volume/pitch envelope with a drawing, tone mix, pitch, LFO 1 + 2, whole sound (name, level, mono, glide..), effects. PART goes through all tones / tone 1-4 while editing. All tones = the ones that are on move together. Save as new, save over (asks twice), undo. A sixth button (suggestion: Patch) plays a note.
- Tone and common byte ORDER = JV-880 layout, taken from the open source editor Edisyn (RolandJV880.java); all ranges agree with the table at 0:C904. Tone = its 116 bytes + 1 unknown at 74h. Performance common 0D-16 = the effects. That the unit stores each value is tested in the emulator; what it does to the SOUND is not (dummy wave ROMs, no voices).
- Tests: test_screen.py 35, test_library.py 44, test_panel.py 19, each split in halves that run side by side where it helps.
- MIDI ON THE JACK BOARD (read off a photo, 2026-12-22): IC101 = Sharp PC910 opto (MIDI IN; 2 anode, 3 cathode, 5 GND, 6 output, 7 enable, 8 VCC from datasheet copies). IC102 = HD74LS04P, very likely the MIDI OUT/THRU driver, which output pin is OUT is not traced. PLAN: ESP and unit share ground, so no H11L1. GPIO 5 -> 1N5817 -> PC910 pin 6, stripe towards the ESP. The ESP pulls the line low through the diode, the board's own R155 (1k by its colours, brown black red) pulls it up, so the back jack keeps working. The line's high level is then about 3.5 V. Not measured or tried. An NPN works too (MIDI_TX_INVERT true). OUT pin -> 1k -> GPIO 4, 2k from GPIO 4 to GND. Unmeasured: that R155 goes to pin 6 and 5 V.
- ESP FLASHED 2026-12-22 (N16R8, was factory MicroPython): boots from app0, own Wi-Fi up, FAT disk ok, two 4 MB OTA slots. Update over Wi-Fi works (app0 -> app1, kept after a restart). home<TAB>wps over USB = join a router by its WPS button: starts, never tried against a router. Opening the USB port restarts it; read it with DTR and RTS off.
- POWER for the ESP: 5 V from IC107 (TO-220 on the heatsink, marking not readable). By the usual 78xx order seen from the front with the legs to the left: top = in, middle = GND, bottom = 5 V. NOT measured, nor how much current is left. No 3.3 V rail seen anywhere: the ESP board makes its own. IC109 = 78M12A, IC110 = the 12 V one next to it.
- SCREEN WORKS on the real ESP (JSW, 2026-12-22). Next: power + MIDI wires (docs/wiring_inside.png, local only), then the ROM burn.

## Sister modules and own samples (web + MAME search, 2026-12-22)
- No firmware dump found for M-DC1, M-SE1, M-VS1, M-OC1 or M-BD1. MAME's `roland_jv80.cpp` has the JV-880 (H8/532) and the RD-500 (H8/510, same CPU as here, so the closest relative), both marked not working.
- Sellers and fan pages call the M-DC1 a standalone SR-JV80-06 Dance board. Not checked against the ROMs.
- Own samples: github.com/PythonBlue/SRJV builds an SR-JV80 ROM image from WAV + SFZ (up to 255 multisamples, 8 MB boards) and has experimental patch support. github.com/hackyourlife/srscramble has the address and data line scrambling. github.com/connorzheng97/srjv = a flash SR-JV80 card with an ESP32-S3 (open hardware). Whether the M-DC1's wave ROMs use the same layout is NOT known until one is read.
- CN102 (2 pins, jack board, empty): nothing in the firmware explains it. SCI1 is never used: its interrupt vectors 56-58 all go to the default RTE. Strings TEST DATA 0-3 exist (factory test).
- **M-SE1 teardown (sister module): blog.sector101.co.uk/2025/03/05/roland-m-se1-string-ensemble-module-teardown/** Same H8/510, same TC6116AF, 5 wave ROMs of 2 MB (called equal to Hitachi HN624316FB), firmware also in IC10. Its 10 MB were read chip by chip and the SRJV author found them to be a VALID SR-JV image (samples extracted). So the M-DC1's five 2 MB ROMs are probably the same format: not checked. Two empty wave ROM sites there (IC1, IC2), 14 MB estimated as the maximum. Nobody there tried other ROMs in the module. Not mentioned: wave ROM voltage, CN102, a firmware dump.

## First burn (2026-12-22)
- `build/mdc1_backend_t48.bin` (md5 e42f08de...) burned into AM27C4096 no. 1 of 5 in the T48: 99 s, verify OK, separate read-back identical. NOT yet run in the unit.
- Before that the ID read 0x5001D00 instead of 0x1001900: bit D2 stuck high = pin 17 without contact. A blank check can't show that (blank is all ones), so check the ID before every burn, never with `-y`.
- IC10 now has a socket on the board (JSW used Roland's chip to line it up). Notch towards the H8/510, pin 1 on the wave ROM side. Two empty wave ROM footprints next to the battery.

## PLAYING A SOUND WITHOUT ANY WAVE ROM (JSW's idea, 2026-12-22; `fx_lab/cpu_dac.py`, model only, not heard on hardware)
- Board check (photo 9da8426e): nothing lets the CPU WRITE wave memory. Empty: IC1 (WAVE ROM G) and IC2, both read-only footprints on the wave bus; IC11/JP2, IC17/JP3 and one more small chip + link by IC13 (use unknown). Test pads on every pin of IC24 (effects RAM) and on 10 pins of IC1. The board is printed for M-VS1 / M-DC1 / M-SE1 / M-OC1, so all four share it. In the chip model voices read only wave ROM; IC24 is effects only.
- BUT the CPU can write a voice's working memory: page <voice>, regs 25-27 = filter INPUT (20 bit), regs 29-2B = filter OUTPUT memory (holds the value when cutoff = 0). A voice with pitch 0 then acts as a DAC: the CPU writes one sample after another, volume / pan / filter / resonance / reverb / chorus stay in the chip.
- Model result: the test loop comes out, wave ROM all 00 or all FF makes no difference. Numbers: run the script.
- Room: 251 KB free at 4:1200 plus 62 + 56 + 44 KB = ~410 KB in IC10 (minus our backend). 8 bit: ~26 s at 16 kHz, ~52 s at 8 kHz. FRT1/FRT2 compare B (vectors 42 / 46) are unused by the stock firmware = the sample clock.
- Open: (1) the select register 3E and the write latch are shared with the stock code, so the sample interrupt must not land inside a stock chip access; (2) stock interrupts run at mask 7, so samples get delayed (jitter / noise) unless they are changed; (3) CPU load not measured (625 cycles per sample at 16 kHz, 10 MHz); (4) a write that lands while the chip is updating that voice may get lost; (5) real chip vs model.

## First power-up with ESP + screen (2026-12-22)
- ESP and screen run from IC107's 5 V, one panel LED is lit. Screen says NO M-DC1.
- ESP counters: 8 bytes in for every 9 out, log `e51150` over and over. That is EXACTLY our own PEEK (F0 7D 02 0F 08 00 0D 02 F7) upside down (computed: 50 FB E1 EF FF E5 FB 11). So the yellow wire sits on a 74LS04 output that carries the inverted MIDI IN (first half of the THRU path), not the M-DC1's own OUT. It also proves the send side: diode -> R155 line -> 74LS04 arrives undamaged.
- Not known yet: whether the CPU runs our ROM (nothing of its own has been heard).
- Later the same day: yellow wire moved. Leg 8: silent. The next leg (number not confirmed): 0 bytes in, no answer to PEEK, RQ1 (dev 10 / 11, model 46) or Identity Request. `/stat` now shows the level of the yellow wire ("wire high N%", sent over the air, slot app0): 100 % = a real connection to something that rests high (OUT or an unused gate). A loose wire would read low through the 2.2k.
- So either the leg is an unused gate, or the CPU is not answering (not running, wrong chip in the socket, or MIDI IN not reaching it). Test that needs no wire: do the panel lights follow the buttons?
- 74LS04 legs so far (JSW, corrected): 10 = our message inverted, **4 = our message clean** (504 of 504 bytes) = the THRU output. 6 = silent, level high (so it can be OUT with nobody answering, or unused). 8 = silent, level not measured. Panel lights follow the buttons, so the CPU runs. Not tried: 2, 12.
- `tools/local/watch_wire.sh` first took our own RQ1 echo (F0 41 10 46 11) for an answer: a real answer is F0 41 10 46 **12**.
- Light blink test (`tools/local/blink.sh`, POKE only, no yellow wire): JSW confirmed the panel lights blinked. **OUR ROM runs on the real unit and hears the ESP (green wire + diode + PC910 good, scratch RAM 88:F800 usable).** A running ROM answers PEEK, so the silent legs 6 and 8 are not the OUT: 2 (or 12) is left. On leg 4 the ESP still only hears itself.
- **LINK UP (2026-12-22): 74LS04 leg 2 = the M-DC1's MIDI OUT.** ESP: alive, rom 1, PEEK F80D = A5 01, RQ1 answered (F0 41 10 46 12 00 00 10 0D 05 5E F7: reverb type 5). The unit also sends active sensing. Final wiring: green PC910 pin 6 via the diode, yellow leg 2 via 1k / 2.2k, 5 V + GND from IC107.
- First real wave ROM bytes (56-byte blocks, two reads equal): all five 2 MB ROMs answer at 0 / 200000 / 400000 / 600000 / 800000 with the same 48-byte header (`KYB100` at 20h, date `1995-03-28` at 30h) but different sound data (checked at +40000). A00000 and C00000 read FF = the two empty footprints (IC1, IC2), so the chip already has address room for them.

## Next burn, to do
- Faster link: DONE, works on the real unit, see FAST LINK.
- Sound playback without a wave ROM: no burn needed for the test, see RAM PLAYER.

## FAST LINK (backend version 2), 2026-12-22. Burned on chip 2 (ID, blank, verify and separate read-back all right), in the unit since 2026-12-23
- `F0 7D 08 addr(6 nibbles) nn bb F7`: nn blocks of 128 raw wave bytes at 312500 / (bb + 1) baud, two 16-bit sums per block. The ROM sets BRR = bb, sends the burst with interrupts masked (4.3 ms a block), then puts BRR back to 09. FF10 is written as an interval timer (A51D / A53D), not a watchdog, so masking for half a second should not reset the unit.
- ESP: `/wave?a=&n=&fast=bb`, `/stat` shows "fast ok / bad". `tools/dump_waves.py` uses it by itself and steps down 312500 -> 156250 -> 78125 -> 31250 -> slow reader when blocks come damaged.
- Tests: test_fast 28/28, test_panel 19/19, test_screen 35/35, test_library 44/44. 17.5 KB/s in the emulator (its CPU timing is approximate) against 1.8 KB/s measured on the unit now.
- Not known until it runs on the unit: whether 74LS04 leg 2 -> 1k / 2.2k -> GPIO 4 is clean at 312500, the CPU's real speed per byte, what gear on MIDI OUT makes of the noise.
- Files: `build/mdc1_backend_t48.bin` md5 db28e0c4da97dd436ab26ccbd8c37dd6 = version 2. `build/mdc1_backend_v1_t48.bin` md5 e42f08de2d1196dda8a5e1e09ba1c96a = version 1, the one in the unit.
- test_panel's RAM check compares with five stock boots at shifted timing now: 28 voice bytes around 93E8 flip with boot timing on Roland's own ROM too.

## WAVE ROMS COPIED, 2026-12-22
- `dumps/waves.bin`, 10,485,760 bytes, md5 4bd6e82c022de2d045f996214debad63, 0 of 20 random spot checks wrong (second copy next to it). Took about 95 minutes over MIDI. Never goes on GitHub.
- Not scrambled as the CPU reads it. Header at 0: 60h = number of samples (384h = 900); pointers at 80h: 9FC0B8 sample table (900 x 18 bytes, ends exactly at A00000), 9F84B8 wave table (256 x 3Ch: name 12, key splits 16, sample numbers 16 x 2), 8Ch: 9E1C22 presets (255 x 16Ah), 9D7462 unknown, 9D660A performances (Rave, Ground BEAT, ...), 9C70AE unknown (demo songs?), 9C6BB3 unknown.
- Sample entry: volume, start 3, loop 3, end 3, loop mode (0 in all 900), ?, ?, root key at +13, rest not worked out.
- Samples: signed 8-bit steps shifted by a 4-bit exponent per 16 bytes, exponents at (bank start + offset >> 5): `tools/wave_decode.py`.
- ESP runs build Dec 22 2026 15:35:26 (slot app1) with the fast reader.

## FAST LINK ON THE REAL UNIT, 2026-12-23
- Chip 2 (rom 2) in the unit. Random 16 KB reads compared with dumps/waves.bin: 312500 baud 18 of 18 right (286 KB), 156250 10 of 10, 78125 6 of 6, 31250 3 of 3. No damaged block, no overflow.
- Measured 21.5 KB/s through the ESP and Wi-Fi (old reader 1.8 KB/s): all 10 MB would take about 8 minutes.
- That was measured from the M-DC1 to the ESP. The other direction at full speed: see the RAM player below.
- Free (FF) wave ROM space: 92C100-9C6BB3 (618 KB), read from the dump.

## RAM PLAYER: the ESP streams a sound, the CPU hands it to a voice, no burn (2026-12-23, later run on the unit, see below)
- JSW's idea (ESP feeds, CPU translates). The UART is the sample clock: 312500 baud = 31250 bytes a second, one 8-bit mono sound, any length that fits the ESP's PSRAM. No sample buffer in the M-DC1.
- Code runs from RAM (FB20, 393 bytes) through a made-up stack frame at FAFC: the RTOS keeps task 2's sleeping SP (06FC) at 88:0042, one POKE of its high byte starts us. Gone after a power cycle. The last MIDI byte of that POKE comes 5 ms late, so the task is asleep for sure (without the pause the start is sometimes overwritten, harmless).
- Safety: the player says A5 at the new speed before the ESP sends anything, ends 20 ms after the last byte, restores UART, voice and stack.
- Through the voice filter (regs 25-27) the model loses / bends the treble and gets unstable above cutoff 3E80 with high damping. Straight into the filter output memory (regs 29-2B, cutoff 0): flat within 0.1 dB, 50 Hz - 15 kHz. Default.
- Emulator: every byte taken, slowest pick-up 49 of 320 cycles (the emulator counts a flat 7 cycles per instruction, so not exact). Tests: tools/test_ram_player.py, tools/test_play.py. Tool: tools/play.py, ESP: POST /play (player.h).
- While it plays the M-DC1 does nothing else: no notes, no buttons, LEDs dark. Playing next to normal notes would need an interrupt version (lower rate), not made.

## Start picture
- `tools/make_cover.py` draws it (428x142, `cover.h`, PNG). Stays until a button is pressed or a sound is loaded, comes back after 20 s when there are no sounds. The press that takes it away does nothing else.

## ON THE UNIT: THE RAM PLAYER TAKES EVERY BYTE (2026-12-23)
- 2.6 s streamed 3 times at 312500 baud: 81250 of 81250 bytes each time, 0 damaged, afterwards the unit answers as before (PEEK, version 2). So the direction ESP -> diode -> PC910 -> M-DC1 is good at full speed. Not listened to yet.
- Unit RAM copied (`dumps/ram/unit_a.bin`, 75 s over PEEK, local only). E000-F7FF and F900-FFFF hold power-on noise (75 % ones) and did not change: never used, so our RAM area is free.
- **NOTES SOUND IN THE EMULATOR NOW:** they were silent because the zeroed battery RAM has empty key maps, and the chip stub answered 0. Fix: unit RAM 2E00-D57F over the booted state + `tools/chipreg.py` (chip registers read back, 30:34 counts). Replaces EMU_NOTES 4.
- Streaming next to Roland, with a very busy pattern (48 notes in 122 ms, 28 voices): 116 voice write groups, none with interrupts on, so a sample can go in between without hitting them. Only the on/off mask (regs 0-3, no voice select) is written with interrupts on. Lost bytes: 31.2 kHz 9 %, 15.6 kHz 2 %, 10.4 kHz 0 %. CPU has 0 % spare in that pattern, so notes would come later. Emulator timing is approximate. The "hold" run sounded no voices: ignore it.

## THE JUMP LIST RUNS ON THE REAL CHIP (2026-12-23). JSW: "a sound LLM running in an old Roland rack"
- What it is and how to use it: [JUMP_LIST.md](JUMP_LIST.md).
- `tools/jump_play.py` (code + 300-piece chord in RAM, 1586 bytes over POKE in 53 s, no burn, no wire): voice 27, bank 8, pitch 1.0, 18000 jumps in 2.25 s, none missed, errors 0. Voice in the right piece at 300 of 300 logged jumps. Afterwards the unit answers as before.
- Running sum read back at regs 25 / 39-3B: 297 of 300 equal our list exactly (scale 1.0000, constant offset -2208 left from the start). The other 3 are off by exactly 6 or 7 x 65536 = only the top digit misread, low 16 bits right. So the TC6116 does the jumps, the exponents and the sum like the chip model.
- Emulator test of the same code: `tools/test_jumps.py`. Chord quality 25 dB (4-byte pieces, forced to loop exactly).
- NOT done: other pitches on the unit, several voices, next to Roland's own notes, how it sounds. Playing it on the keys needs a ROM burn (chip 3).

## OWN SOUNDS FROM THE KEYS: THE ENGINE IN THE ROM (2026-12-23, emulator + chip model only, NOT burned)
- `tools/build_keys.py`, engine at 4:5000, about 2.9 KB. A patch whose wave is a "marker" wave: Roland starts the voice as always, our hook at 0:27C2 points it at our list. Our timer then moves the end and the next place after every piece.
- Count along: the timer wakes when the voice has just jumped (ticks per piece from Roland's pitch), writes the new end + next place, and looks at the chip every 4th jump (address read at 05 / 3A-3B, known good on the real chip). One look per round, the others count once more.
- Start: a new voice circles in the silent first piece until the timer lets it out, record n waits n laps, so keys hit together come in one after the other.
- Safety net: a voice that ran past its piece gets a new end 6 samples ahead (high part read from the chip at 39 and written BEFORE the low word: the chip takes all 20 bits when the low byte is written). A click instead of a dead note.
- Roland frees a voice -> our record is marked and the timer stops the voice (pitch 0) at its next turn.
- Interrupts: level 7 = ONLY our timer (timer 2 compare B, vector B8, timer 2 free running). Roland's 1 ms routine at 0:2A67 moved to timer 1 compare B (vector A8, OCRB = 04E2, on/off = bit 6 of FEA0) at its old level 6. 58 of Roland's "all off" lowered to 6, 101 kept (they touch the chip).
- 0:4A7A (voice-free bookkeeping, 28 loops) blocked the timer 3.4 samples -> runs at level 6. Roland's key-on 0:1BF5 runs unmasked: a hook there must mask itself.
- One voice per key: the marker patch has 2 tones. Sysex "tone switch off" for tones 2-4 (JV-880 map, part 3: 00 02 29/2A/2B 03 = 00) halves the cost: 2 keys 64 % -> 34 % CPU.
- Results (8 tests incl. Roland's own busy 9-channel pattern next to ours): 0 lost, 0 slips, 0 wrong sums at the assumed CPU speed, at 14 % and 29 % slower, at 32000 and 33103 Hz. At 57 % slower: slips, all caught.
- Cost: about 16 % CPU per voice at pitch 1 with 8-sample pieces. 4 keys at once = 65 %, and their sound comes about 110 ms late (Roland's own note work starves). 1 key: about 5 ms.
- Clocks: CPU 10.000 MHz, timer tick 2.5 MHz. Sound chip crystal 24 MHz; Roland writes chip reg 3D = 7B at 0:1F69 -> by the model 24 MHz / 725 = 33103 Hz, not 32000. NOT measured. `K1` in build_keys.py.
- Flaw, not fixed: "who makes room" goes round the records, it is not the oldest voice.
- NOT known: real cycle cost of the code (the emulator counts a flat 7 cycles an instruction), a real boot of this ROM, stack room, keys above the marker wave's zone, pitch bend / vibrato, anything of this on hardware.
- Idea, not tried: the chip's own interrupt (IRQ0, Roland's handler 0:29EA). In the model it fires when a voice's address >= its loop address, which is true right after any jump, so it could announce every jump without a timer. Catch: the list would have to climb through the ROM. Needs tests on the real chip.
