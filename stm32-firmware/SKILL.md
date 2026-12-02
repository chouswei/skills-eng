---
name: stm32-firmware
description: Use when writing, building, flashing, debugging or testing STM32 (Cortex-M) firmware - UART/RS-485 via DMA, SPI ADC readback, DAC writes, timer-driven control loops, settings in internal flash, watchdogs, faults.
metadata:
  version: 1.0.1
---

# STM32 firmware

Generic practice for STM32 projects (examples use the L4 family; confirm every family-specific
fact in your part's own documents). Detail lives in `references/`; read the file for the task at hand.

## Rule zero: numbers come from documents, never from memory
Flash page size, erase and program times, endurance, clock limits, flash wait states, LSI tolerance,
ADC frame layout and RS-485 transceiver delays are **part-specific**. Do not write a value you have not
read in the current document set. Look up, then cite the document and section next to the constant in code.
[references/datasheet-lookup.md](references/datasheet-lookup.md) lists which document answers which question.
A constant with no source is a bug. If a document is unavailable, leave a named `TODO_FROM_DATASHEET`
and say so in the hand-off.

## Workflow
1. **Identify the exact part number** (for example STM32L4xx suffix, package, bank mode). Fetch its
   datasheet (DS), reference manual (RM), errata sheet (ES) and, for HAL, the HAL/LL driver docs.
2. **Choose the code base** (CubeMX-generated vs hand-written, HAL vs LL):
   [references/toolchain-build.md](references/toolchain-build.md).
3. **Keep logic hardware-free.** PID, record codec, CRC, ring buffer and protocol parser go in modules
   that include no HAL header, so a host compiler can unit-test them.
4. **Build, check the map, flash, debug**: [references/flash-debug.md](references/flash-debug.md).
5. **Implement peripherals** with the patterns below, then **test**:
   [references/testing-pitfalls.md](references/testing-pitfalls.md).

## Architecture defaults
- ISRs are short: copy or flag, never block, never erase/program flash, never call `printf`.
- One owner per resource: the control loop owns the DAC; the protocol task owns the UART TX path.
- Data crosses ISR to main only through a ring buffer or single-writer volatile index; no shared
  half-updated structs (use a sequence counter or copy under a brief critical section).
- Fixed timebase: a hardware timer drives sampling and control, not `HAL_Delay` or loop speed.
- Bring-up order: clocks, GPIO safe states, debug output, timer tick, UART, ADC, DAC, control, flash, watchdog last.
- Outputs power up in a defined safe state, and the fault path returns outputs to it.

## Deterministic period loops
When the job is a hard period (data-ready or timer-owned loop, bounded work, measurable
jitter), also follow [embedded-deterministic-firmware](../embedded-deterministic-firmware/SKILL.md).
That skill is cross-MCU: register-level transfers with cycle-counter timeouts, static
allocation, cooperating Wheel and gated Aux machines, integer Q-format math, and
high-water-mark proof. This skill stays the STM32 toolchain, flash, and peripheral
recipe book. On the period path, if the two disagree, the deterministic skill wins;
say so in the hand-off.


## Pattern index (each has a reference section)
| Need | Pattern | Reference |
|---|---|---|
| UART RX | Circular DMA plus IDLE-line event, ring buffer, parse in main loop | [uart-rs485.md](references/uart-rs485.md) |
| RS-485 | Hardware DE (driver enable) or software DE released on TC, not TXE | [uart-rs485.md](references/uart-rs485.md) |
| SPI ADC | DRDY edge starts a DMA read, verify status and CRC from the ADC datasheet frame | [adc-dac-control.md](references/adc-dac-control.md) |
| DAC | Write only when the quantized code changes | [adc-dac-control.md](references/adc-dac-control.md) |
| Control | Timer tick, block average, PID with anti-windup, float on FPU parts | [adc-dac-control.md](references/adc-dac-control.md) |
| Settings | Reserved flash page(s), magic+version+CRC records, append, write on change, defaults | [flash-settings.md](references/flash-settings.md) |
| Supervision | IWDG fed from a health check, optional WWDG, reset-cause log, fault handlers | [watchdog-faults.md](references/watchdog-faults.md) |
| Hard period loop | Cooperative Wheel, cycle-counter budgets, no heap on the hot path | [embedded-deterministic-firmware](../embedded-deterministic-firmware/SKILL.md) |
| HAL handles | `State == RESET` before `HAL_PPP_Init` so `MspInit` runs; one owner per handle | [hal-handle-model.md](references/hal-handle-model.md) |
| H7 tick and analog switches | `SysTick_Handler` must call `HAL_IncTick`; reload tick after PLL; Pxy / Pxy_C switches | [h7-pin-and-tick-pitfalls.md](references/h7-pin-and-tick-pitfalls.md) |

## Flash write rules (summary; details and sources in flash-settings.md)
- Erased flash reads as all ones. Program only into erased locations, in the part's program granularity
  (the L4 reference manual RM0394 specifies double-word programming and an error flag when a
  programmed location is programmed again with data other than all zeros).
- Reserve the settings pages in the linker script so the image can never overlap them, and assert it.
- Record = magic, version, length, payload, CRC; a torn or partial record must fail the CRC.
- Save only when the value changed, never from an ISR, and never at the control rate. Rate-limit saves.
- During erase and program, flash reads stall the bus (RM0394 section on program and erase operations),
  so interrupt latency grows (check read-while-write behaviour for dual-bank parts in the RM). Size the watchdog timeout and control-loop tolerance from the datasheet's
  worst-case erase and program times.
- Defaults on first boot or any bad CRC; also range-check values after the CRC passes.

## Verification stance
- Claims about silicon behaviour are checked against RM/DS/ES or measured on a bench, and labelled which.
- HAL behaviour is checked in the HAL source or docs for the installed package version.
- A change is not done until it builds warning-clean, the map shows free flash/RAM, host tests pass,
  and the on-target smoke test passes.

## Hand-off checklist
- Part number and document revisions used (DS, RM, ES, HAL package version).
- Every datasheet-derived constant with document and section.
- Linker map excerpt: flash/RAM used and the settings region.
- Test log: host tests, on-target smoke test, watchdog and power-cycle-during-save checks, or "not run".
- Anything unverified, listed explicitly.
