# Persistent settings in internal flash

Sources used for the facts below: RM0394 (STM32L41x-L46x reference manual, "Embedded Flash memory" chapter,
sections on ECC, program/erase operations, erase and programming sequences, error flags) and the STM32L4 HAL
flash driver headers/source. **Other families differ** (L4+, G0/G4, F4, H7 and others use different
granularity, banks and sector layouts). Re-read the RM of your part before relying on any statement here.

## What the hardware does (L4 group, from RM0394)
- Erased state is all ones. Page erase is the smallest erase unit; mass erase exists. The RM states the page size for its devices; **read it, do not remember it**.
- Programming is in 64-bit double-words (the flash stores 72 bits per double-word including ECC). Byte and half-word writes set SIZERR; unaligned double-word writes set PGAERR.
- Programming a location that is not erased sets PROGERR, except when the data written is all zeros.
- Before erase or program: check BSY clear and clear previous error flags, otherwise PGSERR is raised.
- FLASH_CR is locked after reset; unlock with the documented key sequence; a wrong key sequence locks it until reset and raises a bus error.
- While a program or erase is in progress, **any flash read stalls the bus** until it completes (RM0394, program/erase section). The CPU executing from flash, vector fetches, and DMA reading flash all wait. Dual-bank parts may differ: check the RM.
- Success of a program or erase is **not guaranteed if aborted by reset or power loss** (same section). Design for torn writes.
- ECC: single-bit errors are corrected (flag ECCC); two-bit errors raise ECCD and an NMI (ECC section). Reading a location left half-programmed by a power loss could therefore fault. Make the NMI handler and boot-time scan tolerate it, and test it on a bench (interrupt a write by removing power; repeat).
- Timings (page erase, double-word program) and endurance/retention are in the **DS "Flash memory characteristics"** table, not the RM.

## HAL calls (STM32L4 HAL)
```c
HAL_FLASH_Unlock();
FLASH_EraseInitTypeDef e = { .TypeErase = FLASH_TYPEERASE_PAGES, .Banks = bank, .Page = page, .NbPages = 1 };
uint32_t page_error;
st = HAL_FLASHEx_Erase(&e, &page_error);                 /* page_error == 0xFFFFFFFF means all erased */
st = HAL_FLASH_Program(FLASH_TYPEPROGRAM_DOUBLEWORD, addr, (uint64_t)data64);
HAL_FLASH_Lock();                                        /* always lock again, also on error paths */
```
`Page` and `Banks` come from the address and device layout (RM memory map). The HAL polls with a timeout;
on error read `HAL_FLASH_GetError()`. Check every return value. Do not call these from an ISR.

## Layout
- **Reserve** the settings page(s) in the linker script by shrinking the flash region the program may use and defining a separate region at a page-aligned address:
```ld
MEMORY {
  FLASH    (rx) : ORIGIN = <flash_base>,          LENGTH = <flash_size - settings_size>
  SETTINGS (r)  : ORIGIN = <flash_base + flash_size - settings_size>, LENGTH = <settings_size>
}
__settings_start = ORIGIN(SETTINGS);
__settings_end   = ORIGIN(SETTINGS) + LENGTH(SETTINGS);
ASSERT((__settings_start % <page_size>) == 0, "settings region not page aligned")
```
Values (`flash_size`, `page_size`) come from the DS/RM for the exact part; derive them from one place and assert.
- Place settings at the **end** of flash (away from the vector table and image growth), or in a dedicated bank if you need read-while-write.
- Never let a programming tool's "erase all" be your normal path; use page-selective download so settings survive updates, or treat "defaults after update" as a conscious choice.
- Use **two pages** (ping-pong) when the data must never be lost: one active, one spare.

## Record format
```c
typedef struct __attribute__((packed, aligned(8))) {
    uint32_t magic;        /* distinct non-0xFFFFFFFF, non-0 constant */
    uint16_t version;      /* layout version */
    uint16_t length;       /* payload bytes */
    uint32_t seq;          /* monotonically increasing, for newest-wins */
    uint8_t  payload[N];   /* gains etc.; fixed-size integer/float fields */
    uint32_t crc32;        /* over magic..payload, algorithm fixed and documented */
} settings_record_t;       /* total size padded to a multiple of the program granularity */
```
- Pad the record size to the program granularity and fill unused bytes with 0xFF so no partial double-word is needed (RM: complete a lone word with the erase value).
- Use explicit-width fields and fixed endianness; avoid compiler-dependent padding in the CRC range.
- Magic marks "a record starts here"; **an all-ones slot means empty**. CRC decides validity. Optionally write the magic last (in its own double-word) so a torn record is not mistaken for complete; CRC still decides.
- Version: on load, reject unknown versions; migrate older ones explicitly.

## Append and wear levelling
- Within a page, append each new record in the next erased slot; the newest valid record (highest `seq` with good CRC) wins. A page then absorbs `slots_per_page` saves per erase.
- When the page is full: erase the **other** page, write the current settings first there, then (optionally) erase the old page later. At every instant one page holds a valid record.
- Endurance budgeting formula is in datasheet-lookup.md; the endurance figure is in the DS.
- Scan on boot: iterate slots, stop at the first all-ones slot; take the newest record that passes magic, version, length and CRC.

## Write only when changed
- Keep a RAM copy of the **stored** payload. Save only if `memcmp(&current, &stored, sizeof stored) != 0` on the serialized, quantized form (compare bytes, not floats with `==`; reject NaN).
- A protocol "save" command that carries identical values must be a no-op.
- Rate-limit: minimum interval between saves, and coalesce rapid changes (save once after the host stops changing values for a defined quiet time, or on explicit commit). Both thresholds are requirements decided with the product owner.
- Never save from the control ISR or at control rate. Schedule from the main loop when the system is in a state that tolerates a bus stall; consider holding outputs during the operation.
- Do not write defaults to flash on first boot unless needed; "no valid record" simply means "use compiled-in defaults". This saves a wear cycle and keeps virgin units distinguishable.

## Defaults and validation
- First boot (all slots empty) or any bad CRC or version: load compiled-in defaults, report the cause (counter or flag in the status command).
- After the CRC passes, still range-check: finite floats, each gain inside its allowed limits; out-of-range means defaults (or last-known-good) plus a fault flag. A valid CRC proves integrity, not sanity.
- Defaults live in one `const` struct with units documented.

## Timing and the rest of the system
- Worst-case erase and program time: DS table. Total save duration = erase (when needed) + program time x double-words, plus polling overhead. Treat the sum as a stall budget during which interrupts are delayed.
- The independent watchdog keeps counting during the stall: its timeout must exceed that budget plus margin (see watchdog-faults.md), or feed it in a safe place between steps (page erase is one blocking call in HAL; programming can be split by double-word).
- Only the main thread writes flash. Disable the control output update or have it tolerate late ticks. If the control loop must never miss a tick, use a part/bank arrangement the RM documents for read-while-write, or restrict saves to a quiescent state.
- Low supply during a write is a hazard: check the brown-out reset setting (option bytes, RM) and ideally refuse to save when the supply monitor says marginal.
- Flush or invalidate flash caches after erase if you hand-write the sequence (HAL does it in its erase path; hand-written code uses the instruction/data cache reset bits (ICRST/DCRST) in FLASH_ACR, per RM0394).
- Option bytes are separate non-volatile settings (watchdog selection, read protection, brown-out level); changing read protection level can trigger a mass erase (RM). Do not edit them from application code casually.

## Tests (see testing-pitfalls.md for the harness)
- Host: fake flash that enforces erase/program rules (error when programming non-erased non-zero data, alignment, granularity), then run: empty, one record, many records with wraparound, corrupted CRC, truncated record, power-loss injection after each double-word.
- Target: save, power-cycle, read back; change nothing, save again, confirm the write counter did not move; fill a page and confirm the rotation; pull power during a save repeatedly and confirm the unit boots with the old or new record, never garbage.
