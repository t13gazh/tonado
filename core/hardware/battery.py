"""PiSugar 3 battery board (optional), read directly over I2C.

No vendor daemon needed. Registers per the vendor's PiSugar 3 I2C datasheet.
"""

import logging
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

logger = logging.getLogger(__name__)

PISUGAR_ADDRESS = 0x57
_REG_POWER = 0x02  # bit 7: external power, bit 5: output on, bit 3: press lock, bit 0: button held
_REG_CONTROL = 0x03  # bit 4: soft shutdown (holding the button no longer cuts power)
_REG_OFF_DELAY = 0x09  # seconds until the output switches off
_REG_WRITE_PROTECT = 0x0B
_UNLOCK = 0x29
_REG_VOLTAGE_HIGH = 0x22
_REG_VOLTAGE_LOW = 0x23
_REG_PERCENT = 0x2A


@dataclass
class BatteryReading:
    percent: int
    voltage_mv: int
    plugged: bool


def probe_pisugar(attempts: int = 3) -> BatteryReading | None:
    """Presence check: a single failed transaction must not hide the battery."""
    for attempt in range(attempts):
        reading = read_pisugar()
        if reading is not None:
            return reading
        if attempt < attempts - 1:
            time.sleep(0.2)
    return None


def read_pisugar() -> BatteryReading | None:
    """Read the battery once. None if absent, unreadable or implausible.

    The board has no identification register. The range check keeps other
    chips at 0x57 (e.g. the EEPROM on RTC modules) from passing as a battery.
    """
    if not Path("/dev/i2c-1").exists():
        return None
    try:
        import smbus2

        with smbus2.SMBus(1) as bus:
            def reg(register: int) -> int:
                return bus.read_byte_data(PISUGAR_ADDRESS, register)

            power = reg(_REG_POWER)
            voltage = reg(_REG_VOLTAGE_HIGH) << 8 | reg(_REG_VOLTAGE_LOW)
            percent = reg(_REG_PERCENT)
    except (ImportError, OSError):
        return None

    if not (2500 <= voltage <= 4500 and 0 <= percent <= 100):
        logger.debug("Battery: implausible reading (%d mV, %d %%)", voltage, percent)
        return None
    return BatteryReading(percent=percent, voltage_mv=voltage, plugged=bool(power & 0x80))


def _update_register(bus, register: int, clear: int = 0, set_bits: int = 0) -> None:
    value = bus.read_byte_data(PISUGAR_ADDRESS, register)
    bus.write_byte_data(PISUGAR_ADDRESS, register, (value & ~clear) | set_bits)


def _write(action: Callable, attempts: int = 3) -> bool:
    """Run register writes with the board's write protection lifted.

    The writes are idempotent, so a failed transaction is simply repeated.
    """
    for attempt in range(attempts):
        if _write_once(action):
            return True
        if attempt < attempts - 1:
            time.sleep(0.2)
    return False


def _write_once(action: Callable) -> bool:
    try:
        import smbus2

        with smbus2.SMBus(1) as bus:
            bus.write_byte_data(PISUGAR_ADDRESS, _REG_WRITE_PROTECT, _UNLOCK)
            try:
                action(bus)
            finally:
                bus.write_byte_data(PISUGAR_ADDRESS, _REG_WRITE_PROTECT, 0)
    except (ImportError, OSError) as e:
        logger.warning("Battery: write failed: %s", e)
        return False
    return True


def read_button() -> bool | None:
    """Whether the power button is held right now. None if unreadable."""
    try:
        import smbus2

        with smbus2.SMBus(1) as bus:
            return bool(bus.read_byte_data(PISUGAR_ADDRESS, _REG_POWER) & 0x01)
    except (ImportError, OSError):
        return None


def take_over_button(enabled: bool) -> bool:
    """Leave switching off to us (True) or to the board (False).

    Taking over also lifts the board's press lock, so that a single press
    switches the box on. The lock stays off afterwards: it matters while the
    box is off.
    """

    def action(bus) -> None:
        bit = 0x10
        _update_register(bus, _REG_CONTROL, clear=bit, set_bits=bit if enabled else 0)
        if enabled:
            _update_register(bus, _REG_POWER, clear=0x08)

    return _write(action)


def cut_power_after(seconds: int) -> bool:
    """Switch the board's output off after a delay. The board keeps counting
    while the Pi halts; its button switches the output on again.
    """

    def action(bus) -> None:
        bus.write_byte_data(PISUGAR_ADDRESS, _REG_OFF_DELAY, seconds)
        _update_register(bus, _REG_POWER, clear=0x20)

    return _write(action)
