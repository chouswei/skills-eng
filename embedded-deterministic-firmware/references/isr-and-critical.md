# ISR discipline, priorities and critical sections

## Short ISRs

An ISR may copy or flag, then return. It may not block, parse a protocol,
run a control law, erase or program flash, or call `printf`.

A typical UART receive ISR increments a counter, pushes one byte into a
fixed ring, and re-arms the receive. Parsing, dispatch and reply happen in
the gated Aux, in the main loop.

## Priority tiers

Name the tiers in the bring-up notes and set them once:

- The period source and its data movers sit in the highest tier you actually
  use. If the production path is **polled** (register master, no transfer
  interrupt), do not leave a high-priority unused interrupt enabled "in case".
- Host and actuator UART or DMA live in a lower tier than the period source.
- Debug UART is lower still.
- A 1 ms timebase (SysTick or a timer) must exist if the HAL/SDK delay and
  stamp functions are used off the hot path, but it must not be higher than
  the period source, and the cooperate function must not call `Delay` at all.

Check the vector file: a missing `SysTick_Handler` (or the family equivalent)
that falls through to `Default_Handler` will hang the first tick and destroy
any timeout that uses the millisecond clock. Reload the timebase after you
change the PLL. Those family pitfalls are in the STM32 skill.

## Crossing contexts without a long critical section

Prefer structures that do not need to mask interrupts for more than a few
stores:

- **Single-writer ring** for ISR-to-main bytes (power-of-two mask on head/tail).
- **Fill-and-flip** slabs for published records.
- **Seqlock**: the writer increments a sequence after a coherent multi-word
  update; the reader snapshots the sequence, copies the words, and retries or
  skips if the sequence changed. A skip is counted. This is enough when the
  writer is the cooperate function and the reader is a later tier in the same
  loop (or a lower-priority ISR that can tolerate a missed refresh).

GPIO set/reset registers already avoid a driver lock; do not wrap a BSRR-style
toggle in `__disable_irq`.

If you must mask interrupts, keep the window to a few stores, and count the
cycles in the same high-water mark as the rest of the cooperate function.

## Ownership

One owner per resource. The period loop owns the sampling buses and the
actuator write path. The Aux owns the command UART transmit path, and only
runs when the Wheel opens a gate. DMA completion callbacks must not touch
state the Aux or the Wheel also writes, except through the ring or seqlock.
