# UART receive and RS-485

## Receive design: pick one
1. **Circular DMA plus IDLE-line event (default for framed protocols).** DMA fills a ring in the background; the
   UART IDLE flag (line idle for one frame time after reception) tells you a burst ended. No per-byte interrupt load.
2. **Byte-by-byte RX interrupt.** Fine at low rates or when you need per-byte timing; ISR must only push to a ring buffer.
3. **DMA with fixed length.** Only if frames have a fixed, known length and you tolerate resync work after errors.

## Circular DMA + IDLE with HAL
HAL provides `HAL_UARTEx_ReceiveToIdle_DMA(&huart, buf, N)` and the callback
`HAL_UARTEx_RxEventCallback(UART_HandleTypeDef *huart, uint16_t Size)` (STM32L4 HAL `stm32l4xx_hal_uart_ex.h`;
confirm the signature in your family's package).
- Configure the RX DMA channel in **circular** mode (CubeMX: Mode = Circular), byte width, peripheral-to-memory.
- The callback fires on IDLE, on half transfer and on transfer complete. With circular DMA, `Size` is the
  **current write position** in the buffer (HAL source: `RxXferSize - RxXferCount`, and `RxXferSize` itself when
  IDLE arrives right after the counter reloaded), not the burst length. Re-check for your package version. Compute new bytes with the last
  position and handle wrap:
```c
static uint16_t last;                         /* last consumed position */
void HAL_UARTEx_RxEventCallback(UART_HandleTypeDef *h, uint16_t pos) {
    if (h != &huart_rs485) return;
    uint16_t n = (pos >= last) ? (pos - last) : (RX_DMA_LEN - last + pos);
    /* copy n bytes from rx_dma[(last + i) % RX_DMA_LEN] into the app ring, or just record pos */
    last = pos % RX_DMA_LEN;                  /* pos can equal RX_DMA_LEN at full */
    rx_event_flag = 1;
}
```
- Keep the callback tiny: advance indices, set a flag. Parse in the main loop.
- Position alone cannot tell "nothing new" from "exactly one full lap of new data", so the consumer must run at least once per lap (the half-transfer and transfer-complete events guarantee this if you handle them) and should count suspected overruns.
- Alternative without HAL events: read the DMA counter (`NDTR`/`CNDTR`, per RM) from the main loop or an IDLE ISR:
  `head = RX_DMA_LEN - remaining`.
- Size the DMA ring for worst-case inter-service latency x line rate plus margin. Flash erase stalls (see
  flash-settings.md) can add milliseconds; a ring that is too small silently overwrites.
- Overrun/framing/noise errors: handle `HAL_UART_ErrorCallback` (or ISR flags), clear the flag, count it, and make
  sure reception is restarted. A stopped DMA receiver is a classic silent failure.
- On cores with a data cache (Cortex-M7 parts), DMA buffers need cache maintenance or non-cacheable placement; on M4 parts there is no CPU data cache. Some RAM regions are not DMA-reachable: check the RM bus matrix section.

## Framing and parsing
- IDLE detection marks gaps, not frames. A protocol should still carry delimiters or length plus CRC so a
  mid-burst gap or two merged bursts cannot be misparsed.
- Parser: state machine fed from the ring; resynchronise on a start byte; discard on CRC failure; limit frame length.
- Put the parser in a HAL-free module so it can be fuzzed on the host.
- Reply only after a full valid frame; never block waiting for more bytes.

## Transmit
- DMA or interrupt-driven TX from a queue; never busy-wait inside the control path.
- One TX owner. Responses are built in a buffer that stays valid until the transfer-complete callback.

## RS-485 direction control (DE/RE)
RS-485 is half-duplex: exactly one node drives the bus, and your transceiver's driver must be enabled only while sending.

**Hardware DE (preferred when the USART supports it).** The USART drives a DE pin with programmable timing.
In HAL: `HAL_RS485Ex_Init(&huart, UART_DE_POLARITY_HIGH, assertion_time, deassertion_time)`.
`DEAT`/`DEDT` are 5-bit fields in units of the sample time (1/8 or 1/16 bit duration depending on oversampling),
written only while the USART is disabled (RM0394 USART chapter, CR1 `DEAT`/`DEDT`). Assertion time is DE active
before the start bit; de-assertion time is DE held after the last stop bit. Check that your part's USART
implementation table lists driver enable support.

**Software DE.** Set the DE GPIO, start TX, and release DE only on the **transmission complete (TC)** event, not TXE.
TXE means the data register is free, while the last bit is still shifting out; releasing then truncates the frame.
In the HAL UART driver (L4 package source checked), interrupt-mode TX and DMA TX in normal mode end with the
TC interrupt before `HAL_UART_TxCpltCallback` runs, so it is a valid place to drop DE; with DMA TX in circular
mode the callback comes at DMA completion instead, which is too early. Re-check in your package version.

**Turnaround timing** (all inputs from datasheets and the protocol spec):
- Transceiver driver enable and disable times (transceiver DS, switching characteristics) set the minimum DE lead and hold.
- After releasing DE, the bus needs failsafe biasing so idle is a defined level; idle noise otherwise looks like start bits.
- A slave answering a master must wait at least the master's disable time before driving; a master must keep the
  reply window open long enough for the slave's worst-case processing plus its enable time.
- If RE is tied to DE, the receiver is disabled while sending (no echo). If RE is always on, you receive your own
  frames: discard them (count expected echo bytes) or gate RX.
- Terminate the bus at both physical ends only; stub lengths and baud rate limit reliable operation (see the transceiver and cable datasheets).
- Baud error: pick a baud that your USART clock divides closely; the RM gives the baud-rate error formula and the DS the clock tolerance.

## Interrupt priorities
- Give the DMA/UART ISRs a priority that the control timer can preempt only when intended; document the priority table.
- Do not call HAL blocking functions from a handler running at higher priority than the SysTick that `HAL_Delay`/timeouts rely on.

## Test aids
- Loopback test: tie TX to RX (with DE forced on) and send random frames.
- Soak: send frames at the maximum line rate for hours; count errors and ring high-water mark.
- Fault injection: send garbage, truncated frames, wrong CRC, a very long frame, and a frame while a flash save is under way.
