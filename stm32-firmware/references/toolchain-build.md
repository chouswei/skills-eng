# Toolchain and build

## Code base choices
**CubeMX / CubeIDE generation** (pin, clock, peripheral init code from a `.ioc` file)
- Pros: correct clock tree and pin muxing quickly, startup file, linker script, vendor HAL included.
- Cons: generated code churns in diffs; hand edits outside `USER CODE BEGIN/END` blocks are lost on regeneration.
- Practice: commit the `.ioc` and generated sources; keep application logic in separate files; call into
  it only from `USER CODE` blocks; regenerate, then review the diff; a CI build catches drift.
- Generated `main.c` init order matters (clocks, GPIO, DMA, then peripherals). Initialise DMA before the
  peripheral that uses it.

**Hand-written** (CMSIS device headers + startup file + linker script + your drivers)
- Pros: tiny and explicit, no hidden state machines, full control of timing.
- Cons: you own clock setup, errata workarounds and every register sequence.
- Start from the vendor-provided startup `.s`, `system_stm32xxxx.c` and linker script for the exact part,
  then edit the linker script only for your reserved regions.

**HAL vs LL**
| | HAL | LL |
|---|---|---|
| Level | Portable API with handles, state machine, callbacks | Thin inline register wrappers |
| Code size/speed | Larger, slower, extra checks | Small, fast |
| Risks | `HAL_BUSY` states, blocking calls with timeouts, callback context is an ISR, `HAL_Delay` depends on SysTick priority | You must implement every ordering rule from the RM |
| Good for | Init, bring-up, non-critical paths | ISRs, tight timing, small parts |
Mixing is normal: HAL for init and flash, LL in hot ISRs. Do not touch a peripheral through LL while the HAL
handle thinks it owns the transfer; reset the handle state or stay on one API per peripheral.

## CMake with arm-none-eabi-gcc
Minimal structure (toolchain file separate from `CMakeLists.txt`):
```cmake
# toolchain-arm-none-eabi.cmake
set(CMAKE_SYSTEM_NAME Generic)
set(CMAKE_SYSTEM_PROCESSOR arm)
set(CMAKE_C_COMPILER   arm-none-eabi-gcc)
set(CMAKE_ASM_COMPILER arm-none-eabi-gcc)
set(CMAKE_OBJCOPY      arm-none-eabi-objcopy)
set(CMAKE_SIZE         arm-none-eabi-size)
set(CMAKE_TRY_COMPILE_TARGET_TYPE STATIC_LIBRARY)   # compiler checks must not link
```
```cmake
# CMakeLists.txt (fragment)
set(CPU_FLAGS -mcpu=<core> -mthumb)                 # core from the DS; FPU flags below only if the core has one
# FPU: -mfpu=<fpu-name> -mfloat-abi=hard            # fpu-name depends on the core: check GCC "ARM Options" and the core TRM
target_compile_options(app PRIVATE ${CPU_FLAGS} -Os -g3 -Wall -Wextra
    -ffunction-sections -fdata-sections -fstack-usage)
target_link_options(app PRIVATE ${CPU_FLAGS} -T${LINKER_SCRIPT} --specs=nano.specs
    -Wl,--gc-sections -Wl,-Map=app.map -Wl,--print-memory-usage)
add_custom_command(TARGET app POST_BUILD
    COMMAND ${CMAKE_OBJCOPY} -O binary app.elf app.bin
    COMMAND ${CMAKE_OBJCOPY} -O ihex   app.elf app.hex
    COMMAND ${CMAKE_SIZE} app.elf)
```
Notes:
- `-Os -g`: debug info does not change generated code, so ship-size optimisation and symbols coexist.
  Use `-Og` only for stepping sessions; re-test at the release level because timing and races change.
- Linker script (`.ld`) defines MEMORY regions and sections; the startup file (`.s`) holds the vector table
  and `Reset_Handler` (copies `.data`, zeroes `.bss`, calls `SystemInit`, then `main`). Both must match the exact part.
- `--specs=nano.specs` selects newlib-nano; add `-u _printf_float` only if you truly need float printf (costs flash).
- Keep floats single precision on single-precision FPUs: unsuffixed literals are `double` and pull in
  software double math. Use `1.0f`, or `-fsingle-precision-constant`.
- Warnings on: `-Wall -Wextra -Wdouble-promotion -Wconversion` (last one noisy; use on your own code).

## Map and size check
- `-Wl,--print-memory-usage` prints FLASH/RAM used at link time; `arm-none-eabi-size app.elf` gives text/data/bss.
- Open `app.map` to see what is large (`rg -n "^ \.text" app.map`), and `*.su` files (from `-fstack-usage`)
  for per-function stack.
- Add linker `ASSERT`s for invariants (settings region not overlapped, stack gap).
- Track flash/RAM used in CI and fail on growth beyond a budget the team agrees.
- Flash size per device: from the DS; do not hard-code a guess in the linker script.

## Reproducibility
- Pin the toolchain version (`arm-none-eabi-gcc --version`) and HAL package version in the README.
- Build from clean in CI; produce `.elf`, `.bin`, `.hex`, and the map as artifacts.
- Embed a version string and build id in the image (and report it over the UART protocol) so a bench unit can be identified.
