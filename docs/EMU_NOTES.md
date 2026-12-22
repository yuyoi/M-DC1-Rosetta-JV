# H8/510 emulator notes (tools/h8emu.py)

Run: `python -I tools\h8emu.py dumps\mdc1_ic10_be.bin --steps 18000000 --spoof-chip-id` (about 40 s; roughly 400k instr/s).
`--selftest` runs the self-checks (10/10 pass). Other options: `--trace-first N`, `--inject-midi HEX at STEP` (repeatable, also `HEX@STEP`),
`--press COL,ROW[,FROM[,TO]]`, `--adc VALUE`. Python API: `H8(rom)`, `.step()`, `.inject_midi(bytes)`, `.keys`, `.enable_chip_id_spoof()`.

## Implemented
- All H8/500 max-mode opcodes that the disassembler decodes except the ones listed under "not implemented". Semantics (flags, EA modes,
  @-SP/@SP+ byte-to-word promotion, EP:DP pair push/pop for STC/LDC EP, STM/LDM, SCB, PJSR/PRTS, LINK/UNLK, TRAPA, RTE, MULXU/DIVXU, DADD,
  bit ops, ORC/ANDC/XORC) taken from MAME's `h8500.lst` (public source on GitHub; the generated `h8500.hxx` is not in `tools\ref_mame`, the .lst
  holds the same bodies). Pages: @aa:8 = page 0 with BR high byte, @aa:16 = DP, @Rn/@(d,Rn) = DP (R0-R3), EP (R4,R5), TP (R6,R7), stack = TP.
- Interrupt entry pushes PC, CP, SR (SR on top), clears T, sets I2-I0 to the taken level; accepted when level > current I mask. Vector
  = 4 bytes per entry (page byte, PC word). Levels come from IPRA-IPRD with MAME's vector-to-slot table for the H8/510. Sources are
  level-triggered from the peripheral flags (MAME latches an edge instead, small difference). No-IRQ-after LDC/ORC/ANDC/XORC/ is honoured.
- Memory: ROM pages 0-7 (read-only), page 0x88 RAM 64 KB, page 0xA0 sound chip stub (log writes, reads 0, same address read 64x in a row ->
  0xFF once so polls terminate), page 0xC7 returns 0xFF (writes counted), anything else 0xFF (counted as unmapped).
- On-chip regs FE80-FF1F: ports P1-P8 (DDR write-only, reads of inputs = 0xFF, P6 = 0xFF unless `--press`), ADC (data = 0xFFC0 by default,
  ADCSR reads with ADF set), FRT1/FRT2 (prescale /4 /8 /32, compare A/B + overflow flags and interrupts, CCLRA, TEMP-latched 16-bit access;
  input capture and external clock not done), 8-bit timer (CKS 1-3 = /8 /64 /1024, CMFA/CMFB/OVF, clear on A/B, interrupts 48/49/50),
  SCI0/SCI1 (TDR write logged; clearing TDRE starts a ~1600-cycle "transmission" after which TDRE/TEND return; TXI/RXI/ERI vectors 54/53/52
  and 58/57/56; RX queue via `inject_midi`, delivered when RE is on and RDRF is clear), IPRA-IPRD, everything else (incl. FF14-FF17 bus
  controller, FF10 WDT, FF19) is plain RAM.
- Idle-loop detector (windows of 160 consecutive steps with <=24 distinct PCs, SLEEP shown separately), P3/P4/P5DR write log.

## Stubbed / not implemented
- Not implemented (stops with "unimplemented opcode"): MOVTPE/MOVFPE, DSUB. Not hit during boot. Illegal opcodes also stop (no illegal-instruction trap).
- Cycle counts are a flat 7 per instruction (+20 for IRQ entry/MUL/DIV), NOT cycle exact. All timer/SCI rates are therefore only roughly
  right (the FRT1 tick that the RTOS uses comes out ~1.1 kHz vs the ~1 kHz the constants suggest). Peripherals are updated every 16 instructions.
- WDT, DMA/DTC, IRQ0-3 pins, NMI, ADC interrupt, SCI parity/framing/overrun errors, FRT input capture, port pin-level behaviour: not modelled.
- Sound chip TC6116 (page A0), page C7 device, wave ROM: no behaviour. Nothing produces audio or reads back real data.
- BSET/BCLR/BNOT/BTST on a byte use bit number mod 8 (MAME uses mod 16 for both sizes; they differ only for out-of-range bit numbers).

## What the boot does (this is the important part)
1. Reset vector 0:01F6 verified (TP=88, SP=1F14, DP=EP=TP=88 at 0:02BE). Kernel/task tables come up, panel scan ISR 0:0940 (vector 48,
   8-bit timer) and RTOS tick ISR 0:03D4 (vector 41, FRT1 OCIA) run repeatedly. The ROM never hits an unimplemented opcode in 18M instructions.
2. **Plain stub chip (no flag): the boot does NOT reach a normal state.** Code at 0:7826-7839 reads 32 "ID" bytes from the sound chip
   (via 0:BEC4: write R0 to A0:0021, word R1 to A0:0022, wait for A0:003C bit 7 clear, read A0:003F) and compares the first 16 against the table at
   ROM 0:D724 (`A4 EB 69 2A E9 29 .. E3 1C A6 59`, zero = don't care). With the chip returning 0 this fails, flag bit 8 of word 88:256A is set,
   and a startup task spins forever at 3:1247 waiting for panel key #5 (88:23F1 bit 7) while the key-scan task waits for a startup barrier (88:1F14 stays 0x0800)
   that the spinning task holds. Holding key 5 early may get past it; I did not test that. Display stays `CB 88 24` (7-segment codes in 88:248B/248D/248F).
3. **With `--spoof-chip-id`** (feeds the expected bytes back for A0:003F, my guess at the chip's behaviour; derived from the ROM tables, M-DC1 specific)
   the check passes and the boot continues: panel text changes through several states and reaches a stable display at about step 13.7M
   (88:248A.. = `00 00 00 00 00 24 00 03`, i.e. digits `24`/`03` on the 3-digit display; 88:24AA.. stays 0, so the 24AA table is not the live buffer
   in this state). After that: ISR 0:0940 keeps scanning (P5DR cycles 0/03/24 per column, P3DR one-low column select, P4DR 7E/7D key strobe), the RTOS
   tick and the voice-table scanner loops (0:4E6A, 0:42DF, 0:48EE) run. I call that a steady main loop;
   I did not prove it equals what real hardware shows.
4. MIDI in: injected bytes raise RXI (vector 53, handler 0:07DD) and are consumed (queue empties, 3 bytes = 3 interrupts). Note-on `90 3C 7F` (and note-ons on all 16 channels)
   caused no extra sound-chip writes in the emulator (only the periodic A0:003E=1E writes). Not understood: probably RAM settings are not valid/initialised after a zeroed-RAM
   boot, or the engine needs the real chip. Treat MIDI->sound-chip behaviour as unverified.
5. SCI0/SCI1 TX: no bytes transmitted at all during boot or after note-on (no MIDI thru/out seen).

## Could not verify
- Everything depends on my reading of MAME's .lst; no real hardware or reference trace to compare against. A subtle flag bug could exist anywhere (the self-tests are small).
- The real boot-time RAM state (battery RAM) is unknown; I boot from all-zero RAM at 88:xxxx.
- ADC value (0xFFC0 = full scale) and ports other than P3/P4/P5/P6 are guesses; the firmware did not appear to care in the first 18M steps.
- Whether the sound chip really answers the ID read the way the spoof does (it is clearly an ID/protection read; the table order is taken straight from the ROM).

## Correction 2026-12-22
The 32 'ID' bytes are a WAVE ROM signature read through the chip (regs 21-23 address, 3F data), not a chip ID. With --spoof-chip-id alone, 3:4913 (demo-song table, also in wave ROM) reads junk and overruns RAM 88:2508.. incl. the effect pointer 88:253E. tools/test_fxtype.py returns 01 for page-3 wave reads to avoid that. `sound_writes` is capped at the last 20000 entries.
