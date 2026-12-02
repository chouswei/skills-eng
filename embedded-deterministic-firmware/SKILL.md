---
name: embedded-deterministic-firmware
description: >-
  Use when designing, reviewing or debugging bare-metal (or non-preemptive)
  microcontroller firmware that must meet a hard period: register-level I/O,
  static allocation, bounded work, ISR discipline, fixed-point math, cooperating
  state machines, watchdogs, and cycle-accurate jitter measurement. Cross-MCU;
  pair with stm32-firmware or pico-firmware for family toolchains and pin facts.
metadata:
  version: 1.0.0
---

# Embedded deterministic firmware

A method for firmware whose period-to-period timing must be predictable. It is
not a replacement for the family skills: use [stm32-firmware](../stm32-firmware/SKILL.md)
or [pico-firmware](../pico-firmware/SKILL.md) for clocks, flash, SDKs and
part-specific numbers. Use this skill when the job is the loop itself.

## When to use

- A hardware event (data-ready pin, timer update, sync pulse) must be serviced
  every period, with a known worst-case cost and no dropped periods.
- You are tempted to put command handling, telemetry, `printf`, or an RTOS task
  on the same path as sampling or actuation.
- You need to prove jitter, not just that "it usually keeps up".

## Rule zero

Electrical limits, FIFO depths, clock trees, and protocol timings come from the
current datasheet, reference manual and errata. A constant with no source is a
bug. Family lookup tables live in the STM32 and Pico skills.

## Core contract

One external or hardware-timed event is the **sole owner of time**. Each time it
fires, firmware must:

1. Acknowledge or read the source (one "epoch").
2. Run a bounded, named set of cooperative actions.
3. Be ready for the next event, or take a safe, observable recovery.

The loop is cooperative inside the period. An RTOS, if present at all, must not
steal the critical path. Bad epochs still advance the schedule; observers must
never see a stuck phase on a healthy link.

## Pattern index

| Need | Practice | Reference |
|---|---|---|
| Peripheral I/O with known latency | Drive registers (or a thin HAL-init, register-transfer path). Time out on a cycle counter, not a millisecond tick. | [register-bare-metal.md](references/register-bare-metal.md) |
| Memory | Static buffers only on the hot path. No heap. Bound every loop. | [memory-and-loops.md](references/memory-and-loops.md) |
| Interrupts | Short ISRs; one owner per resource; explicit priority tiers; seqlock or ring buffer instead of long critical sections. | [isr-and-critical.md](references/isr-and-critical.md) |
| Math | Integer Q-format, saturating MAC, integer square root. No `libm` on the period path. | [fixed-point.md](references/fixed-point.md) |
| Structure | A always-advancing Wheel plus a gated Aux for commands. Stripe expensive work across periods. | [state-machines.md](references/state-machines.md) |
| Supervision | Feed a watchdog from a health check; faults go to a defined safe output. | [watchdog-and-faults.md](references/watchdog-and-faults.md) |
| Proof | Cycle-counter high-water marks, a visible phase, sequence numbers, and a settle-then-measure method. | [timing-jitter-verification.md](references/timing-jitter-verification.md) |
| The loop itself | Read source, cooperate, measure, then the cheapest last tier. | [cooperative-loop.md](references/cooperative-loop.md) |

## Architecture defaults

- The foreground loop waits on the period source, then calls one cooperate
  function. It does not "also do other work when it has time" without a budget.
- Work that cannot finish in a small, measured worst case is striped across
  periods, or runs only at a Wheel gate.
- Data published to a host or to another context is double-buffered (fill, then
  flip). Readers never see a half-updated record.
- Outputs power up in a defined safe state. A fault path returns them there.
- Compile-time asserts lock buffer sizes, shift counts and frame lengths.

## Anti-patterns

- `HAL_Delay`, blocking `printf`, or any wall-clock wait inside the period.
- `malloc` / `new` / RTOS heap allocation after init.
- Variable-cost work whose duration depends on data or on a host command, unless
  it is the single, documented Aux path.
- Putting publish, control and actuation all on every epoch when they can be
  striped.
- Measuring "service done" after a variable telemetry pump, so the high-water
  mark lies about the real budget.
- Reporting phase or sequence only on good epochs.

## Hand-off checklist

- Period source, period, and the documented worst-case budget (with margin).
- Tier list and Wheel table (what runs every epoch, what is striped, where Aux is gated).
- High-water marks after a settled run, and how they were measured.
- Heap/stack from the map: hot-path allocation is static; any leftover heap is
  explained (C library only, never used on the period path).
- Watchdog: fed, or explicitly absent (do not silently omit it).
- Anything unverified, listed explicitly.
