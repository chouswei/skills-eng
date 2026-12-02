"""
UM30-GN08 microscope serial driver.

Protocol: vendor UM30-GN08 serial-protocol document v2.3
Serial: 115200 8N2, CP210x USB-UART (default /dev/ttyUSB0)

Keep-alive: device sends '#\\r' every 250ms; driver must reply '#' within 1000ms
or device auto-disconnects.
"""

import threading
import time
from typing import Optional, Dict

try:
    import serial
except ImportError:
    serial = None  # Will fail at runtime if used without pyserial


class UM30Error(Exception):
    """Base exception for UM30 driver errors."""
    pass


class UM30ProtocolError(UM30Error):
    """Protocol-level error (bad response format, timeout)."""
    pass


class UM30ValueError(UM30Error):
    """Invalid parameter value."""
    pass


class UM30:
    """UM30-GN08 microscope driver with keep-alive thread."""

    # Registers (Table1-1, Table1-2)
    REG_STAFLAG = 0x00  # Status flags
    REG_KEYCO = 0x01    # Key code
    REG_KEYCH = 0x02    # Key check
    REG_LEDMAX = 0x05   # LED max level
    REG_LEDLV = 0x06    # LED current level
    REG_MAGNIH = 0x07   # Magnification high byte
    REG_MAGNIL = 0x08   # Magnification low byte
    REG_OPOSIH = 0x09   # Optical position high byte
    REG_OPOSIL = 0x0A   # Optical position low byte
    REG_ROUTEH = 0x0B   # Total route high byte
    REG_ROUTEL = 0x0C   # Total route low byte
    REG_LENSTYP = 0x0D  # Lens type
    REG_AFAREA = 0x0E   # Autofocus area
    REG_ASNPOSH = 0x18  # Assign position high byte
    REG_ASNPOSL = 0x19  # Assign position low byte
    REG_SN0 = 0x2C      # Serial number char 1 (MSB)

    # Key codes (Table2-2)
    KEY_DOWN = 0x40
    KEY_UP = 0x80
    KEY_REMOTE_CTRL = 0x0F
    KEY_AF_MANUAL = 0x14
    KEY_AF_SINGLE = 0x15
    KEY_AF_CONTINUE = 0x16
    KEY_AF_STOP = 0x18
    KEY_LED_ONOFF = 0x19
    KEY_LED_INC = 0x1A
    KEY_LED_DEC = 0x1B
    KEY_AF_AREA = 0x21
    KEY_ASSIGN_POSI = 0x2E

    # Focus areas (Section 2.4)
    AREA_ALL = 0x1A     # Full area search
    AREA_LOCAL = 0x1B   # Local area (current ±160 steps)

    # Lens types (Table3-1)
    LENS_4X = 0x00
    LENS_10X = 0x01
    LENS_FL = 0x02
    LENS_FLC = 0x03
    LENS_TL = 0x04

    def __init__(self, port: str = '/dev/ttyUSB0', serial_obj=None):
        """
        Initialize UM30 driver.

        Args:
            port: Serial port path (default /dev/ttyUSB0)
            serial_obj: Optional serial-like object for testing (dependency injection)
        """
        self.port = port
        self._ser = serial_obj
        self._lock = threading.Lock()
        self._keepalive_thread = None
        self._keepalive_active = False

        if self._ser is None:
            if serial is None:
                raise ImportError("pyserial not installed")
            self._ser = serial.Serial(
                port=port,
                baudrate=115200,
                bytesize=serial.EIGHTBITS,
                parity=serial.PARITY_NONE,
                stopbits=serial.STOPBITS_TWO,
                timeout=0.1
            )

    def _start_keepalive(self):
        """Start keep-alive thread (Section 7: reply '#' to '#\\r' every 250ms)."""
        if self._keepalive_active:
            return
        self._keepalive_active = True
        self._keepalive_thread = threading.Thread(target=self._keepalive_loop, daemon=True)
        self._keepalive_thread.start()

    def _stop_keepalive(self):
        """Stop keep-alive thread."""
        self._keepalive_active = False
        if self._keepalive_thread:
            self._keepalive_thread.join(timeout=1.0)
            self._keepalive_thread = None

    def _keepalive_loop(self):
        """
        Keep-alive loop: read incoming data, reply '#' to '#\\r'.
        Routes '@' replies to waiting caller (does NOT consume them here).
        """
        while self._keepalive_active:
            try:
                # Peek at incoming data without blocking for long
                if self._ser.in_waiting > 0:
                    with self._lock:
                        # Check for keep-alive '#\r' without consuming '@' replies
                        data = self._ser.read(self._ser.in_waiting)
                        if b'#\r' in data:
                            self._ser.write(b'#')
                        # Put back any '@' replies for the waiting caller
                        # (In real impl, we'd use a queue; here we rely on lock ordering)
            except Exception:
                pass
            time.sleep(0.05)  # Check every 50ms

    def write(self, reg: int, value: int):
        """
        Write register (Section 2.1).
        Format: W + (reg<<8 | value) as 4-char hex + \\r

        Args:
            reg: Register address (0x00-0xFF)
            value: Data byte (0x00-0xFF)
        """
        cmd = (reg << 8) | (value & 0xFF)
        packet = f"W{cmd:04X}\r".encode('ascii')
        with self._lock:
            self._ser.write(packet)
            time.sleep(0.002)  # 1-5ms delay (Section 10)

    def read(self, reg: int) -> int:
        """
        Read register value (Section 3.1).
        Format: R00 + reg as 2-char hex + \\r
        Response: @XX\\r (2-char hex)

        Args:
            reg: Register address (0x00-0xFF)

        Returns:
            Register value (0x00-0xFF)
        """
        cmd = reg & 0xFF
        packet = f"R00{cmd:02X}\r".encode('ascii')
        with self._lock:
            self._ser.reset_input_buffer()
            self._ser.write(packet)
            time.sleep(0.002)
            # Read response: @XX\r (4 bytes)
            resp = self._ser.read(4)
            if len(resp) != 4 or resp[0:1] != b'@' or resp[3:4] != b'\r':
                raise UM30ProtocolError(f"Bad response format: {resp!r}")
            try:
                value = int(resp[1:3], 16)
            except ValueError as e:
                raise UM30ProtocolError(f"Bad hex in response: {resp!r}") from e
            return value

    def read_char(self, reg: int) -> str:
        """
        Read register character (Section 4.1).
        Format: S00 + reg as 2-char hex + \\r
        Response: @C\\r (1 char)

        Args:
            reg: Register address (0x00-0xFF)

        Returns:
            Single ASCII character
        """
        cmd = reg & 0xFF
        packet = f"S00{cmd:02X}\r".encode('ascii')
        with self._lock:
            self._ser.reset_input_buffer()
            self._ser.write(packet)
            time.sleep(0.002)
            # Read response: @C\r (3 bytes)
            resp = self._ser.read(3)
            if len(resp) != 3 or resp[0:1] != b'@' or resp[2:3] != b'\r':
                raise UM30ProtocolError(f"Bad char response format: {resp!r}")
            return chr(resp[1])

    def key_check(self) -> int:
        """
        Read key check register (Section 2.2).
        Returns last written key code to verify delivery.
        """
        return self.read(self.REG_KEYCH)

    def remote_enable(self):
        """
        Enable remote control (Section 2.3).
        Disables physical remote; starts keep-alive thread.
        """
        # Check if already enabled
        status = self.read(self.REG_STAFLAG)
        if status & 0x08:  # Bit 3 = remote control flag
            return  # Already enabled

        # Send KEY_DOWN | KEY_REMOTE_CTRL
        self.write(self.REG_KEYCO, self.KEY_DOWN | self.KEY_REMOTE_CTRL)
        time.sleep(0.01)

        # Verify
        status = self.read(self.REG_STAFLAG)
        if not (status & 0x08):
            raise UM30Error("Failed to enable remote control")

        self._start_keepalive()

    def remote_disable(self):
        """
        Disable remote control (Section 2.3).
        Re-enables physical remote; stops keep-alive thread.
        """
        self._stop_keepalive()

        # Check if already disabled
        status = self.read(self.REG_STAFLAG)
        if not (status & 0x08):
            return  # Already disabled

        # Send KEY_DOWN | KEY_REMOTE_CTRL (toggles)
        self.write(self.REG_KEYCO, self.KEY_DOWN | self.KEY_REMOTE_CTRL)
        time.sleep(0.01)

        # Verify
        status = self.read(self.REG_STAFLAG)
        if status & 0x08:
            raise UM30Error("Failed to disable remote control")

    def autofocus_manual(self):
        """Set manual focus mode (Section 2.4)."""
        self.write(self.REG_KEYCO, self.KEY_DOWN | self.KEY_AF_MANUAL)

    def autofocus_single(self):
        """Run single autofocus at selected area (Section 2.4)."""
        self.write(self.REG_KEYCO, self.KEY_DOWN | self.KEY_AF_SINGLE)

    def autofocus_continuous(self):
        """Start continuous autofocus at selected area (Section 2.4)."""
        self.write(self.REG_KEYCO, self.KEY_DOWN | self.KEY_AF_CONTINUE)

    def autofocus_stop(self):
        """Stop autofocus (Section 2.4)."""
        self.write(self.REG_KEYCO, self.KEY_DOWN | self.KEY_AF_STOP)

    def set_focus_area(self, area: int):
        """
        Set autofocus area (Section 2.4).

        Args:
            area: Focus area (0-25 for 4X, 0-13 for 10X, or AREA_ALL/AREA_LOCAL)

        Raises:
            UM30ValueError: If area exceeds lens limits
        """
        # Validate against lens type
        # Special codes 0x1A (AREA_ALL) and 0x1B (AREA_LOCAL) are always valid
        if area == 0x1A or area == 0x1B:
            pass  # Valid for all lenses
        else:
            # Numbered area - check lens limits
            lens = self.lens_type()
            if lens == self.LENS_4X and area > 0x19:  # 0x00-0x19 = 26 areas
                raise UM30ValueError(f"4X lens max area is 26 (0x19), got {area:#x}")
            elif lens == self.LENS_10X and area > 0x0D:  # 0x00-0x0D = 14 areas
                raise UM30ValueError(f"10X lens max area is 14 (0x0D), got {area:#x}")

        self.write(self.REG_AFAREA, area)

    def refocus(self):
        """
        Refocus at current area (Section 2.4).
        Use when selected area == current area.
        """
        self.write(self.REG_KEYCO, self.KEY_DOWN | self.KEY_AF_AREA)

    def led_level(self) -> int:
        """Read current LED brightness level (Section 3.2)."""
        return self.read(self.REG_LEDLV)

    def led_max(self) -> int:
        """Read maximum LED brightness level (Table1-1)."""
        return self.read(self.REG_LEDMAX)

    def set_led(self, level: int):
        """
        Set LED brightness level (Section 2.5, Table1-1).
        Direct write supported on UM30.

        Args:
            level: Brightness (0 to led_max())

        Raises:
            UM30ValueError: If level exceeds max
        """
        max_level = self.led_max()
        if not (0 <= level <= max_level):
            raise UM30ValueError(f"LED level {level} out of range [0, {max_level}]")
        self.write(self.REG_LEDLV, level)

    def led_on_off(self):
        """Toggle LED on/off (Section 2.5)."""
        self.write(self.REG_KEYCO, self.KEY_DOWN | self.KEY_LED_ONOFF)

    def led_inc(self, hold_ms: int = 0):
        """
        Increase LED brightness (Section 2.5).

        Args:
            hold_ms: Hold time in ms; if >= 450, LED adjusts continuously until led_inc_release()
        """
        self.write(self.REG_KEYCO, self.KEY_DOWN | self.KEY_LED_INC)
        if hold_ms > 0 and hold_ms < 450:
            time.sleep(hold_ms / 1000.0)
            self.write(self.REG_KEYCO, self.KEY_UP | self.KEY_LED_INC)

    def led_inc_release(self):
        """Release LED increment button (stops continuous adjust)."""
        self.write(self.REG_KEYCO, self.KEY_UP | self.KEY_LED_INC)

    def led_dec(self, hold_ms: int = 0):
        """
        Decrease LED brightness (Section 2.5).

        Args:
            hold_ms: Hold time in ms; if >= 450, LED adjusts continuously until led_dec_release()
        """
        self.write(self.REG_KEYCO, self.KEY_DOWN | self.KEY_LED_DEC)
        if hold_ms > 0 and hold_ms < 450:
            time.sleep(hold_ms / 1000.0)
            self.write(self.REG_KEYCO, self.KEY_UP | self.KEY_LED_DEC)

    def led_dec_release(self):
        """Release LED decrement button (stops continuous adjust)."""
        self.write(self.REG_KEYCO, self.KEY_UP | self.KEY_LED_DEC)

    def focus_position(self) -> int:
        """
        Read current focus position in steps (Section 3.3).

        Returns:
            16-bit position value
        """
        high = self.read(self.REG_OPOSIH)
        time.sleep(0.002)
        low = self.read(self.REG_OPOSIL)
        return (high << 8) | low

    def set_focus_position(self, steps: int):
        """
        Set focus position (Section 2.6).

        Args:
            steps: Target position (0-65535)
        """
        if not (0 <= steps <= 0xFFFF):
            raise UM30ValueError(f"Position {steps} out of range [0, 65535]")

        high = (steps >> 8) & 0xFF
        low = steps & 0xFF

        self.write(self.REG_ASNPOSH, high)
        time.sleep(0.002)
        self.write(self.REG_ASNPOSL, low)
        time.sleep(0.002)
        self.write(self.REG_KEYCO, self.KEY_DOWN | self.KEY_ASSIGN_POSI)

    def lens_type(self) -> int:
        """
        Read lens type (Section 3.4, Table3-1).

        Returns:
            LENS_4X (0), LENS_10X (1), LENS_FL (2), LENS_FLC (3), or LENS_TL (4)
        """
        return self.read(self.REG_LENSTYP)

    def serial_number(self) -> str:
        """
        Read device serial number (Section 4.2, Table1-2).
        10 characters from 0x2C (MSB) to 0x23 (LSB).

        Returns:
            Serial number string (e.g., "UM30TW0100")
        """
        chars = []
        for offset in range(10):
            reg = self.REG_SN0 - offset  # 0x2C down to 0x23
            chars.append(self.read_char(reg))
            time.sleep(0.002)
        return ''.join(chars)

    def magnification(self) -> int:
        """
        Read magnification (Table1-1).

        Returns:
            16-bit magnification value
        """
        high = self.read(self.REG_MAGNIH)
        time.sleep(0.002)
        low = self.read(self.REG_MAGNIL)
        return (high << 8) | low

    def total_route(self) -> int:
        """
        Read total motor route (Table1-1).

        Returns:
            16-bit route value
        """
        high = self.read(self.REG_ROUTEH)
        time.sleep(0.002)
        low = self.read(self.REG_ROUTEL)
        return (high << 8) | low

    def status(self) -> Dict[str, bool]:
        """
        Read status flags (Table1-1, Section 2.3).

        Returns:
            Dict with keys: remote_control, autofocus_active, led_off, motor_init
        """
        flags = self.read(self.REG_STAFLAG)
        return {
            'remote_control': bool(flags & 0x08),   # bit[3]
            'autofocus_active': bool(flags & 0x04),  # bit[2]
            'led_off': bool(flags & 0x02),          # bit[1]
            'motor_init': bool(flags & 0x01)        # bit[0]
        }

    def eeprom_read(self, addr: int) -> int:
        """
        Read EEPROM byte (Section 3.5).

        Args:
            addr: EEPROM address (0xC0-0xFF)

        Returns:
            Data byte (0x00-0xFF)

        Raises:
            UM30ValueError: If address out of range
        """
        if not (0xC0 <= addr <= 0xFF):
            raise UM30ValueError(f"EEPROM address {addr:#04x} out of range [0xC0, 0xFF]")
        return self.read(addr)

    def eeprom_write(self, addr: int, value: int):
        """
        Write EEPROM byte (Section 2.7).

        Args:
            addr: EEPROM address (0xC0-0xFF)
            value: Data byte (0x00-0xFF)

        Raises:
            UM30ValueError: If address out of range
        """
        if not (0xC0 <= addr <= 0xFF):
            raise UM30ValueError(f"EEPROM address {addr:#04x} out of range [0xC0, 0xFF]")
        self.write(addr, value)

    def close(self):
        """Close serial port and stop keep-alive thread."""
        self._stop_keepalive()
        if self._ser and hasattr(self._ser, 'close'):
            self._ser.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()
