# State machines: Wheel, gated Aux, and bring-up

## Two cooperating machines

Decompose a deterministic periodic engine into exactly two machines:

- A **Wheel**: one state per period, modulo `N`. It **always** advances, on
  good and bad epochs alike. It owns sampling, striped publish, control
  steps and actuation.
- An **Aux**: command parser, protocol handler or slower sequencer. It
  advances **at most one transition** per call, and only when the Wheel
  opens a **gate** at designated phases.

The Aux is the only permitted source of overrun ("deterministic unless
commanded"). Nothing else may.

Choose `N` so that `N` times the bytes or work units per tick equals a
natural host frame, or a convenient multiple of the control rate. Phase
`0` is a useful latch or frame-start point. Put gates where Wheel work is
already light. Do not move gate positions at run time: the table is a
compile-time contract.

Expose the current Wheel phase (`f % N`) on every telemetry frame, including
during source errors. Hosts use it to see that the schedule is still alive.

## Locked tier order

Give the cooperate function a fixed tier list, for example:

1. **R** — ingest the sample (or invalidate it).
2. **P** — striped publish and/or a control-law stage.
3. **M** — actuator stripe and any period-rate pin toggle.
4. **C** — Wheel dispatch, including Aux gates.
5. Measure high-water marks.
6. **S** — the cheapest last tier (a few bytes into a UART data register).

Capture the "service done" timestamp **before** the last cheap, possibly
variable tier, so the pump cannot pollute the budget.

On a failed source read: hold the last published values, skip the control
update, still run M/C/S, and still increment the Wheel.

## Bring-up and mode machines

A slower, pollable machine for power-on of an actuator or radio (off, init,
clocks running, armed, enabled) is separate from the Wheel. Poll it from a
light Wheel slot until it reaches the enabled state, then stop polling.

A coarse app-level mode (`INIT`, `CONFIG`, `RUN`, `ERR_…`) is for logs and
faults. It must not replace the Wheel: once `RUN` starts, the Wheel turns
even while a fault flag is set, until a defined reset path is taken.

## Anti-patterns

- Letting the Aux run on every epoch, or at data-dependent times.
- Allowing an ISR or a 1 Hz housekeeping path to write the same state the
  Aux owns.
- Reporting phase only on good epochs.
- One giant `switch` that mixes period work with command parsing.
