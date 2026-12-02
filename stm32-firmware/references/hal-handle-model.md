# STM32Cube HAL handle model

HAL is ordinary C on top of CMSIS: it programs registers and tracks per-handle
state. The reference implementation is `stm32XXxx_hal_ppp.c` in the Cube pack
you actually built against. For H7, ST documents the API in user manual UM2217
(*Description of STM32H7 HAL and low-layer drivers*). The reference manual
remains the source for register bits.

Typical PDF: [UM2217](https://www.st.com/resource/en/user_manual/um2217-description-of-stm32h7-hal-and-lowlayer-drivers-stmicroelectronics.pdf)

Keep the Cube pack revision aligned with the manual revision you cite; API
names are stable, FIFO and errata notes drift.

## Handle contents

`SPI_HandleTypeDef`, `UART_HandleTypeDef` and the rest hold:

- `Instance` — which peripheral.
- `Init` — user-facing configuration.
- Internal: `State`, `Lock`, buffer pointers, errors; optional DMA handles and callbacks.

## `State` and `Lock`

- `Lock` is a short critical section (`HAL_LOCK` / `HAL_UNLOCK`). Do not use the
  same handle from an ISR and from the foreground except through the IRQ-safe
  APIs.
- `State` is a coarse lifecycle: `RESET` → `READY` → `BUSY` → `READY` / `ERROR`.
  Many APIs require `READY` before starting a transfer.

## `HAL_PPP_Init` versus `HAL_PPP_MspInit`

- `HAL_PPP_Init` checks parameters, often disables the peripheral, writes
  registers from `Init`, and sets `State` to `READY` (or `ERROR`).
- `HAL_PPP_MspInit` is board wiring: clock enable, GPIO alternate functions,
  NVIC, DMA. It is usually in `stm32XXxx_hal_msp.c` or in the application.

**Critical pattern (many drivers):** `HAL_PPP_MspInit` runs **only when
`handle->State == HAL_PPP_STATE_RESET`** on entry to `HAL_PPP_Init`. Confirm
in the pack's `hal_ppp.c`.

If you copy an already-initialised handle (`hspi4 = hspi1`) and only change
`Instance`, the copy often arrives with `State == READY`. The next
`HAL_SPI_Init(&hspi4)` then **skips** `HAL_SPI_MspInit`: no clock or GPIO for
that instance, no SCLK on the pin, `HAL_TIMEOUT` on transfers.

**Fix:** set `handle.State = HAL_SPI_STATE_RESET` (or the matching reset
constant) before `HAL_PPP_Init`, or initialise each handle from zero as a
Cube-generated `MX_*_Init` does.

## After init, who owns the registers?

For a hard period loop, HAL (or the SDK) may initialise the peripheral; the
period path then programs registers directly. Do not also call
`HAL_SPI_TransmitReceive` (or the interrupt or DMA variants) on that instance.
See [embedded-deterministic-firmware](../../embedded-deterministic-firmware/references/register-bare-metal.md).

## Timebase

`HAL_Init()` programs SysTick for `HAL_GetTick` / `HAL_Delay`. After changing
the PLL, reload the tick. See [h7-pin-and-tick-pitfalls.md](h7-pin-and-tick-pitfalls.md).
