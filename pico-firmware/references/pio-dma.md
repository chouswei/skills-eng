# PIO and DMA

## When to use PIO
Use a hardware peripheral (UART, SPI, I2C, PWM) when one fits. Use PIO when:
- the protocol is not covered by a peripheral (custom serial, one-wire LED strips, quadrature, parallel buses, odd framing);
- timing must be cycle-exact and independent of CPU load or interrupts;
- you need more serial ports than the chip has.
Not for: complex logic (only a tiny instruction set), large programs (instruction memory is shared by the state machines of a PIO block; size and FIFO depth are in the chip datasheet's PIO chapter).

## Anatomy (pioasm and SDK)
A `.pio` file is assembled by pioasm at build time:
```
.program tx_bits
.side_set 1                    ; 1 side-set bit; add `opt` to make it optional, `pindirs` to drive directions
.wrap_target
    pull block        side 0   ; wait for a word from the TX FIFO, clock low
    out pins, 1       side 1   ; shift one bit to the pin, clock high
.wrap
```
CMake: `pico_generate_pio_header(app ${CMAKE_CURRENT_LIST_DIR}/tx_bits.pio)` creates `tx_bits.pio.h` containing
`tx_bits_program` and `tx_bits_program_get_default_config(offset)`; link `hardware_pio`.
- Directives to know: `.wrap_target`/`.wrap` (zero-cost loop), `.side_set n [opt] [pindirs]`, `.define`, `.pio_version`
  (RP2350 PIO is version 1, which is the default for RP2350; use version 0 to keep a program RP2040-compatible; see the pioasm section of the RP2350 datasheet).
- A program using version-1-only features cannot run on RP2040. Decide the minimum chip first.
- Side-set drives pins in the **same cycle** as the instruction, with no extra instruction slots: ideal for clock/strobe lines. Delays `[n]` share bits with side-set; the datasheet explains the split.

Setup in C:
```c
PIO pio = pio0;
int sm = pio_claim_unused_sm(pio, true);            /* claim, do not hard-code */
uint offset = pio_add_program(pio, &tx_bits_program);
pio_sm_config c = tx_bits_program_get_default_config(offset);
sm_config_set_out_pins(&c, data_pin, 1);
sm_config_set_sideset_pins(&c, clk_pin);
sm_config_set_out_shift(&c, /*shift_right*/ false, /*autopull*/ true, 32);
sm_config_set_fifo_join(&c, PIO_FIFO_JOIN_TX);       /* optional: deeper TX FIFO, no RX */
sm_config_set_clkdiv(&c, divider);                   /* f_sm = f_sys / divider */
pio_gpio_init(pio, data_pin); pio_gpio_init(pio, clk_pin);   /* hand pins to PIO */
pio_sm_set_consecutive_pindirs(pio, sm, data_pin, 1, true);
pio_sm_set_consecutive_pindirs(pio, sm, clk_pin, 1, true);
pio_sm_init(pio, sm, offset, &c);
pio_sm_set_enabled(pio, sm, true);
```
`pio_sm_init` also restarts the machine and clears FIFOs. Pins need `pio_gpio_init` before PIO can drive them.

## FIFOs and feeding
- CPU: `pio_sm_put_blocking(pio, sm, word)` / `pio_sm_get_blocking`. Non-blocking: `pio_sm_is_tx_fifo_full`, `pio_sm_try_*` patterns. Blocking calls stall the core; use only where acceptable.
- **DMA feeding PIO** is the scalable way: set DREQ to the state machine's pacing signal, destination = the TX FIFO register, size matching your shift width:
```c
int ch = dma_claim_unused_channel(true);
dma_channel_config d = dma_channel_get_default_config(ch);
channel_config_set_transfer_data_size(&d, DMA_SIZE_32);
channel_config_set_read_increment(&d, true);
channel_config_set_write_increment(&d, false);
channel_config_set_dreq(&d, pio_get_dreq(pio, sm, /*is_tx*/ true));
dma_channel_configure(ch, &d, &pio->txf[sm], buffer, count, /*start*/ true);
```
- For RX use `pio_get_dreq(pio, sm, false)`, source `&pio->rxf[sm]`, destination increments.
- Buffers: RAM only (DMA from XIP flash stalls and breaks during flash writes). For flash-resident constant tables, copy to RAM first.
- Autopull/autopush thresholds decide how often the DMA is requested; match `count` to words, not bytes.
- PIO IRQs can raise CPU interrupts (`pio_set_irqn_source_enabled`) for events; keep handlers short.

## DMA essentials (hardware_dma)
- Claim: `dma_claim_unused_channel(true)`; release with `dma_channel_unclaim`. Do not guess channel numbers: the SDK and other libraries claim channels too.
- Configure: `dma_channel_get_default_config`, then `channel_config_set_*` (data size, increments, DREQ, chain, ring), then `dma_channel_configure(ch, &cfg, write_addr, read_addr, count, start)`.
- **Chaining**: `channel_config_set_chain_to(&cfg, other)` triggers `other` when this channel completes. A channel chained to itself
  means "no chain" (the SDK default; confirm in the datasheet's `CHAIN_TO` field). For endless or scatter-gather transfers use two
  channels (data + control) or ping-pong two data channels that each rearm the other from the IRQ handler; the datasheet DMA chapter describes the
  trigger-register aliases and reload patterns, which differ in detail between RP2040 and RP2350.
- **Ring**: `channel_config_set_ring(&cfg, write, size_bits)` wraps the read (`write=false`) or write (`true`) address on a `1 << size_bits` boundary. The buffer must be aligned to that size: `uint8_t buf[1u<<N] __attribute__((aligned(1u<<N)));`. Used for continuous UART/ADC receive.
- **IRQ**: `dma_channel_set_irq0_enabled(ch, true); irq_set_exclusive_handler(DMA_IRQ_0, handler); irq_set_enabled(DMA_IRQ_0, true);` In the handler acknowledge with `dma_channel_acknowledge_irq0(ch)` (or write `dma_hw->ints0`). Keep the handler to: flag + rearm.
- Progress without IRQ: read `dma_channel_hw_addr(ch)->transfer_count` or `write_addr` (ring receive position) from the main loop.
- Peripherals have **no idle-line DMA hook**: for UART RX framing, combine ring DMA with a periodic poll of the write pointer or the UART's receive-timeout interrupt (check the UART chapter of the datasheet).
- Verify transfer width vs peripheral register width (UART data register is 8-bit data in a 32-bit register; use `DMA_SIZE_8`).
- DMA bus contention with the cores and XIP can add latency; budget it if timing is tight and measure.

## Testing PIO/DMA
- Logic analyser or scope on the pins: bit timing, idle levels, start/stop. Compare to the target protocol spec.
- PIO instruction-level timing is deterministic: compute expected frequency from `f_sys`, clock divider and instruction count, and compare with the measurement.
- Loopback: connect a PIO TX to a PIO/UART RX and compare data over long runs with DMA running.
- Stress: run DMA-fed transfers while the other core writes flash and USB stdio is active; check no gaps (see multicore-flash.md).
