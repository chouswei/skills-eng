# Flashing and debugging

## SWD wiring (ST-LINK or compatible probe)
Minimum: SWDIO, SWCLK, GND, and target voltage sense (VTref) so the probe matches logic levels.
Add NRST for reliable operation: it enables connect-under-reset and hardware reset. SWO is optional (trace output).
Keep wires short, share ground, do not power the target from both the probe and the board without checking
the schematic. Pin names and the SWO pin come from the DS pinout; never assume.

## Reset and connection modes (STM32CubeProgrammer, UM2237)
- **Normal**: target is reset then halted.
- **Connect under reset (UR)**: uses a reset vector catch so you can connect even when firmware disables the
  SWD pins or crashes at startup. Needs NRST wired. First thing to try for a "device not found" unit.
- **Hot plug**: attach without halt/reset, to inspect a running system.
- Reset types: software system reset (AIRCR), hardware reset (NRST pin), core reset.

## STM32CubeProgrammer CLI (`STM32_Programmer_CLI`)
```
STM32_Programmer_CLI -c port=SWD mode=UR reset=HWrst -d app.elf -v -g   # connect, download, verify, run
STM32_Programmer_CLI -c port=SWD -d app.bin <flash_base> -v -rst         # raw binary needs an address
STM32_Programmer_CLI -c port=SWD -e all                                   # erase (destroys stored settings!)
```
Flags (`-c/--connect`, `-d/--download`, `-v/--verify`, `-g/--go`, `-rst`, `-hardRst`) are documented in UM2237;
run `STM32_Programmer_CLI -h` for the installed version. Verify applies when given right after the write command.
A `.elf` or `.hex` carries addresses; a `.bin` does not, so pass the flash base address (`<flash_base>`) from the RM memory map.
A full erase wipes the settings pages: reflash with sector/page erase only if settings must survive,
or deliver defaults deliberately.

## OpenOCD
```
openocd -f interface/stlink.cfg -f target/stm32l4x.cfg \
        -c "program app.elf verify reset exit"
```
Pick the `target/stm32<family>x.cfg` that matches the part (list the installed `tcl/target` directory).
`program <file> [preverify] [verify] [reset] [exit] [offset]` is a built-in command (OpenOCD manual, "Flash Programming").
Interactive session: run OpenOCD without `exit`, then talk to it with gdb (port 3333 by default) or telnet (4444).
Flash-driver helper commands exist per family (for example `stm32l4x lock|unlock|mass_erase|option_read`);
check the manual's flash driver section for your family before using option-byte commands.

## gdb basics
```
arm-none-eabi-gdb app.elf
(gdb) target extended-remote :3333
(gdb) monitor reset halt
(gdb) load                      # flashes the ELF through OpenOCD
(gdb) break main
(gdb) continue
(gdb) bt ; info registers ; x/16xw $sp ; p/x *(uint32_t*)0xE000ED28    # CFSR after a fault
(gdb) monitor reset run
```
- Build with `-g`; optimised code shows variables as `<optimized out>`; step with `stepi` when lost.
- Debug and low-power: sleep/stop modes can drop the debug link; enable the debug-in-low-power bits in `DBGMCU->CR` for bench work only.
- Freeze watchdogs while halted so a breakpoint does not reset the part: HAL provides
  `__HAL_DBGMCU_FREEZE_IWDG()` and `__HAL_DBGMCU_FREEZE_WWDG()` (STM32L4 HAL header); make this a debug-build-only call.
- Timers and PWM outputs may keep running at a breakpoint unless frozen via DBGMCU; outputs can stay driven while halted. Check outputs are safe before halting on real hardware.

## Printf-style logging
- **SWO/ITM**: write to ITM stimulus port 0 (`ITM_SendChar`) from a retargeted `_write`. The host must be told the trace clock
  (on L4 the TPIU `TRACECLKIN` is tied low by default and is connected to HCLK only after `TRACE_IOEN` is set in `DBGMCU_CR`, per RM0394; debuggers normally do this when SWO is enabled, firmware may have to on some setups). OpenOCD form (from its manual, SWO section):
  `-c "<chip>.tpiu configure -protocol uart" -c "<chip>.tpiu configure -traceclk <core_hz> -pin-freq <swo_hz>" -c "<chip>.tpiu enable"`.
  Needs the SWO pin wired and a probe that supports it; cost per character is small but not zero.
- **RTT** (SEGGER Real-Time Transfer): a control block in RAM that the debugger polls; no extra pin. OpenOCD supports it
  (`rtt setup <addr> <size> <id>`, `rtt start`, `rtt server start <port> <channel>`). Works only while a debugger is attached.
- **UART logging**: simplest; use DMA or a ring buffer drained from the main loop so logging never blocks control.
- Never print from ISRs or the control loop at its full rate; count events and report them in a status command instead.
- Gate verbose logging behind a build flag; logs change timing.

## Bring-up sanity sequence
1. Probe connects under reset; read the device ID and flash size (CubeProgrammer shows them) and compare with the DS.
2. Blink or toggle a pin from the timer tick; scope the period against the clock tree you configured.
3. Print the reset-cause flags and version string at boot.
4. Only then enable peripherals one at a time.

## Recovering a locked-out unit
Connect under reset; if needed erase the part; check option bytes (read protection level changes can
mass-erase flash, per the RM option-bytes chapter) before experimenting with them on a unit that holds data.
