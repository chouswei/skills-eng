# Watchdogs, faults, reset cause

## Independent watchdog (IWDG)
- Clocked by the low-speed internal RC (LSI), independent of the main clock, keeps running if the main clock fails.
  Once started by software it cannot be stopped except by reset (RM0394, IWDG chapter). It can also be enabled
  permanently from option bytes (the IWDG software/hardware selection bit); with hardware mode it starts at reset.
  In low-power modes the freeze behaviour is controlled by option bytes (see the RM's option byte list).
- Timeout = `reload x prescaler / f_LSI` (check the formula and register widths in the RM). **LSI frequency and its
  tolerance come from the DS**; choose a timeout with that tolerance and your longest legitimate gap included
  (flash erase/program stall, long ISR bursts, startup).
- HAL: `IWDG_HandleTypeDef` with `Prescaler`, `Reload`, `Window` (`IWDG_WINDOW_DISABLE` to turn the window off),
  `HAL_IWDG_Init()`, `HAL_IWDG_Refresh()`.
- Optional **window**: a refresh outside the window resets the part. This catches runaway code that refreshes in a tight loop,
  but makes the main loop timing critical. Use it only when you can bound loop period from both sides.

**Feeding policy (the part that matters)**
- Feed from one place, the main supervisor, **only after health checks pass**: control loop ticked since last feed,
  UART RX ring serviced, no latched fatal flag, ADC frames arriving. Each subsystem sets a progress bit; the supervisor feeds
  when all required bits are set, then clears them.
- Never feed from a timer ISR or from inside a delay function: the ISR keeps running when the main program is stuck.
- Do not feed in several unrelated places "to be safe"; that defeats the watchdog.
- Start it after initialisation completes (or with a timeout that covers init). First feed happens soon after start.
- Debug: halting at a breakpoint must not reset the part. Freeze via DBGMCU (`__HAL_DBGMCU_FREEZE_IWDG()`, HAL macro), debug builds only; confirm the release build does not call it.
- Flash save stalls: see flash-settings.md; keep the timeout above the DS worst-case erase/program time plus margin, or feed between steps.
- Test it: add a diagnostic command that hangs on purpose, verify the unit resets, comes back with the reset-cause flag IWDG, and outputs are safe during and after.

## Window watchdog (WWDG)
- Clocked from the APB clock (stops being meaningful if that clock fails), 7-bit down-counter with a window and an
  **early wakeup interrupt** (EWI) just before reset that can log state (RM, WWDG chapter; check bit widths for your part).
- Good for catching timing violations in a loop that must run at a known cadence; IWDG remains the independent backstop.
- Use both when safety requires: WWDG for timing, IWDG for clock failure. Keep their feeding conditions distinct.

## Reset-cause logging
At the very start of `main` (before anything clears flags) read `RCC->CSR` flags, then clear them with RMVF:
independent watchdog (IWDGRSTF), window watchdog (WWDGRSTF), software reset (SFTRSTF), brown-out (BORRSTF),
pin reset (PINRSTF), option-byte loader (OBLRSTF), firewall (FWRSTF), low-power reset (LPWRRSTF) (names from RM0394 RCC_CSR; confirm for your part).
- Several flags can be set at once (for example after power-up). Log the raw value on a bench unit at power-on, pin reset, watchdog and software reset to see exactly which combinations your part produces; decode with a priority order and keep the raw value too.
- Store the raw flags and a boot counter in RAM that survives soft reset (a `.noinit` section, not zeroed by the startup code) or in backup registers if the part has them, and report them in the status command.
- Count watchdog resets and refuse to keep running a failing build silently: after K consecutive watchdog resets enter a safe/fault state (K is a requirement).

## Fault handlers
Enable the configurable fault exceptions in `SCB->SHCSR` (usage, bus, memory) so they do not all escalate to HardFault, and trap divide-by-zero and unaligned access if wanted via `SCB->CCR`.
Skeleton (Cortex-M3/M4/M7; registers per the Arm architecture reference for your core):
```c
__attribute__((naked)) void HardFault_Handler(void) {
    __asm volatile("tst lr, #4 \n ite eq \n mrseq r0, msp \n mrsne r0, psp \n b hardfault_c");
}
void hardfault_c(uint32_t *stk) {          /* stk[0..7] = r0-r3, r12, lr, pc, xpsr */
    noinit_fault.pc   = stk[6];  noinit_fault.lr = stk[5];  noinit_fault.xpsr = stk[7];
    noinit_fault.cfsr = SCB->CFSR; noinit_fault.hfsr = SCB->HFSR;
    noinit_fault.mmfar = SCB->MMFAR; noinit_fault.bfar = SCB->BFAR;
    noinit_fault.magic = FAULT_MAGIC;
    safe_outputs();                          /* register-level, no HAL, no heap */
    NVIC_SystemReset();
}
```
- On next boot, if `magic` is valid, report the record over the protocol, then clear the magic.
- Keep handlers register-only: no HAL, no printf, no flash writes, no dynamic allocation. Never write flash from a fault handler.
- NMI: on parts with flash ECC an uncorrectable error raises NMI (RM flash ECC section); log `FLASH->ECCR` address info and decide on a policy (reset, or mark the settings slot bad).
- Map `PC` back to a source line with `arm-none-eabi-addr2line -e app.elf <pc>`; keep the exact ELF of each released build.
- Stack overflow is a common root cause: place a canary or use a linker-provided gap, and check high-water mark in the status command.
- `safe_outputs()` must work even when RAM is corrupt: prefer writing constants directly to peripheral registers.
