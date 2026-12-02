# Dual core, and flash storage

## Dual core (multicore)
- Core 0 runs `main`. Start core 1 with `multicore_launch_core1(entry)` (from `pico/multicore.h`); it must be in its reset state
  (system reset or `multicore_reset_core1`). `multicore_launch_core1_with_stack` lets you size core 1's stack.
- Decide ownership up front: for example core 0 = USB/protocol/storage, core 1 = time-critical I/O. Each peripheral and each DMA
  channel has one owner core. Interrupts are per core: `irq_set_enabled` affects the calling core's NVIC.
- **Inter-core FIFO**: the SDK says the FIFOs are a precious resource used by core 1 launch and by the multicore lockout functions (and by RTOS SMP ports),
  and suggests `queue_t` for application data transfer. FIFO depth differs per chip (SDK docs state it). Use `queue_init`/`queue_try_add`/`queue_try_remove` (`pico/util/queue.h`), which is multicore-safe.
- **Shared state**: hardware spinlocks (`spin_lock_claim_unused`, `spin_lock_blocking`/`spin_unlock`) for very short critical sections;
  `mutex_t` for longer ones (do not use from IRQ); `critical_section_t` to also block IRQs on the local core. Spinlock count is in the datasheet SIO chapter;
  the SDK reserves some. Keep critical sections to a few instructions.
- Cross-core volatile flags need correct ordering: for multi-field handoff use a queue or a spinlock rather than hoping `volatile` is enough; memory ordering and the `__dmb()` barrier matter on these cores.
- Each core has its own stack; check high-water marks. `printf` from both cores is serialised by a lock; avoid it on the time-critical core.
- If core 1 runs code from flash (XIP) it competes for the XIP cache; time-critical loops go in RAM with `__not_in_flash_func`.
- Debuggers and reset: OpenOCD exposes both cores as separate targets.

## Flash is XIP: why writes are dangerous
Flash is executed in place. While erasing or programming, flash cannot be read, so **no code or data may be fetched from flash**: no
ISR in flash, no code on the other core, no DMA reading flash. The SDK's `pico/flash.h` states this and provides the supported mechanism.

### flash_safe_execute
`int flash_safe_execute(void (*func)(void *), void *param, uint32_t enter_exit_timeout_ms)`
- Runs `func` with interrupts disabled on the calling core and the other core held out of flash. The callback is where you call
  `flash_range_erase`/`flash_range_program`.
- Returns `PICO_OK` on success, `PICO_ERROR_TIMEOUT` (it may have run), `PICO_ERROR_NOT_PERMITTED` (unsafe state; the function did not run), or `PICO_ERROR_INSUFFICIENT_RESOURCES`. **Check it** (`hard_assert(rc == PICO_OK)` is what the SDK example does; for production handle failure).
- With `pico_multicore`, the **other core must call `flash_safe_execute_core_init()`** (or `multicore_lockout_victim_init()` in older code) so it can be paused; otherwise the SDK cannot guarantee safety and refuses (an assert in debug builds by default, `PICO_FLASH_ASSERT_ON_UNSAFE`; otherwise `PICO_ERROR_NOT_PERMITTED`).
  `PICO_FLASH_ASSUME_CORE0_SAFE` / `PICO_FLASH_ASSUME_CORE1_SAFE` exist for cases where a core never touches flash; use only when true.
- FreeRTOS SMP has its own integration; mixing FreeRTOS and bare multicore is unsafe (SDK header lists the cases).
- Lockout alternative: `multicore_lockout_victim_init()` on the victim core, `multicore_lockout_start_blocking()`/`_end_blocking()` (or the `_timeout_us` variants) on the writer. Prefer `flash_safe_execute`, which wraps this.
- Single-core-only programs: `flash_safe_execute` still gives the right interrupt handling; do not hand-roll `save_and_disable_interrupts`.
- Everything stalls during the operation: USB, UART RX overrun risk, PIO FIFOs starving if fed by CPU, missed timer ticks. DMA continuing from RAM buffers is fine. Budget the stall (flash chip datasheet erase/program times) and avoid writing during critical phases.

### Erase and program granularity
`hardware/flash.h`:
- `flash_range_erase(flash_offs, count)`: offset aligned to `FLASH_SECTOR_SIZE`, count a multiple of it. Erase sets bits to one.
- `flash_range_program(flash_offs, data, count)`: offset aligned to `FLASH_PAGE_SIZE`, count a multiple of it. Programming can only clear bits; to set bits again, erase the whole sector.
- Offsets are **flash offsets** (from the start of flash), not addresses. Read back through the XIP window: `(const uint8_t *)(XIP_BASE + offset)`.
- Use the SDK macros. Their values belong to the SDK/chip; the flash chip's datasheet is the authority on timing, endurance and whether a page may be programmed several times between erases.

## Storage layout
- Keep storage **beyond the program image**: the linker provides `__flash_binary_end` (end of the binary in flash). Compute the first free sector from it, or fix the storage at the **end** of flash: `PICO_FLASH_SIZE_BYTES - n * FLASH_SECTOR_SIZE`. Assert at startup (and at link/build time where possible) that the image does not reach the storage.
- With `copy_to_ram` or RP2350 partitions the layout differs; with a partition table the storage must be inside a partition you own (RP2350 datasheet bootrom chapter; see rp2350-notes.md).
- Dedicate at least two sectors when data must never be lost (ping-pong). A programmer that erases all flash (including `picotool erase`/some SWD flows) wipes settings; document it.
- Before use, confirm the board's real flash size (board header vs chip datasheet).

## Record format and append
- Record size padded to a multiple of `FLASH_PAGE_SIZE` so each record is one page-program, filled with 0xFF in unused bytes. One record per page is the conservative design; programming parts of a page several times between erases depends on the flash chip, so check its datasheet before packing records tighter.
```c
typedef struct {
    uint32_t magic;      /* identifies a record start; not 0 and not 0xFFFFFFFF */
    uint16_t version;    /* layout version */
    uint16_t length;     /* payload length */
    uint32_t seq;        /* increasing counter: newest valid wins */
    uint8_t  payload[N]; /* fixed-width fields */
    uint32_t crc32;      /* CRC over everything before it; algorithm fixed and documented */
} record_t;
```
- Boot: scan slots in order; an all-0xFF slot is empty; the newest record whose magic, version, length and CRC verify wins. Then range-check the values (a valid CRC proves integrity, not sanity).
- Save: if the current sector is full, erase the **other** sector first, then program the new record there (so one valid copy always exists), then optionally erase the old one.
- **Write only when changed**: compare the serialized form to the stored one (bytes, not floats with `==`). Rate-limit and coalesce saves; never from ISRs; avoid at control rate.
- Defaults on first boot or any bad CRC; do not burn a write just to store defaults.
- A reset or power loss mid-write may leave a partial page; the CRC rejects it and the older record survives. Test by cutting power during saves.
- Wear budget formula in datasheet-lookup.md (endurance from the flash chip datasheet).
- Keep the `flash_safe_execute` callback minimal: it runs with interrupts disabled for the whole erase/program. Do only the flash calls and record a result; the SDK's flash example does exactly that.

## Tests
- Host: fake flash enforcing erase/program rules and injecting power loss; run the record log through empty, wrap, corruption and partial-write cases.
- Target: write from core 0 while core 1 runs a busy loop reading flash-resident data, with USB stdio active; confirm no crash and the other core resumes. Repeat with core 1 not initialised for lockout to see the expected refusal.
- Power-cut test during saves; verify the unit always boots with a valid record.
