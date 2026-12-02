# SPI ADC readback, DAC output, control loop

## External SPI ADC with a data-ready (DRDY) pin
Read the ADC's datasheet first. Everything below is a pattern; **frame length, word size, bit order, SPI mode
(CPOL/CPHA), clock limit, CS timing, status bits, CRC polynomial and initial value, and data-ready timing all come
from that datasheet**, as do register-write command formats.

**Flow**
1. DRDY falls (new conversion ready). An EXTI ISR (or a timer input capture) records a timestamp and starts the read.
2. The read is a DMA transfer (or interrupt-driven transfer) of the whole frame: status/response word, channel
   words, then CRC word if enabled. Keep CS low for the whole frame as the datasheet requires.
3. DMA complete ISR sets a flag or pushes the raw frame index into a small queue. The ISR does not compute.
4. Main/control context validates and converts.

**Validation, every frame**
- Compute the CRC the way the ADC datasheet defines (polynomial, init value, which words are covered, bit order).
  Many STM32 families have a CRC peripheral with configurable polynomial and reflection (check the RM for yours); or use a table-driven routine in a HAL-free module that is host-tested against the datasheet's example frames if it gives any.
- Check status bits (reset flag, ADC-ready, fault/overrange bits as defined by that part).
- Echoed command or ID bits, if the part returns them, catch lost sync.
- Count: frames ok, CRC errors, status faults, missed DRDY (DRDY arrived while a read was still running).
- On error: drop the sample, do not feed it to the controller, and decide explicitly whether to hold the last good value, go to a safe output, or flag a fault after K consecutive failures (K is a requirement, not a default).
- Make word alignment explicit: 24-bit words in a byte-oriented DMA need unpacking and sign extension; verify with a known input.

**Pitfalls**
- Reading inside the DRDY ISR with a polling SPI call: blocks everything. Use DMA/IT.
- DRDY pin may share the data-out line on some parts, or the part may deassert DRDY only after the read; follow the timing diagram.
- Chip select glitches while another SPI device shares the bus. Serialise bus access with one owner.
- Clock-domain mismatch: if the ADC is clocked from the MCU, jitter on that clock is noise.
- Wrong SPI mode shows up as plausible-looking but shifted data. Test with a fixed input and compare codes to expectation.

## DAC (internal peripheral or external SPI/I2C part)
- Single owner (the control loop). Keep `last_code` and the commanded value.
- **Write only when the quantized code changes**:
```c
static uint32_t last_code = DAC_CODE_UNKNOWN;       /* sentinel: first call always writes */
static inline void dac_update(uint32_t code) {
    if (code > DAC_CODE_MAX) code = DAC_CODE_MAX;   /* clamp first; max from the DAC's resolution */
    if (code == last_code) return;
    dac_write_hw(code);
    last_code = code;
}
```
- Compare **after** clamping and conversion to the integer code, not the float.
- Why it matters: fewer bus transactions and less output disturbance on parts with glitch energy; lower CPU time.
- Keep a policy for refresh: if the DAC can lose its state (brown-out, reset of the external part, bus fault), re-send the code on a defined event or interval derived from the requirement; "write on change" must not mean "never re-sync".
- Power-up/safe code is explicit; after any fault the DAC is set to the safe code, then `last_code` is updated or invalidated.
- On a write error return code, do not update `last_code`.
- Output ramp/slew limiting, if required, happens before quantization so that each step is a deliberate code change.
- Add a deadband (hysteresis) only if the requirement allows it, and document the resulting resolution loss.

## Fixed-rate control loop
- **Timebase**: a hardware timer update event at the loop rate (`Ts`), configured from the clock tree values you verified. The timer ISR does one of: (a) trigger an ADC/DRDY-synchronised conversion and set a flag, or (b) run a bounded-time control step. Option (a) with the step in a lower-priority context is safer when the step is long.
- Measure the step's worst-case execution time with a GPIO toggle or the DWT cycle counter (`DWT->CYCCNT`) and keep it well under `Ts` with an agreed margin. Count overruns (tick arrived before the previous step finished) and surface the counter.
- If sampling comes from the ADC's DRDY, make that the loop clock and use the timer only for timeouts.

**Block averaging**
- Accumulate `N` samples in a wide integer (check `N x max_code` fits the accumulator type: use a 32-bit or 64-bit accumulator and assert at compile time), divide at block end.
- Averaging cuts noise by about the square root of `N` for uncorrelated noise, and adds latency of about `N x Ts`, which lowers the achievable loop bandwidth. Choose `N` from the noise and bandwidth requirements.
- Decide whether the PID runs per sample (with filtered input) or per block; do not mix without intent, because `dt` for the integral and derivative terms must match the actual update period.

**PID essentials**
- Constant `dt`; precompute `Ki*dt` and `Kd/dt` when gains change, not every step.
- **Derivative on measurement**, not on error, to avoid kicks on setpoint steps; low-pass the derivative.
- **Anti-windup**: clamp the integrator to the output range, or use conditional integration (stop integrating when the output is saturated and the error pushes further in), or back-calculation. Test by commanding an unreachable setpoint and releasing it.
- Clamp output to the DAC range, then quantize.
- Bumpless changes: when gains or mode change, re-seed the integrator so the output does not jump (or accept and document a step).
- NaN/Inf guard on the output path for float implementations; fall back to the safe output.
- Gain updates arrive asynchronously (protocol): stage them in a shadow structure and swap at a loop boundary.

**Fixed-point vs float**
- On a **hard period loop** (see [embedded-deterministic-firmware](../../embedded-deterministic-firmware/SKILL.md)), prefer integer Q-format even on an FPU core, so worst-case time does not depend on denormals or `libm`. Use saturating 64-bit intermediates and document each field's shift.
- For **softer** control loops on cores with a single-precision FPU (for example Cortex-M4F, M33 with FPU, M7), `float` is acceptable: use `float`, never `double`, and use `f` literal suffixes. The FPU must be enabled at startup (CMSIS `SystemInit` does it when the build defines the FPU macros) and the build must use matching `-mfpu`/`-mfloat-abi` flags consistently for all objects.
- Cores without FPU: fixed-point (Q-format) with explicit scaling, saturating arithmetic, and 64-bit intermediates for gain products. Document each variable's Q format.
- Pick one and keep the interface types consistent; conversions at module edges only.
- Float equality is not a "changed" test for stored gains; compare bit patterns or integer-scaled values (see flash-settings.md).

## Tests for this layer
- Host: PID step response against a simulated plant, saturation recovery, constant-input averaging, overflow checks, DAC "no write when unchanged" using a fake `dac_write_hw` counter.
- Target: loop-period jitter via scope or DWT, overrun counter stays zero over a long run, ADC fault injection via a bad CRC test mode if the part supports one.
