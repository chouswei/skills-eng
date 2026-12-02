---
name: um30-microscope
description: Use when controlling a ViTiny UM30-GN08 (or UM20/UM22 family) microscope over its CP210x USB-UART serial protocol from Linux — focus, LED, lens info, and the 250 ms keep-alive.
---

# UM30 microscope serial control

Drive a ViTiny UM30-GN08 from Linux over its vendor serial protocol. Image capture is a separate UVC video device and is NOT part of this protocol.

## Protocol source
The vendor serial-protocol document for the UM main series, v2.3 (UM30-GN08), plus the vendor C# WinForms sample. Cite the document section for every register or key code you use; never guess an address.

## Hardware and Linux setup
1. One USB cable carries two functions: UVC video (`/dev/video0`) and a Silicon Labs CP210x USB-UART (`/dev/ttyUSB0`, USB ID 10C4:EA60). Control uses only the UART.
2. The CP210x driver is built into modern Linux. Add the user to `dialout` (or the distro's serial group) instead of running as root.
3. 115200 baud, 8 data bits, no parity, 2 stop bits (1.5 also accepted).

## Command formats
- Write: `W` + 4 uppercase hex chars + `\r`, value = `(register << 8) | data`. Example `W014F\r` = key-down remote control.
- Read a number: `R00%02X\r`; the device replies `@CC\r` with the value in hex. Read the reply immediately, before the next command.
- Read a character: `S00%02X\r`; reply `@C\r`. Serial number lives in registers 0x2C down to 0x23.
- Leave 1-5 ms between consecutive reads/writes (document section 10).
- Confirm a key press arrived by reading KEYCH (0x02) and comparing with KEYCO (0x01).

## Keep-alive (mandatory)
In remote mode the device sends `#\r` every 250 ms. The host must answer `#`; if nothing arrives within 1000 ms the device drops back to local control. Run a reader thread that owns the port, answers keep-alives immediately, and never lets a `#` line be consumed as a command reply. This is the requirement most often missed.

## Registers used
STAFLAG 0x00 (bit3 remote enabled, bit2 AF running, bit1 LED off, bit0 motor initialised), KEYCO 0x01, KEYCH 0x02, AFSTA 0x03, MTSTA 0x04, LEDMAX 0x05, LEDLV 0x06 (read/write), MAGNIH/MAGNIL 0x07/0x08, OPOSIH/OPOSIL 0x09/0x0A, ROUTEH/ROUTEL 0x0B/0x0C, LENSTYP 0x0D (0=4X, 1=10X, 2=FL, 3=FLC, 4=TL), AFAREA 0x0E, ASNPOSH/ASNPOSL 0x18/0x19, EEPROM 0xC0-0xFF.

## Key codes (with KEY_DOWN 0x40 / KEY_UP 0x80)
REMOTE_CTRL 0x0F, AF_MANUAL 0x14, AF_SINGLE 0x15, AF_CONTINUE 0x16, AF_STOP 0x18, LED_ONOFF 0x19, LED_INC 0x1A, LED_DEC 0x1B, AF_AREA 0x21, ASSIGN_POSI 0x2E.

## Operating sequence
1. Open the port, start the keep-alive reader thread, then enable remote control with `W014F\r` if STAFLAG bit 3 is clear. Remote mode disables the physical remote; disable it again on shutdown.
2. Read lens type first: 4X has 26 focus areas (0x00-0x19), 10X only 14 (0x00-0x0D). AREA_ALL 0x1A searches full travel, AREA_LOCAL 0x1B searches ±160 steps.
3. For repeatable imaging prefer a fixed focus position over continuous autofocus: write ASNPOSH, ASNPOSL then ASSIGN_POSI (`W016E\r`), and read the position back from OPOSIH/OPOSIL.
4. Set LEDLV explicitly, clamped to LEDMAX, rather than leaving the device at whatever it was. Consistent illumination matters more than nominal brightness. The microscope LED lights the sample from below the glass; a separate top light is a different device.
5. Working distance and field of view come from the document's magnification tables (Table 5-6 for 4X, Table 5-7 for 10X on UM30). Record which area the mechanical mount is set to.
6. On exit: stop autofocus, disable remote control so the handheld remote works again, close the port.

## Reference implementation and tests
`um30.py` (driver, serial object injectable for testing), `um30_cli.py` (info / led / focus / remote subcommands), `test_um30.py` (pytest against a fake serial device, including keep-alive handling). Run the tests before changing the driver; test against the fake device unless the user asks for a hardware run.

## Gotchas
- Never pipeline reads: one reply per command, or replies get mis-assigned.
- LED inc/dec keys keep ramping after 450 ms without a key-up; prefer a direct LEDLV write.
- The snapshot signal `#01\r` is UM20-only; on UM30 there is no serial capture trigger.
- The protocol document says nothing about image transfer: frames always come from UVC.
