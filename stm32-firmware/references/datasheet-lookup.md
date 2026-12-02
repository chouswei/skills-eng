# Where each number comes from

Never copy a value from memory, a forum post, or another family's manual. Different STM32 lines
(and different members of one line, including the L4+ subfamily) differ in flash page size, program
granularity, bank layout and timings. Find the document for the **exact part number**.

| Question | Document | Where to look |
|---|---|---|
| Page size, program granularity, bank layout, read-while-write behaviour | Reference manual (RM), e.g. RM0394 for the STM32L41x-L46x group | "Embedded Flash memory" chapter: organization, program and erase sequences, error flags |
| Erase time, program time, endurance, data retention | Datasheet (DS) of the part | "Electrical characteristics", "Flash memory characteristics" table |
| Max SYSCLK/HCLK, flash wait states vs voltage range and clock | DS and RM | Electrical characteristics; FLASH_ACR LATENCY description |
| LSI frequency and tolerance (sets IWDG accuracy) | DS | Electrical characteristics, "Low-speed internal RC" table |
| IWDG prescaler/reload ranges, window behaviour | RM | "Independent watchdog" and "System window watchdog" chapters |
| USART DE timing fields, oversampling, IDLE flag behaviour | RM | USART chapter: RS-485 driver enable, DEAT/DEDT, ISR/ICR registers |
| DMA request mapping (which channel serves which peripheral) | RM | DMA chapter, request mapping tables (DMAMUX on newer parts) |
| Pin alternate functions, 5 V tolerance, SWO pin | DS | Pinouts and alternate function tables |
| Silicon bugs that change the above | Errata sheet (ES) of the part | Read every item for peripherals you use; note the silicon revision |
| HAL/LL function behaviour, callbacks, states | HAL/LL driver user manual (UM) for the family, and the driver source in the installed package | Header comments are authoritative for that package version |
| ADC frame format, CRC polynomial, status bits, SPI mode, timing | The external ADC's datasheet | "Serial interface"/"Data frame" and timing diagram sections |
| RS-485 transceiver enable/disable and propagation delays | The transceiver's datasheet | Switching characteristics table |
| Core and FPU type (decides `-mcpu`, `-mfpu`) | DS (core line) and the Arm core's technical reference manual | Description chapter |

## How to fetch and search
- Download the PDFs for the part from the vendor site (search "RM0394 reference manual" with the document number).
- Convert and grep: `pdftotext -layout RM.pdf RM.txt` then `rg -n "PGSERR|page erase" RM.txt`.
- Record revision and date of each document in the project notes; numbers change between revisions.
- Put the source beside the constant:
  ```c
  /* Value from <DS name> rev <n>, <table/section>. Do not edit without rechecking. */
  #define FLASH_ERASE_WORST_CASE_MS  TODO_FROM_DATASHEET
  ```
- If a constant is derived (for example watchdog timeout = reload x prescaler / LSI), write the formula
  and the source of each input, not just the result.

## Budget formulas (inputs from documents, not from here)
- Flash wear: let `E` = erase/program endurance of a page (DS), `S` = record slots per page, `P` = pages rotated.
  Upper bound on saves over product life is about `E x S x P`. Compare with realistic worst-case saves
  per day times lifetime days, and add margin. Rate-limit saves in firmware so a misbehaving host cannot exhaust it.
- Watchdog timeout must exceed: longest legitimate loop gap + worst-case flash erase/program stall (DS) + LSI tolerance (DS).
- RS-485 turnaround gap must exceed: transceiver disable time (transceiver DS) + remote enable time + your DEDT/DEAT settings.
- Averaging latency: `N_block x sample_period`.
