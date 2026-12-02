---
name: pico-firmware
description: Use when building, flashing, debugging or testing Raspberry Pi Pico firmware (RP2040, RP2350) with the C/C++ SDK - CMake setup, UF2/picotool/SWD flashing, PIO, dual-core, DMA, flash storage, watchdog.
metadata:
  version: 1.0.1
---

# Pico firmware (RP2040 and RP2350)

Generic practice for the Raspberry Pi pico-sdk C/C++ workflow. Detail is in `references/`; read the file for the task.
Pin facts (SDK version, chip stepping, board) at the start and confirm them against the documents below.

## Rule zero: numbers come from documents, never from memory
Flash sector/page sizes, flash erase/program timing and endurance, PIO instruction memory and FIFO depth,
DMA channel counts, clock limits, watchdog max period and GPIO electrical limits are chip- or board-specific.
Use SDK macros (`FLASH_SECTOR_SIZE`, `FLASH_PAGE_SIZE`, `PICO_FLASH_SIZE_BYTES`, `XIP_BASE`) instead of literals,
and quote the document for any other value: the **RP2040 datasheet** or **RP2350 datasheet** (including its errata
appendix), the **flash chip's datasheet** (the part fitted to your board), the **board datasheet**, and the
**Raspberry Pi Pico-series C/C++ SDK** book plus the SDK API reference.
A constant with no source is a bug; see [references/datasheet-lookup.md](references/datasheet-lookup.md).

## Workflow
1. Identify chip (RP2040 or RP2350, stepping), board (`PICO_BOARD`), flash chip and SDK version.
2. Set up the build: [references/sdk-build-flash-debug.md](references/sdk-build-flash-debug.md).
3. Pick the peripheral approach: hardware block first, PIO if timing/protocol needs it, DMA for bulk movement:
   [references/pio-dma.md](references/pio-dma.md).
4. If both cores run, define who owns what; if flash is written, use the safe API:
   [references/multicore-flash.md](references/multicore-flash.md).
5. Add watchdog, tests and the pitfalls review: [references/watchdog-testing-pitfalls.md](references/watchdog-testing-pitfalls.md).
6. RP2350 specifics (Arm vs RISC-V, partitions, secure boot): [references/rp2350-notes.md](references/rp2350-notes.md).

## Build essentials (verified against the SDK source and docs; details in sdk-build-flash-debug.md)
- Include `pico_sdk_import.cmake` **before** `project()`, then call `pico_sdk_init()` after it. The import file finds the SDK via
  `PICO_SDK_PATH` (variable or environment), or fetches it if `PICO_SDK_FETCH_FROM_GIT` is set.
- Select the target with `-DPICO_BOARD=<board>` (for example `pico`, `pico2`) and, if needed, `-DPICO_PLATFORM=<rp2040|rp2350|rp2350-arm-s|rp2350-riscv>`.
  The SDK defaults to RP2040 when neither is given; a Pico 2 board selects RP2350 (Arm secure) unless overridden.
- `pico_enable_stdio_usb(<target> 1)` / `pico_enable_stdio_uart(<target> 0|1)`; `pico_add_extra_outputs(<target>)` emits `.uf2`, `.bin`, `.hex`, `.dis`, `.map` (the UF2 step uses picotool, which SDK 2.x builds or fetches).
- Build RP2040 and RP2350 in CI if both are supported; binaries are not interchangeable.

## Flash and debug (summary)
- **UF2 / BOOTSEL**: hold BOOTSEL while powering, copy the `.uf2` to the mass-storage drive. Easiest; needs physical access.
- **picotool**: `picotool info`, `picotool load -v -x app.uf2` (verify, then run; `.elf` also works), `picotool reboot [-u]`
  (`-u` = back to BOOTSEL). Add `-f` to a command to reset a device that is running SDK USB stdio into BOOTSEL first
  (picotool README; options vary by version, so run `picotool help <command>`).
- **SWD**: a Raspberry Pi Debug Probe (or any CMSIS-DAP probe) + OpenOCD: `openocd -f interface/cmsis-dap.cfg -f target/rp2040.cfg -c "adapter speed <kHz>" -c "program app.elf verify reset exit"`
  (use `target/rp2350.cfg` for RP2350; RP2350 needs a recent OpenOCD or the Raspberry Pi fork; use the `.elf`, not a `.bin`, so addresses are carried).

## Core rules
- Never call `flash_range_erase` or `flash_range_program` directly while code can run from flash. Use `flash_safe_execute()` (`pico/flash.h`).
- Do not use the inter-core FIFO for your own data unless you know nothing else uses it: the SDK uses it for core 1 launch and lockout. Prefer `queue_t`.
- DMA from flash (XIP) stalls during flash writes; keep DMA sources/destinations in RAM.
- ISRs short; hardware spinlocks/mutexes for shared state between cores; claim DMA channels/PIO state machines with the SDK claim functions.
- Persistent data: dedicated sector(s) beyond the binary (`__flash_binary_end`), record with magic/version/CRC, write only when changed.
- Watchdog fed from a health-checked supervisor, never from a timer IRQ.
- Pure logic lives in HAL-free modules so a host compiler can test it.
- For a hard periodic loop (bounded work, no heap on the hot path, cycle-counter
  budgets, Wheel plus gated command machine, integer math), also follow
  [embedded-deterministic-firmware](../embedded-deterministic-firmware/SKILL.md).
  That skill is cross-MCU; this one stays the Pico SDK, PIO, dual-core and
  flash recipe book. On the period path, if the two disagree, the deterministic
  skill wins; say so in the hand-off.

## Verification stance
- Check SDK behaviour in the SDK headers/docs of the pinned version; check chip behaviour in the datasheet; check board facts in the board datasheet.
- A change is done when both targets (if supported) build warning-clean, host tests pass, and the on-target smoke test passes.

## Hand-off checklist
- Chip, stepping, board, SDK and picotool versions; platform variable used.
- Every datasheet-derived constant with document and section.
- Binary size from the `.map`; flash layout (binary, storage sectors; partition table if any).
- Test log: host tests, on-target smoke test, flash-write-under-two-cores test, watchdog test, or "not run".
- Anything unverified, listed explicitly.
