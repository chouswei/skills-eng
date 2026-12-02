# The cooperative loop

## Shape

```
enable cycle counter
init clocks, GPIO safe state, peripherals
bring-up (no watchdog yet)
clear schedule state
loop:
    wait for the period source (timeout → count, maybe resync)
    record source-wait cycles
    cooperate(result, sample, now)
    # cooperate does: ingest or hold-last, striped work,
    # Wheel dispatch, snapshot high-water marks, cheap last tier,
    # then increment the epoch
```

There is a single cooperate function. New periodic work is a new row in
the Wheel table or a new striped step, not a second ad-hoc call from
`main`.

## Applying the pattern to a new source

The source does not have to be a data-ready pin. A timer update, an
external sync edge, or a capture event can own time. Replace only the
wait; keep the cooperate structure, the Wheel, the three high-water
marks, and the "bad source still advances phase" rule.

## Gating debug I/O

Periodic logs on a debug UART are a compile-time switch, off in the
timing-critical image. A 1 Hz heartbeat, if required, is produced from a
Wheel slot or from a lower-priority context, never by a `Delay` in the
loop.

## Related family practice

Bring-up order, flash, and peripheral recipes stay in
[stm32-firmware](../stm32-firmware/SKILL.md) or
[pico-firmware](../pico-firmware/SKILL.md). When a family recipe and this
loop disagree on the hot path (for example "use DMA in the data-ready
ISR" versus "poll registers in the foreground because the epoch is short
and must overlap several buses"), this skill wins for the period path;
say so in the hand-off.
