"""PiSugar 3 battery board (optional), read directly over I2C.

No vendor daemon needed. Registers per the vendor's PiSugar 3 I2C datasheet.
"""

import logging
import time
from dataclasses import dataclass
from pathlib import Path

logger = logging.getLogger(__name__)

PISUGAR_ADDRESS = 0x57
_REG_POWER = 0x02  # bit 7: external power present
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
