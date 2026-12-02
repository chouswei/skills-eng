# Watchdog, testing, pitfalls

## Watchdog (hardware_watchdog)
API (from `hardware/watchdog.h`): `watchdog_enable(delay_ms, pause_on_debug)`, `watchdog_update()`, `watchdog_disable()`,
`watchdog_caused_reboot()`, `watchdog_enable_caused_reboot()`, `watchdog_reboot(pc, sp, delay_ms)`, `watchdog_get_time_remaining_ms()`.
- `watchdog_enable` takes the timeout in milliseconds **only if the watchdog tick is 1 MHz** (SDK note; the tick source differs between chips and is set by the SDK/clock setup). The **maximum period** differs between RP2040 and RP2350 (the `watchdog_enable` doc states each, and ties the RP2040 limit to an erratum): read it in `watchdog.h` and the datasheet before choosing a value. On RP2040, `watchdog_get_time_remaining_*` returns the last value set rather than the true remaining time (SDK doc, hardware bug), so do not use it to measure margin there.
- `pause_on_debug = true` stops the counter while a debugger halts the core. Use it in debug builds; consider whether release should differ.
- `watchdog_caused_reboot()` is true after a watchdog timeout or a watchdog force (such as `watchdog_reboot`); `watchdog_enable_caused_reboot()` is true only if a timeout happened after `watchdog_enable`, and false for `watchdog_reboot` or a bootrom-initiated reset such as a UF2 drop (SDK doc). Use the second to tell a real hang from a requested reboot.
- The watchdog block has **scratch registers** that persist across a watchdog reboot; the SDK uses at least one (`watchdog_enable` writes a marker to scratch register 4, per its doc) and the bootrom uses others. Check `watchdog.h` and the datasheet before storing your own post-mortem data there, and prefer a `.noinit` RAM section if the registers are taken.

**Feeding policy**
- One supervisor (main loop or a dedicated task) feeds only after health checks pass: control/PIO/DMA producers progressed, queues serviced, both cores alive (each core sets a heartbeat bit; the supervisor requires both), no latched fatal error.
- Never feed from a timer interrupt or an alarm callback: those keep running when the main program is stuck.
- Enable it after initialisation, with a timeout above the longest legitimate gap including **flash writes** (flash chip datasheet erase/program times plus lockout waits).
- Test: a diagnostic command that hangs a core (each core separately) must produce a reset, the reason reported at boot, and outputs left in a safe state.
- Log the reset reason at start (`watchdog_caused_reboot()`, plus chip reset-source registers described in the datasheet) and count consecutive watchdog resets; after a defined number go to a safe state instead of looping.

## Testing
**Host tests (pure logic).** Keep protocol parsing, CRC, record log, PID/filters, ring buffers in modules that do not include SDK headers except through thin interfaces
(`flash_if`, `time_if`). Build them with the native compiler under CMake (a separate `tests/` project), run in CI with sanitizers. A fake flash enforces erase-before-program, sector/page alignment, and injects power loss.
(The SDK also has a `host` platform (`PICO_PLATFORM=host`) with limited emulation; useful for simple logic, not for PIO/DMA timing.)

**Target tests.**
1. Smoke: boot banner over stdio with build id, chip, reset reason.
2. Each peripheral loopback (UART TX to RX, PIO output to input pin) with long random data and CRC check.
3. DMA/PIO run under load: both cores busy, USB stdio active, flash save in progress; check no gaps in output and no errors.
4. Flash save: persistence across reset, unchanged-save does not write (write counter), power-cut during save, defaults on blank.
5. Watchdog hang test (both cores).
6. Soak for hours; counters (errors, queue overflows, stack/RAM high-water) stable.
7. Build and run on each supported chip (RP2040 and RP2350) if both are claimed; a binary for one does not run on the other.
Automate with a host script over USB serial; reboot with `picotool reboot` and flash with `picotool load -v -x`.
Logic analyser/scope for timing; compare PIO/DMA outputs to the protocol spec.

## Review checklist
- [ ] Chip/board/SDK versions pinned; `PICO_BOARD`/`PICO_PLATFORM` explicit in CI.
- [ ] No literal flash geometry; SDK macros used; storage beyond `__flash_binary_end` or end of flash; assert present.
- [ ] Every flash write inside `flash_safe_execute`; return code handled; other core initialised for lockout.
- [ ] DMA/ISR data in RAM; hot code `__not_in_flash_func` where required.
- [ ] No private use of the inter-core FIFO; queues/spinlocks used with short critical sections.
- [ ] PIO/DMA/SM claims via the SDK claim functions; no hard-coded channel/SM numbers.
- [ ] Watchdog fed from supervisor after health checks, both cores; timeout covers flash stalls.
- [ ] Records: magic, version, CRC, newest-wins, write on change, ping-pong, defaults, range checks.
- [ ] Errata for the chip stepping read and applicable items handled.
- [ ] Release build tested (asserts off), not only Debug.

## Pitfalls
- Calling `flash_range_erase`/`flash_range_program` directly with interrupts on or the other core running.
- Forgetting `flash_safe_execute_core_init()` on core 1, then seeing refusals or asserts on the first save.
- Treating flash offsets as addresses (or the reverse); reading storage at the wrong base.
- Storage overlapping a growing binary; no link-time or boot-time check.
- Writing a sector/page that is not erased, or an unaligned/short write; the SDK requires sector- and page-multiples.
- DMA source in flash (XIP) during a flash write; PIO FIFOs starving while flash writes block the core.
- Using the inter-core FIFO for app data and breaking launch or lockout.
- Hard-coding DMA channel or state machine numbers that other libraries claim.
- PIO program built for version 1 run on RP2040; a `.uf2`/binary built for the wrong chip or architecture.
- Forgetting `pio_gpio_init` / pin directions so PIO does not drive the pin.
- DMA ring buffer not aligned to its size; wrong transfer size for the peripheral register.
- Blocking `printf` or USB stdio waits in time-critical code; stdio USB dropping output when no host connected.
- Debug-only success: asserts, slower code, `pause_on_debug`; test Release.
- Watchdog fed from a timer IRQ; timeout shorter than a flash save.
- Using a different chip's constant (FIFO depth, flash geometry, watchdog range).
- Assuming `picotool` or OpenOCD options are stable across versions; read `help` of the installed one.
- RP2350 specifics ignored: partition table, secure-boot settings, errata (see rp2350-notes.md).
