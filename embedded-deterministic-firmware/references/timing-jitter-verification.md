# Timing and jitter verification

If you cannot answer "did we make the period on time?" from telemetry after
a run, the instrumentation is incomplete.

## Bedrock measurements

Keep at least three high-water marks, in microseconds derived from the
cycle counter:

1. **Source edge to start of work** (for example data-ready seen to the
   first transfer start). This is the re-arm margin.
2. **Cooperate wall time**, taken from entry to the snapshot **before** the
   cheap last tier.
3. **Span** (source-wait plus cooperate) or **re-entry slack** (end of
   cooperate to the next source edge).

Optional hooks on a multi-lane transfer (cycle count at first start, at
each lane complete, at end-of-transfer teardown) are for a logic-analyser
campaign, compiled in with a diagnostic switch.

## Visible proof on the wire

- Wheel phase, `0 .. N-1`, on every frame.
- A sequence number that advances when a new record is published. The host
  may miss values if it polls slower than the period; gaps are detectable.
- The high-water marks themselves, plus the last cooperate time, in a
  stats packet.
- Saturating counters for skipped arms, timeouts and Aux overruns.

## Settle, then measure

Boot and first-lock work will inflate high-water marks. After a documented
settle (many periods), **clear the high-water marks once**, then record a
steady-state run long enough to be honest (tens of seconds, several
back-to-back captures).

Pass gates are project-specific. Write them as numbers with units, for
example "cooperate high-water mark under X µs in steady state, source-to-
start under Y µs, no phase stalls over a Z-second capture." Do not treat a
single lucky run as a sign-off.

## What the scope is for

A logic analyser or oscilloscope on chip-select, clock, data-ready and an
optional "service running" GPIO confirms the cycle-counter story. Use it
when you change a transfer path or a budget. The on-target high-water
marks remain the regression signal you can capture without the analyser.

## Cheap last tier

A few writes to a UART data register can be tens of nanoseconds in the
steady state. Their cost may still vary at frame rollover. Leave them
**after** the cooperate snapshot so the budget you enforce is the one that
protects the next source edge.
