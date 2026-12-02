# Where each number comes from

Do not copy values from memory, forum posts or another chip's document. RP2040 and RP2350 differ, and the
flash chip fitted to a board is a third-party part with its own datasheet.

| Question | Document | Where to look |
|---|---|---|
| Flash sector/page unit used by the SDK | SDK macros `FLASH_SECTOR_SIZE`, `FLASH_PAGE_SIZE`, `FLASH_BLOCK_SIZE` (`hardware/flash.h`); bootrom flash function docs in the chip datasheet | Use the macros in code; check the datasheet's bootrom chapter for the stated alignment rules |
| Flash chip erase/program time, endurance, retention, partial-page program rules, max clock | Datasheet of the flash chip on the board | Electrical/AC characteristics, page program and sector erase sections. The part number is on the board datasheet/schematic |
| Flash size of the board | Board datasheet and the board header in the SDK (`PICO_FLASH_SIZE_BYTES`) | Board header under the SDK `boards/` directory |
| PIO instruction memory size, FIFO depth, state machine count, instruction set | Chip datasheet, PIO chapter | Overview and instruction set sections; RP2350 has a newer PIO version |
| DMA channel count, DREQ numbers, ring/chain features | Chip datasheet, DMA chapter; SDK `hardware/dma.h` | DREQ table, channel control register description |
| Inter-core FIFO depth, spinlock count | Chip datasheet, SIO chapter; SDK `pico/multicore.h` docs | SIO section (SDK docs state FIFO depth per chip) |
| Watchdog counter width and max period; tick source | Chip datasheet, watchdog chapter; SDK `hardware/watchdog.h` | Note the SDK doc: `delay_ms` is only milliseconds if the watchdog tick gives 1 MHz |
| Clock speeds and limits, voltage/frequency | Chip datasheet, clocks and electrical characteristics | Maximum ratings and recommended operating conditions |
| GPIO electrical limits, pad behaviour, pull-ups | Chip datasheet, GPIO and electrical sections | Includes errata that change pad behaviour |
| Silicon bugs | Errata appendix of the chip datasheet (RP2350) and the RP2040 datasheet errata section | Read all entries that touch peripherals you use; note the stepping from the chip marking / `picotool info` |
| SDK function behaviour, config macros | SDK API reference for the pinned version, and headers in the SDK checkout | Header comments are authoritative; many `PICO_CONFIG` macros document defaults |
| Boot, UF2, partition and secure boot behaviour (RP2350) | RP2350 datasheet, bootrom chapter | Partition tables, UF2 targeting, secure boot, OTP |
| picotool options | picotool README or `picotool help <command>` for the installed version | Options differ by release |

## How to fetch and search
- Download the datasheets from the Raspberry Pi documentation site (RP2040 and RP2350 datasheets, Pico-series C/C++ SDK book).
- `pdftotext -layout rp2350-datasheet.pdf ds.txt` then `rg -n "family ID|partition table" ds.txt`.
- Record document revision and date next to the constants you derive.
- Put the source beside each constant:
  ```c
  /* From <flash chip datasheet> rev <n>, section <x>. */
  #define FLASH_SECTOR_ERASE_MAX_MS  TODO_FROM_DATASHEET
  ```
- Derived values carry the formula and the source of each input.

## Budget formulas (inputs from documents)
- Flash wear: `E x S x P` where `E` = erase endurance per sector (flash chip datasheet), `S` = record slots per sector, `P` = sectors rotated.
- Flash write stall: erase time + program time x pages (flash chip datasheet), during which interrupts are off (`flash_safe_execute`) and XIP is unavailable.
- Watchdog period must exceed: longest legitimate gap + flash stall + startup time.
- PIO clock divider: `f_sm = f_sys / divider` (SDK `sm_config_set_clkdiv`); bit time = instructions per bit / `f_sm`.
