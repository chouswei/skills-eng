"""
Tests for UM30 driver with FakeSerial device emulator.

All tests run against FakeSerial (no hardware required).
"""

try:
    import pytest
except ImportError:
    pytest = None

import time
import threading
from um30 import UM30, UM30Error, UM30ProtocolError, UM30ValueError


class FakeSerial:
    """Fake serial port that emulates UM30 device."""

    def __init__(self):
        self.in_buffer = bytearray()
        self.out_buffer = bytearray()
        self.registers = {
            0x00: 0x00,  # STAFLAG
            0x01: 0x00,  # KEYCO
            0x02: 0x00,  # KEYCH
            0x05: 0x14,  # LEDMAX (20)
            0x06: 0x0A,  # LEDLV (10)
            0x07: 0x01,  # MAGNIH
            0x08: 0x2C,  # MAGNIL (300)
            0x09: 0x04,  # OPOSIH
            0x0A: 0xB0,  # OPOSIL (1200)
            0x0B: 0x07,  # ROUTEH
            0x0C: 0xD0,  # ROUTEL (2000)
            0x0D: 0x00,  # LENSTYP (4X)
            0x0E: 0x00,  # AFAREA
            0x18: 0x00,  # ASNPOSH
            0x19: 0x00,  # ASNPOSL
        }
        # Serial number "UM30TW0100" at 0x2C down to 0x23
        sn = "UM30TW0100"
        for i, c in enumerate(sn):
            self.registers[0x2C - i] = ord(c)

        # EEPROM 0xC0-0xFF
        for addr in range(0xC0, 0x100):
            self.registers[addr] = 0x00

        self.keepalive_enabled = False
        self.keepalive_thread = None
        self.keepalive_active = False

    def write(self, data: bytes):
        """Emulate device receiving commands."""
        self.out_buffer.extend(data)
        # Process commands
        if data == b'#':
            # Keep-alive reply from PC
            return

        if len(data) == 6 and data[5:6] == b'\r':
            cmd_type = chr(data[0])
            hex_part = data[1:5].decode('ascii')

            if cmd_type == 'W':
                # Write command: W + AABB + \r (reg<<8 | value)
                val = int(hex_part, 16)
                reg = (val >> 8) & 0xFF
                value = val & 0xFF

                # Handle special keys
                if reg == 0x01:  # KEYCO
                    self.registers[0x02] = value  # Mirror to KEYCH
                    if (value & 0x4F) == 0x4F:  # KEY_DOWN | KEY_REMOTE_CTRL
                        # Toggle remote control
                        self.registers[0x00] ^= 0x08
                        if self.registers[0x00] & 0x08:
                            self._start_keepalive()
                        else:
                            self._stop_keepalive()

                self.registers[reg] = value

            elif cmd_type == 'R':
                # Read command: R00 + BB + \r (register)
                reg = int(hex_part[2:4], 16)
                value = self.registers.get(reg, 0)
                # Reply: @XX\r
                reply = f"@{value:02X}\r".encode('ascii')
                self.in_buffer.extend(reply)

            elif cmd_type == 'S':
                # Read char: S00 + BB + \r
                reg = int(hex_part[2:4], 16)
                value = self.registers.get(reg, 0)
                # Reply: @C\r
                reply = f"@{chr(value)}\r".encode('ascii')
                self.in_buffer.extend(reply)

    def read(self, size: int = 1) -> bytes:
        """Read from input buffer."""
        result = bytes(self.in_buffer[:size])
        self.in_buffer = self.in_buffer[size:]
        return result

    def reset_input_buffer(self):
        """Clear input buffer."""
        self.in_buffer.clear()

    @property
    def in_waiting(self) -> int:
        """Bytes waiting in input buffer."""
        return len(self.in_buffer)

    def close(self):
        """Close fake serial port."""
        self._stop_keepalive()

    def _start_keepalive(self):
        """Start sending keep-alive #\r every 250ms."""
        if self.keepalive_active:
            return
        self.keepalive_active = True
        self.keepalive_thread = threading.Thread(target=self._keepalive_loop, daemon=True)
        self.keepalive_thread.start()

    def _stop_keepalive(self):
        """Stop keep-alive."""
        self.keepalive_active = False
        if self.keepalive_thread:
            self.keepalive_thread.join(timeout=0.5)
            self.keepalive_thread = None

    def _keepalive_loop(self):
        """Send #\r every 250ms."""
        while self.keepalive_active:
            self.in_buffer.extend(b'#\r')
            time.sleep(0.25)


if pytest:
    @pytest.fixture
    def um30():
        """Create UM30 instance with FakeSerial."""
        fake = FakeSerial()
        um = UM30(serial_obj=fake)
        yield um
        um.close()


def test_write_format(um30):
    """Test write command formatting (Section 2.1)."""
    um30.write(0x06, 0x0F)
    # Should send W060F\r
    assert um30._ser.out_buffer[-6:] == b'W060F\r'


def test_read_format(um30):
    """Test read command formatting and parsing (Section 3.1)."""
    level = um30.read(0x06)
    # Should send R0006\r and parse @0A\r
    assert um30._ser.out_buffer[-6:] == b'R0006\r'
    assert level == 0x0A


def test_read_char_format(um30):
    """Test read char formatting and parsing (Section 4.1)."""
    char = um30.read_char(0x2C)
    # Should send S002C\r and parse @U\r (first char of "UM30TW0100")
    assert um30._ser.out_buffer[-6:] == b'S002C\r'
    assert char == 'U'


def test_serial_number_assembly(um30):
    """Test serial number assembly from 10 char registers (Section 4.2, Table1-2)."""
    sn = um30.serial_number()
    assert sn == "UM30TW0100"


def test_led_range_validation(um30):
    """Test LED level validation against max (Section 2.5, Table1-1)."""
    max_level = um30.led_max()
    assert max_level == 20

    # Valid set
    um30.set_led(15)
    assert um30._ser.registers[0x06] == 15

    # Invalid set (exceeds max)
    with pytest.raises(UM30ValueError):
        um30.set_led(25)


def test_focus_area_4x_limit(um30):
    """Test 4X lens max 26 areas (Section 2.4)."""
    # Set lens to 4X
    um30._ser.registers[0x0D] = UM30.LENS_4X

    # Valid area
    um30.set_focus_area(0x19)  # Area 26
    assert um30._ser.registers[0x0E] == 0x19

    # Invalid area (exceeds 26)
    with pytest.raises(UM30ValueError):
        um30.set_focus_area(0x1C)  # Area 28: past AREA_ALL/AREA_LOCAL, invalid on 4X


def test_focus_area_10x_limit(um30):
    """Test 10X lens max 14 areas (Section 2.4)."""
    # Set lens to 10X
    um30._ser.registers[0x0D] = UM30.LENS_10X

    # Valid area
    um30.set_focus_area(0x0D)  # Area 14
    assert um30._ser.registers[0x0E] == 0x0D

    # Invalid area (exceeds 14)
    with pytest.raises(UM30ValueError):
        um30.set_focus_area(0x0E)  # Would be area 15


def test_focus_area_special(um30):
    """Test special focus areas AREA_ALL and AREA_LOCAL (Section 2.4)."""
    um30.set_focus_area(UM30.AREA_ALL)
    assert um30._ser.registers[0x0E] == 0x1A

    um30.set_focus_area(UM30.AREA_LOCAL)
    assert um30._ser.registers[0x0E] == 0x1B


def test_focus_position_16bit(um30):
    """Test 16-bit focus position split/join (Section 2.6, 3.3)."""
    # Read position
    pos = um30.focus_position()
    assert pos == 0x04B0  # 1200 from fake registers

    # Set position
    um30.set_focus_position(0x0176)
    assert um30._ser.registers[0x18] == 0x01  # High byte
    assert um30._ser.registers[0x19] == 0x76  # Low byte
    # Should also send KEY_ASSIGN_POSI
    assert um30._ser.registers[0x01] == (UM30.KEY_DOWN | UM30.KEY_ASSIGN_POSI)


def test_eeprom_bounds(um30):
    """Test EEPROM read/write bounds (Section 2.7, 3.5)."""
    # Valid write
    um30.eeprom_write(0xC0, 0x42)
    assert um30._ser.registers[0xC0] == 0x42

    # Valid read
    value = um30.eeprom_read(0xFF)
    assert value == um30._ser.registers[0xFF]

    # Out of bounds
    with pytest.raises(UM30ValueError):
        um30.eeprom_write(0xBF, 0x00)
    with pytest.raises(UM30ValueError):
        um30.eeprom_read(0x100)


def test_keepalive_not_confused_with_reply(um30):
    """Test that keep-alive '#\\r' is not confused with '@' reply (Section 7)."""
    # Enable remote control (triggers keep-alive)
    um30.remote_enable()
    time.sleep(0.3)  # Wait for keep-alive

    # Device should be sending #\r
    assert um30._ser.keepalive_active

    # Now read a register; should get clean reply despite keep-alive noise
    level = um30.read(0x06)
    assert level == 0x0A  # Should parse @0A\r, not get confused by #\r


def test_remote_enable_staflag_bit3(um30):
    """Test remote enable sets STAFLAG bit[3] (Section 2.3)."""
    # Initially disabled
    status = um30.status()
    assert not status['remote_control']

    # Enable
    um30.remote_enable()
    status = um30.status()
    assert status['remote_control']

    # Disable
    um30.remote_disable()
    status = um30.status()
    assert not status['remote_control']


def test_key_check(um30):
    """Test key check confirms written key (Section 2.2)."""
    um30.write(0x01, UM30.KEY_DOWN | UM30.KEY_LED_ONOFF)
    check = um30.key_check()
    assert check == (UM30.KEY_DOWN | UM30.KEY_LED_ONOFF)


def test_lens_type(um30):
    """Test lens type reading (Section 3.4, Table3-1)."""
    um30._ser.registers[0x0D] = UM30.LENS_10X
    assert um30.lens_type() == UM30.LENS_10X


def test_magnification_total_route(um30):
    """Test 16-bit magnification and total route (Table1-1)."""
    mag = um30.magnification()
    assert mag == 0x012C  # 300

    route = um30.total_route()
    assert route == 0x07D0  # 2000


def test_protocol_error_bad_response(um30):
    """Test protocol error on malformed response."""
    # Inject a bad response that survives the driver's input-buffer flush:
    # the device answers a read with a non-hex payload.
    um30._ser.registers[0x00] = 0x00
    original_write = um30._ser.write
    def bad_write(data):
        if data.startswith(b'R'):
            um30._ser.in_buffer.extend(b'@ZZ\r')
        else:
            original_write(data)
    um30._ser.write = bad_write
    with pytest.raises(UM30ProtocolError):
        um30.read(0x00)
    um30._ser.write = original_write


def test_autofocus_commands(um30):
    """Test autofocus mode commands (Section 2.4)."""
    um30.autofocus_manual()
    assert um30._ser.registers[0x01] == (UM30.KEY_DOWN | UM30.KEY_AF_MANUAL)

    um30.autofocus_single()
    assert um30._ser.registers[0x01] == (UM30.KEY_DOWN | UM30.KEY_AF_SINGLE)

    um30.autofocus_continuous()
    assert um30._ser.registers[0x01] == (UM30.KEY_DOWN | UM30.KEY_AF_CONTINUE)

    um30.autofocus_stop()
    assert um30._ser.registers[0x01] == (UM30.KEY_DOWN | UM30.KEY_AF_STOP)


def test_led_control(um30):
    """Test LED control commands (Section 2.5)."""
    # On/off toggle
    um30.led_on_off()
    assert um30._ser.registers[0x01] == (UM30.KEY_DOWN | UM30.KEY_LED_ONOFF)

    # Direct level set
    um30.set_led(12)
    assert um30._ser.registers[0x06] == 12

    # Current level
    assert um30.led_level() == 12


if __name__ == '__main__':
    if pytest:
        pytest.main([__file__, '-v'])
    else:
        print("pytest not installed; run: pip install pytest")
