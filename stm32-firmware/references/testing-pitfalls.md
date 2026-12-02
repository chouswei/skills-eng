# Testing and pitfalls

## Layering for testability
- **Pure logic modules** (no HAL/CMSIS includes): PID, averaging, record encode/decode, CRC, ring buffer, protocol parser,
  fixed-point math, settings log (over a small flash interface). Interface to hardware via a struct of function pointers
  or link-time substitution (`flash_if.h`, `dac_if.h`, `clock_if.h`).
- **Thin drivers** around HAL/LL, kept free of decisions.
- **Application** wiring the two.

## Host unit tests
- Build the pure modules with the host compiler (CMake `add_subdirectory(tests)` with native toolchain), plus a small
  test framework (Unity, CMocka, Catch2 or plain asserts). Run in CI on every commit.
- Fake flash: a byte array initialised to 0xFF that **enforces the part's rules**: program only on erased (or all-zero data),
  only in program-granularity aligned units, erase only whole pages, and can **inject power loss** after any N-th unit (leaving the unit unmodified or
  garbled). Parameters (page size, granularity) are set from the datasheet values in one test config.
- Property tests: random sequences of save/load/power-loss must always yield either the previous or the new settings.
- Parser fuzz: random bytes, truncated frames, bad CRC, oversize lengths; must never overrun or hang.
- PID: step, ramp, saturation/windup recovery, gain change; compare to a reference implementation (spreadsheet or script).
- Build host tests with `-fsanitize=address,undefined` and run the same with a 32-bit target flag if int-width matters.
- Static checks: `-Wall -Wextra`, `cppcheck` or `clang-tidy` if available; warnings are errors in CI.

## Hardware-in-the-loop (HIL) smoke tests over the UART protocol
Run from a host script (pyserial or similar) against a bench unit. Each test prints PASS/FAIL and the raw frames on failure.
1. **Link**: ping/version command returns the expected build id; frame with bad CRC is rejected with the documented error.
2. **Read-back**: write a setting, read it, compare.
3. **Persistence**: save, power-cycle (relay or manual), read back. Change nothing, save again, status flash-write counter unchanged.
4. **Defaults**: wipe settings page (programmer, selective erase), boot, confirm defaults and "defaults-in-use" flag.
5. **Flood**: send frames back-to-back and malformed bursts; no lockup, error counters increase as expected, DMA ring high-water below capacity.
6. **Watchdog**: diagnostic hang command; unit resets; reset-cause reports the watchdog; outputs safe.
7. **Control**: with a loopback or a known source, step setpoint and check settle behaviour against the requirement.
8. **Save under load**: trigger a save while the control loop and UART traffic run; no missed ticks beyond the documented budget.
9. **Power-cut during save**: repeat many times; the unit always boots with a valid record.
10. **Soak**: hours at maximum rate; error counters and high-water marks stable.
Expose counters in a status command: reset cause, boot count, frame ok/err counts, ADC ok/CRC/fault counts, loop overruns, flash writes, stack high-water, last fault record.

## Review checklist before shipping
- [ ] Every datasheet-derived constant has a source comment; no unsourced numbers.
- [ ] ISRs: short, no blocking, no flash, no printf; priorities documented.
- [ ] DMA/UART error paths restart reception; counters visible.
- [ ] RS-485 DE released on TC; turnaround verified on a scope against the transceiver DS.
- [ ] ADC frames validated (CRC, status); errors handled by explicit policy.
- [ ] DAC written only on code change; safe code defined; clamp before compare.
- [ ] PID: derivative on measurement, anti-windup tested, `dt` constant, NaN guard.
- [ ] Flash: region reserved with assert; erase-before-program; granularity respected; CRC+version+magic; range checks; save on change only; never in ISR; power-loss tested.
- [ ] IWDG fed from supervisor after health checks; debug freeze only in debug build; reset cause logged.
- [ ] HardFault handler captures state; outputs safe on fault.
- [ ] Map checked: flash/RAM headroom, no unexpected large symbols; stack usage reviewed.
- [ ] Release build (not just debug) was the one tested on the bench.
- [ ] Errata sheet read for each peripheral used.

## Pitfalls
- Using a constant from a different STM32 family (page size, granularity, timings).
- Programming flash without erase, with the wrong granularity, or with unaligned addresses; leaving flash unlocked.
- Saving settings on every protocol write; no rate limit; wear and stalls.
- Comparing floats with `==` for "changed"; saving NaN.
- Treating a valid CRC as proof the values are sane.
- Releasing RS-485 DE on TXE instead of TC; truncated frames.
- No failsafe bias or termination on the RS-485 bus; garbage "frames" at idle.
- IDLE-line event treated as a guaranteed frame boundary.
- DMA RX ring not restarted after an overrun/framing error.
- Ring buffer indices shared between ISR and main without ordering (use volatile single-writer indices; add memory barriers when needed).
- Doing math (or `printf`) in ISRs; blocking HAL calls inside callbacks; `HAL_Delay` in a higher-priority ISR than SysTick.
- `double` arithmetic and unsuffixed float literals on a single-precision FPU.
- FPU not enabled or mixed `-mfloat-abi` objects; hard faults on the first float instruction.
- Watchdog fed from a timer ISR; breakpoints resetting the part because the watchdog is not frozen.
- Debug-only behaviour: `-Og` code that passes, `-Os` code that races; test the release build.
- Optimiser removing busy-wait or shared variables: mark shared state `volatile` or use atomics appropriately.
- Stack too small for printf/float formatting or deep call chains; no overflow detection.
- Option bytes changed by experiment (read-protection level erases flash; watchdog selection bit changes behaviour after reset).
- "Erase all" in the flash tool wiping stored settings on every update.
- Unclocked peripheral registers read as zero or fault; enable the RCC clock before touching a peripheral.
- Pins in a harmful default state during reset or before init (output stages, RS-485 DE, chip selects).
- Assuming HAL state is Ready after an error: abort/reinit explicitly.
