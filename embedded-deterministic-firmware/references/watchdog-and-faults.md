# Watchdog and fault handling

## Watchdog

Feed an independent watchdog (window or independent, as the part provides)
from a **health check**, not from a raw timer interrupt and not from "the
loop is still in `for(;;)`".

The health check should require, at least:

- The period source is still being serviced (epoch counter advancing).
- Cooperate high-water mark is under budget (or a bounded number of Aux
  overruns is allowed and counted).
- Outputs are in range.

Enable the watchdog **last** in bring-up, after clocks, GPIO safe states,
and the first successful period. Size the timeout from the worst-case
period work plus any flash erase/program you might do off-path, using the
datasheet, not a guess.

A family skill will name the concrete peripheral (STM32 IWDG/WWDG, Pico
watchdog). This skill only requires that one is actually **used**. Enabling
the HAL/SDK module in a config header and never feeding the watchdog is
not supervision. Treat that omission as a defect when you find it.

## Fault handlers

- `HardFault` (and the family equivalents): breakpoint if a debugger is
  attached, then spin, or reset into a safe image if that is the product
  policy. Do not call `printf` or HAL delay from the fault handler.
- A foreground `Error_Handler` used during init may blink a LED. Once the
  period loop is running, prefer a counted fault, a safe output, and a
  defined resync or reset; an infinite blink-and-delay loop is a hang, not
  a recovery.
- Consecutive period-source timeouts should trigger a documented resync
  (for example a converter reset or a frame-alignment pattern) after a
  fixed streak, then clear the streak on the next good epoch.
- On a single bad epoch: hold last published data, do not update the
  controller, still advance the Wheel, and count the failure.

## Safe outputs

Actuators power up at a documented safe code. After a fault, write that
code and invalidate any "last written" cache so the next valid command
will refresh the part. Range-check values even after a CRC or sequence
check has passed.
