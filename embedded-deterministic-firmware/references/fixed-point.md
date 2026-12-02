# Fixed-point math on the period path

## Prefer integers even on an FPU core

A single-precision FPU makes `float` cheap for off-path work (host tests,
slow configuration, logs). On the period path, prefer integer Q-format
anyway:

- Worst-case time does not depend on denormals, rounding mode or a `libm`
  path (notably `sqrt`).
- Saturating overflow is explicit.
- The same module compiles on a host and on a core without an FPU.

Never use `double` on a microcontroller period path. If some off-path code
is float, convert at the module edge only.

The family STM32 skill's "float is fine on M4F/M7" advice applies to soft
control loops. For a hard period, follow this page.

## Q-format and shifts

- Store gains and integrators as integers. Document the Q-format of each
  field (a right-shift applied after a saturating multiply-accumulate is a
  typical pattern).
- Apply the shift with a documented signed rule (for example sign-magnitude
  toward zero) so host tests can match silicon.
- Keep 64-bit intermediates for gain products. Provide saturating add and
  multiply helpers; a raw `a * b` on `int64_t` is undefined on overflow.
- Clamp to the actuator range **after** the shift, then quantize. Expose a
  saturated narrow type only at the telemetry or DAC edge.

## Control law

- Velocity-form or positional-form PID is a design choice; changing form is
  a retune, not a drop-in. Document it.
- Anti-windup: stop integrating, or back-calculate, when the output is
  saturated and the error would push further. Test with an unreachable
  setpoint and a release.
- Stage a long PID across Wheel slots if needed (for example one axis per
  epoch) so each period's math stays inside the budget. The second stage
  must be a no-op when the first stage saw an invalid sample.
- Integer amplitude from in-phase and quadrature means is
  `isqrt(I*I + Q*Q)` with saturating squares, not `sqrtf`. A bit-by-bit
  integer square root on a 64-bit input is bounded (~32 iterations) and can
  be striped one channel per publish row.

## Host tests

The math module includes no HAL or SDK header. Host tests cover saturation,
shift rounding, anti-windup recovery, and a known input to the integer
square root (perfect squares and the values just below them).
