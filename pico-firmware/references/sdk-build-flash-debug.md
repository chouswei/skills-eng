# SDK setup, build, flash, debug

## Install the SDK and toolchain
- Get the pico-sdk with its submodules (`git clone --recurse-submodules` or `git submodule update --init` inside it). TinyUSB, cyw43 and others are submodules.
- Set `PICO_SDK_PATH` to the checkout (environment variable or CMake variable). Alternatively set `PICO_SDK_FETCH_FROM_GIT=1` and the import file fetches it during configure (see the comments in `pico_sdk_import.cmake`).
- Toolchain: `arm-none-eabi-gcc` for Arm builds; a RISC-V GCC toolchain for RP2350 RISC-V builds (see the SDK book for the supported compiler setup and `PICO_TOOLCHAIN_PATH`).
- Pin the SDK tag/commit and toolchain version in the project README; SDK 2.x differs from 1.x (platform names, picotool integration).

## CMakeLists.txt skeleton
```cmake
cmake_minimum_required(VERSION 3.13)
include(pico_sdk_import.cmake)          # copy of <sdk>/external/pico_sdk_import.cmake, BEFORE project()
project(app C CXX ASM)
pico_sdk_init()                         # AFTER project()

add_executable(app main.c)
target_link_libraries(app pico_stdlib hardware_dma hardware_pio hardware_flash hardware_watchdog pico_multicore)
pico_enable_stdio_usb(app 1)            # USB CDC stdio
pico_enable_stdio_uart(app 0)           # UART stdio off
pico_add_extra_outputs(app)             # .uf2 .bin .hex .dis .map next to the .elf
```
Configure: `cmake -S . -B build -DPICO_BOARD=pico2 [-DPICO_PLATFORM=rp2350-riscv]` then `cmake --build build -j`.
Use a separate build directory per platform (`build-rp2040`, `build-rp2350`); changing `PICO_BOARD`/`PICO_PLATFORM` in an existing cache is unreliable.

### Board and platform variables (from the SDK's `pico_pre_load_platform.cmake` and the pico-examples README)
- `PICO_BOARD`: board header name (`pico`, `pico2`, `pico_w`, `pico2_w`, or your own). Can come from the environment.
- `PICO_PLATFORM`: `rp2040`, `rp2350` (which means `rp2350-arm-s`), `rp2350-arm-s`, `rp2350-riscv`, `host`.
  If neither is set, platform defaults to `rp2040`; a board header can set the platform (`pico2` selects `rp2350`).
- A custom board needs a board header (flash size, default pins, and the platform via `pico_board_cmake_set(PICO_PLATFORM, ...)` as `pico2.h` does) and optionally a `<board>.cmake` found through `PICO_BOARD_CMAKE_DIRS`. The "Platform and Board Configuration" chapter of the SDK book says where the header must live for your SDK version.
- Check the flash size macro against the real flash chip; a wrong `PICO_FLASH_SIZE_BYTES` makes storage code write beyond the chip or waste space.

## Binary types
`pico_set_binary_type(<target> default|no_flash|copy_to_ram|blocked_ram)` (RP2350 adds `blocked_ram`; see the SDK docs for availability):
- `default`: runs from flash via XIP.
- `copy_to_ram`: boot code copies the image to RAM; no XIP stalls and flash writes do not disturb code, but RAM and boot time cost.
- `no_flash`: loaded into RAM by a debugger or `picotool load`; not persistent.
- Individual hot functions: `__not_in_flash_func(name)` places a function in RAM; data used by DMA/ISR during flash operations belongs in RAM.

## stdio
- `pico_enable_stdio_usb(app 1)`: USB CDC. It takes over the USB device, so it conflicts with your own TinyUSB use (the SDK header says it disengages if you link TinyUSB directly). Output is dropped if no host is connected after a timeout (`PICO_STDIO_USB_STDOUT_TIMEOUT_US`). Optional wait for host: `PICO_STDIO_USB_CONNECT_WAIT_TIMEOUT_MS`.
- `pico_enable_stdio_uart(app 1)`: UART on default pins (board header). Needs a USB-serial adapter or debug probe UART.
- stdio calls take time and locks; do not `printf` in ISRs or tight loops. Count events and print from the main loop.
- SDK USB stdio also supports reset-to-BOOTSEL requests, which is what `picotool -f` uses.

## Flashing options
1. **UF2/BOOTSEL**: hold BOOTSEL while connecting USB (or `picotool reboot -u`), copy `app.uf2` to the drive. The drive unmounts when done.
2. **picotool** (device in BOOTSEL, or running SDK USB stdio with `-f`):
   - `picotool info -a` : program info, board, chip details.
   - `picotool load -v -x app.uf2` : write, verify, execute. `-u` skips sectors that already match. `.elf` is accepted; `.bin` needs `-o <address>`.
   - `picotool reboot` (application) / `picotool reboot -u` (BOOTSEL). On RP2350, `-c arm|riscv` selects the CPU if possible.
   - `picotool save`, `verify`, `erase` for backups and checks. Run `picotool help <cmd>` for the installed version.
3. **SWD**: a Raspberry Pi Debug Probe or other CMSIS-DAP probe, wired SWCLK, SWDIO, GND (plus the probe's UART pins for serial). Share ground.
   ```
   openocd -f interface/cmsis-dap.cfg -f target/rp2040.cfg -c "adapter speed <kHz>" -c "program app.elf verify reset exit"
   openocd -f interface/cmsis-dap.cfg -f target/rp2350.cfg -c "adapter speed <kHz>" -c "program app.elf verify reset exit"
   ```
   - Use the target config matching the chip; RP2040 and RP2350 configs are not interchangeable.
   - RP2350 flash support landed in upstream OpenOCD recently; older distro packages may lack it, and RISC-V core support is in the Raspberry Pi fork. If OpenOCD reports an unexpected boot ROM version, update OpenOCD.
   - Give OpenOCD an `.elf` (addresses included). For a `.bin`, supply the flash base address from the datasheet memory map.
   - `adapter speed` value: start low, raise only if stable; the limit is probe and wiring dependent.
4. **gdb**: `arm-none-eabi-gdb app.elf`, `target extended-remote :3333`, `monitor reset init`, `load`, `continue`. On RP2350 RISC-V use the matching RISC-V gdb. Both cores appear as separate targets in OpenOCD; see the Pico getting-started guide's debugging appendix.

## Debug aids
- `hard_assert`/`assert` in debug builds (`CMAKE_BUILD_TYPE=Debug`); Release builds compile asserts away, so test Release too.
- `panic()` prints through stdio; set a custom panic handler if outputs must go safe.
- Binary info (`bi_decl`) embeds program name/pins visible with `picotool info`.
- Bootrom reset reasons and watchdog scratch registers help post-mortem (see watchdog-testing-pitfalls.md).
- Size check: `arm-none-eabi-size app.elf`, open `app.map`; memory use in the link output.

## CI
- Build RP2040 and RP2350 (and RISC-V if used) from clean in separate build directories; upload `.elf/.uf2/.map`.
- Run host tests (CMake native build of the pure-logic modules) in the same pipeline.
