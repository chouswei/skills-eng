---
name: ads127l11-registers
description: >-
  Use when writing or reviewing firmware that talks to a TI ADS127L11:
  register map (SBAS946 section 8.6), SPI command protocol (RREG / WREG / NOP),
  CRC, write-to-config restart semantics, 3-wire framing, and a bring-up /
  post-start verify sequence. Re-check every field against the current datasheet.
metadata:
  pattern: reference
  version: 1.0.0
---

# ADS127L11 register map and command protocol

## Before acting

The datasheet is ground truth: TI [SBAS946](https://www.ti.com/lit/ds/symlink/ads127l11.pdf)
section 8.5 (programming) and section 8.6 (registers). This skill is a
firmware-oriented extract. Re-verify against the PDF for any ambiguity, and
cite the section next to constants in code. Do not invent a map from memory.

## SPI command protocol (SBAS946 section 8.5.6)

| Command | Byte 1 | Byte 2 | Notes |
|---|---|---|---|
| NOP | 00h | 00h | Idle or pad. If SPI CRC is on, the CRC byte for NOP is D7h (confirm in the datasheet). |
| RREG | 40h + addr[3:0] | arbitrary | Two-frame: send the command in frame 1; register data returns in frame 2. |
| WREG | 80h + addr[3:0] | register data | Single-frame. Writes to addresses 4h through Eh restart conversions (loss of sync if streaming). |

- Minimum input frame: 16 bits (two command bytes), or 24 bits when `SPI_CRC=1` (CONFIG4 bit 2).
- A frame is delimited by chip-select in 4-wire mode, or by an exact SCLK count in 3-wire mode (chip-select held low at power-on).
- When `SPI_CRC=1`, CRC is computed over the two command bytes on input; the output length is given in datasheet Table 8-13. Polynomial is CRC-8-ATM (0x07, init XOR FFh).
- Full-duplex: pad leading don't-care bytes on input to match the output frame length. CRC excludes those leading pad bytes.
- 3-wire frame reset (SBAS946 section 8.5.9.1): at least 63 consecutive ones and a zero on the 64th SCLK.

**Side effects**

- Any WREG to addresses 4h through Eh (MUX through GAIN0) restarts conversion.
- `SPI_ERR` (STATUS bit 4) blocks further WREG (except STATUS itself) until cleared write-1-to-clear.
- `REG_ERR` (STATUS bit 3) is set when `REG_CRC=1` and the CRC written to 0Fh does not match the internal calculation over 0h–1h and 4h–0Eh (STATUS and CONTROL are skipped).

## Register map overview (SBAS946 Table 8-16)

| Addr | Register | Default | Bits (7..0) |
|---|---|---|---|
| 0h | DEV_ID | 00h | DEV_ID[7:0] |
| 1h | REV_ID | xxh | REV_ID[7:0] |
| 2h | STATUS | x1100xxxb | CS_MODE, ALV_FLAG, POR_FLAG, SPI_ERR, REG_ERR, ADC_ERR, MOD_FLAG, DRDY |
| 3h | CONTROL | 00h | RESET[5:0], START, STOP |
| 4h | MUX | 00h | reserved[5:0], MUX[1:0] |
| 5h | CONFIG1 | 00h | reserved, REF_RNG, INP_RNG, VCM, REFP_BUF, reserved, AINP_BUF, AINN_BUF |
| 6h | CONFIG2 | 00h | EXT_RNG, reserved, SDO_MODE, START_MODE[1:0], SPEED_MODE, STBY_MODE, PWDN |
| 7h | CONFIG3 | 00h | DELAY[2:0], FILTER[4:0] |
| 8h | CONFIG4 | 00h | CLK_SEL, CLK_DIV, OUT_DRV, reserved, DATA, SPI_CRC, REG_CRC, STATUS |
| 9h–Bh | OFFSET2/1/0 | 000000h | OFFSET[23:0] |
| Ch–Eh | GAIN2/1/0 | 400000h | GAIN[23:0] (unity at 400000h) |
| Fh | CRC | 00h | CRC[7:0] |

Access is as in Table 8-17 (R, R/W, W self-clearing). Keep a software shadow of at least 0h–8h if you verify after start.

## Per-register notes

**0h DEV_ID (R).** 00h identifies ADS127L11. Read at bring-up.

**1h REV_ID (R).** Die revision can change without notice. Include it when computing the register-map CRC.

**2h STATUS (R/W, some bits write-1-to-clear).**

- 7 CS_MODE (R): 0 = 4-wire, 1 = 3-wire (latched from the chip-select pin at power-on or reset).
- 6 ALV_FLAG, 5 POR_FLAG, 4 SPI_ERR, 3 REG_ERR: write 1 to clear the sticky flags.
- 2 ADC_ERR (R): needs a power cycle or RESET.
- 1 MOD_FLAG (R): modulator saturation this cycle (updates on each DRDY).
- 0 DRDY (R): 1 means new data (inverse of the DRDY pin). In one-shot mode it stays 1 until the next START.

A practical clear mask for the sticky error flags is 0x70 (ALV + POR + SPI_ERR). Give it a named constant; do not scatter the literal.

**3h CONTROL (W, self-clearing).** RESET[5:0] = 010110b (0x16) with START=STOP=0 resets the device. START and STOP are self-clearing. Writing both START and STOP as 1 has no effect. In some start modes, write 00h first to pre-clear.

**4h MUX.** 00 = normal, 01 = inverted, 10 = offset/noise test (inputs shorted to mid-supply), 11 = common-mode test.

**5h CONFIG1.** REF_RNG / INP_RNG select ranges (high reference range forces 1x input range). VCM and the REFP / AIN buffers are optional precharge features; leave them off unless the analogue design needs them.

**6h CONFIG2.**

- START_MODE: 00 start/stop, 01 one-shot, 10 synchronised (START pin and a shared clock), 11 reserved.
- SDO_MODE: 0 = data only, 1 = data plus DRDY on the SDO/DRDY pin. Daisy-chain requires 0.
- SPEED_MODE: 0 = high speed (nominal 25.6 MHz clock), 1 = low speed (3.2 MHz).
- EXT_RNG, STBY_MODE, PWDN as in the datasheet.

**7h CONFIG3.** DELAY is a start delay in modulator clocks (fCLK/2): 0, 4, 8, 16, 32, 128, 512 or 1024. FILTER encodes the filter type and OSR (Table 8-25). A common wideband OSR-1024 setting is 0x05; OSR-512 is 0x04. Confirm against the table before using either.

**8h CONFIG4.**

- CLK_SEL: 0 = internal oscillator, 1 = external clock on CLK.
- CLK_DIV: divide the external clock by 8 when set.
- DATA: 0 = 24-bit, 1 = 16-bit. Do not silently truncate 24-bit data to 16 bits in software if DATA=0.
- SPI_CRC / REG_CRC enable the two CRC features. STATUS=1 prefixes a STATUS byte to conversion data.

**9h–Bh OFFSET** is a 24-bit two's-complement value subtracted before gain. **Ch–Eh GAIN** is straight binary, unity at 0x400000. **Fh CRC** holds the register-map CRC when REG_CRC=1 (bytes 0h–1h and 4h–0Eh). The algorithm matches the SPI CRC (sections 8.5.3 and 8.5.4). Read REV_ID before the final calculation if REG_CRC is on.

## Bring-up and verify

1. Hardware reset or power-on.
2. Optional: read DEV_ID and REV_ID.
3. WREG CONFIG4, CONFIG2, CONFIG1, CONFIG3, then MUX if a test mode is required.
4. Optional OFFSET and GAIN.
5. If REG_CRC is on, compute and WREG the CRC at 0Fh.
6. START according to START_MODE. After a documented settle, read the shadow back and check the fields you care about (clock source, filter, SDO mode, non-zero shadow).

Writing any of CONFIG, MUX, OFFSET or GAIN while streaming loses sync. Stop first, or accept a restart.

## 3-wire mode

Chip-select tied low at power-on latches CS_MODE=1. There is no chip-select framing; the SCLK count must match the configured output frame (16, 24, 32 or 40 bits). After a slip, the 64-bit reset pattern resynchronises the frame without a full RESET. Keep the chip-select pin low for the whole session in this mode.

## Calibration

- Offset: short the inputs, average N samples, write the 24-bit two's-complement result.
- Gain: apply a known in-range voltage, average, then G = (expected_code / actual_code) * 0x400000.
- Offset is applied before gain.

## Coding rules

Name every address and bitfield. Comments should point at the SBAS946 table or figure. Keep bring-up and post-start checks in one place so a new filter, CRC enable, 16-bit mode or start mode updates both the write path and the verify path.
