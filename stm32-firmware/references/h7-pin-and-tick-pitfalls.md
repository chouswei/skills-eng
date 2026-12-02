# STM32H7 tick and analogue-switch pitfalls

Family-specific; confirm each item in the reference manual and errata for your
exact part. The general deterministic rules are in
[embedded-deterministic-firmware](../../embedded-deterministic-firmware/SKILL.md).

## `SysTick_Handler` is not optional

GCC startup maps a missing `SysTick_Handler` weak to `Default_Handler` (an
infinite loop). `HAL_Init()` enables SysTick for the 1 ms HAL tick.

Without a handler that calls `HAL_IncTick()`:

- `HAL_GetTick()` never advances, so `HAL_Delay()` can block forever.
- Or the first SysTick interrupt hits `Default_Handler` and never returns.

Symptoms include a user LED stuck on before the first delay, or an apparent hang.

Put this in a compiled `stm32h7xx_it.c` (or the project's equivalent):

```c
void SysTick_Handler(void)
{
    HAL_IncTick();
}
```

A Cube package or a CMake tree that is not a full CubeIDE export may not ship
this file. Add it. `HardFault` / `NMI` handlers are optional; a breakpoint then
a spin is a reasonable default (see the deterministic skill's fault page).

## Reload SysTick after changing the PLL

After `HAL_RCC_ClockConfig()`, the CPU frequency is no longer what `HAL_Init()`
assumed. On success, call `SystemCoreClockUpdate()` and
`HAL_InitTick(TICK_INT_PRIORITY)`. Without this, wall-clock delays are wrong.

## Init order

Follow `SystemClock_Config()`: voltage scaling if the part needs it, oscillator
and PLL, then the flash wait states required for the target SYSCLK. Do not
guess SMPS versus LDO; match the board.

## Pxy / Pxy_C analogue switches (SPI MISO and similar)

Some H7 packages expose a ball as both `Pxy` and `Pxy_C`. CubeMX may label the
ball `PC2_C` while HAL still uses `GPIOC` / `GPIO_PIN_2` — same pad.

SYSCFG `PMCR` bits such as `PC2SO` control the analogue switch between the two
sides (see the ST FAQ *Default state of STM32H7 switches connecting Pxy_C and
Pxy*, and the errata for your part). The wrong default **disconnects** a digital
function (for example SPI2 MISO) from the ball: MISO reads stuck, a
data-ready poll on that pad is false, and the bus clocks without real data.

Set the switch **before** `HAL_SPI_Init` muxes the pin to the alternate
function. Confirm the closed/open polarity in the reference manual; do not
copy a polarity from another package.

When you disable the SPI engine (`SPE=0`) between frames in order to poll a
shared SDO/DRDY pad as GPIO, the alternate-function input can be unreliable.
Reconfigure that pad as a GPIO input for the poll, then restore the alternate
function before the next transfer. `MasterKeepIOState` (SPI_MASTER_KEEP_IO_STATE)
helps keep the pad usable across a brief disable; confirm the bit in the RM
and in your HAL pack.

## Only one `main`

Keep alternate harnesses out of the default source set so they cannot be
linked by mistake.
