# Register-level and bare-metal access

## Init versus transfer

It is fine to use a vendor HAL or SDK to **initialise** a peripheral (clocks,
GPIO alternate functions, baud, SPI mode). Once the period loop is running,
**transfers on the critical path** should program the peripheral registers
directly: load the transfer size, start the frame, poll the FIFO status flags,
read and write the data registers, then wait for end-of-transfer and clear
flags.

After that hand-off, do not call the HAL/SDK transfer APIs (`TransmitReceive`,
interrupt or DMA variants) on the same instance. Two owners of `TSIZE` / start /
end-of-transfer will fight.

## Timeouts in cycles, not ticks

A millisecond tick (`HAL_GetTick`, `sleep_ms`, and similar) is too coarse for a
period of tens or hundreds of microseconds, and it depends on a tick interrupt
that can itself jitter the loop.

- Enable the CPU cycle counter (on Cortex-M: `DWT->CYCCNT` after
  `CoreDebug->DEMCR` trace enable; on RP2040/RP2350: the SDK timer or a PWM
  counter if you do not have DWT).
- Every polled wait has a cycle budget. On expiry, abort and put the peripheral
  back in a known state (clear flags, disable the engine, drop chip-select).
- Convert cycle deltas to microseconds only for telemetry, with a 64-bit
  intermediate: `(delta * 1_000_000) / SystemCoreClock`, saturating.

`UINT32_MAX` as "wait forever" is acceptable only at a bench bring-up switch,
never in the production period path.

## Overlapping buses

When several peripherals must move in the same epoch (for example four SPI
masters reading one ADC each), poll them **interleaved** in one function so
their clocks overlap. Starting bus 1, waiting for it to finish, then starting
bus 2 serialises the epoch and blows the budget.

Launch order can be chosen so the lane that also carries the data-ready sample
starts first (easier to trigger a logic analyser). That is an observability
choice, not a protocol requirement.

## GPIO on the period path

Avoid HAL toggle helpers that take a driver lock. Write the port set/reset
register (on STM32, `BSRR`: lower half sets, upper half resets) so a toggle is
a few cycles and needs no critical section. Keep the pin configuration in the
init path, not in the loop.

## Chip-select and data-ready

Assert all related chip-selects together at epoch open if the datasheet allows
it; deassert each lane when that lane's receive FIFO is drained, not after a
shared wait. The data-ready wait itself belongs in the **read** path, with a
timeout, not as a "skip this epoch if the pin is still high" test in `main`
that silently drops periods.
