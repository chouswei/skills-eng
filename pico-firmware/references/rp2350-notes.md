# RP2350 differences (brief) and where to read more

This is a map, not a manual. Authority: the **RP2350 datasheet** (chapter and section names below are from the datasheet's
table of contents), the **Pico-series C/C++ SDK book**, and the picotool README. Chip stepping matters: read the errata
appendix (Appendix D, "Errata") for the stepping you have and re-check behaviour notes that mention stepping (for example the datasheet notes
changes "as of RP2350 A3").

## Arm or RISC-V
- RP2350 has two Arm Cortex-M33 cores and two Hazard3 RISC-V cores; **two cores run at a time**, chosen per core at reset.
  The selection is sampled from an OTP register (`ARCHSEL`) when a processor is reset; defaults and permitted values depend on OTP
  critical flags (datasheet, Processor subsystem chapter and bootrom section 5.1.20 "Automatic architecture switching").
- SDK platforms: `-DPICO_PLATFORM=rp2350-arm-s` (Arm, secure; what `rp2350` means) or `rp2350-riscv`. A binary built for one architecture is a different image
  from the other (different UF2 family ID). RISC-V needs a RISC-V toolchain.
- Build separate directories per platform. Run the test suite on the architecture you ship.
- picotool: `picotool reboot -c arm|riscv` asks the bootrom to boot a chosen CPU "if possible" (README).
- Secure boot is available on Arm only: the datasheet states that enabling secure boot disables the RISC-V cores.

## Partitions, UF2 families and flash layout
- Bootrom chapter 5: "Partition tables" (5.1.2), "Flash permissions", "A/B versions", "UF2 targeting" (5.1.18).
- Without a partition table, the bootrom accepts only certain UF2 family IDs (the standard Arm-secure, RISC-V and data IDs) and downloads to the start of flash.
  With a partition table, UF2 downloads target a partition according to its accepted family IDs and flash permissions, and A/B partitions update the non-booting side.
- Consequences for firmware: your **storage region must be inside a partition you own** if a table exists, and an update tool must not erase it.
  Inspect and create tables with `picotool partition info|create`; load into a partition with `picotool load -p <partition>` or `--family`; `--ignore-partitions` writes absolute addresses (use with care). The README describes each option.
- UF2 files carry a family ID: check what your build produced with `picotool uf2 info` and that your update path matches the device's partition/family rules.

## Secure boot, signing, OTP
- Chapter 10, "Security": overview, secure boot, access control (GPIO/bus/DMA security attributes), OTP, glitch detector. Section 10.5 is the "Secure boot enable procedure".
- OTP (one-time-programmable) bits cannot be reverted: enabling secure boot, disabling a CPU architecture, locking debug or setting page locks are **irreversible** on that chip. Practice on sacrificial boards, script the procedure, and back up keys offline.
- `picotool seal` signs/hashes images; `picotool otp ...` reads/writes OTP. Use the README and the datasheet's procedure; do not improvise bit values.
- Decide key management and signing in CI deliberately; a lost key on a secured device means no more updates.
- Arm-NS and TrustZone partitioning exist (platform `rp2350-arm-ns` appears in the bootrom UF2 family list); this needs a separate design pass (SDK book, "security" sections).

## Differences that touch common firmware code
- **PIO** is a newer hardware version (use `.pio_version`; RP2350 default is version 1, RP2040 is 0). Datasheet PIO chapter lists additions and counts.
- **Inter-core FIFO** depth differs per chip (SDK `multicore.h` docs), and RP2350 adds doorbells (not on RP2040).
- **Watchdog** max period and tick differ; the SDK doc states each. Check `watchdog.h`.
- **Flash operations** are documented as bootrom APIs (datasheet 5.4 "Bootrom APIs"); use the SDK wrappers (`flash_range_*`, `flash_safe_execute`), which handle the details.
- **DMA** differs between the chips; do not reuse RP2040 channel counts or DREQ numbers. Datasheet DMA chapter and `hardware/dma.h`.
- **Clocks, power, GPIO and pad behaviour** may differ; errata may affect specific steppings: read Appendix D. Use board header macros for memory sizes, not literals.
- OpenOCD: needs a recent upstream or the Raspberry Pi fork; use `target/rp2350.cfg`. Debug both cores as two targets.

## Quick checklist when porting RP2040 code
1. Pin the platform and board; rebuild from a clean directory.
2. Replace literal flash/DMA/FIFO numbers with SDK macros or datasheet-derived constants.
3. Re-assemble PIO programs for the target version; re-measure timing.
4. Re-test flash storage with the partition layout in use.
5. Read errata for peripherals in use.
6. Update CI to build and test both chips if both are supported.
