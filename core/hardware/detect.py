"""Hardware auto-detection for Raspberry Pi.

Detects Pi model, RFID reader, audio output, gyro sensor, and GPIO layout.
Returns a structured hardware profile used by the setup wizard.
"""

import logging
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from core.hardware.battery import probe_pisugar
from core.hardware.gyro import find_gyro_address

logger = logging.getLogger(__name__)


@dataclass
class PiModel:
    """Detected Raspberry Pi model information."""

    model: str = "unknown"
    revision: str = "unknown"
    ram_mb: int = 0
    has_wifi: bool = False
    has_bluetooth: bool = False
    supported: bool = False


@dataclass
class AudioOutput:
    """Detected audio output configuration."""

    name: str = "unknown"
    type: str = "unknown"  # "analog", "hdmi", "i2s", "usb"
    device: str = ""
    recommended: bool = False


@dataclass
class HardwareProfile:
    """Complete hardware profile of the system."""

    pi: PiModel = field(default_factory=PiModel)
    rfid_reader: str = "none"  # "rc522", "pn532", "usb", "none"
    rfid_device: str = ""
    audio_outputs: list[AudioOutput] = field(default_factory=list)
    gyro_detected: bool = False
    battery_detected: bool = False
    gpio_available: bool = False
    is_mock: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "pi": asdict(self.pi),
            "rfid": {
                "reader": self.rfid_reader,
                "device": self.rfid_device,
            },
            "audio": [asdict(a) for a in self.audio_outputs],
            "gyro_detected": self.gyro_detected,
            "battery_detected": self.battery_detected,
            "gpio_available": self.gpio_available,
            "is_mock": self.is_mock,
        }


# Pi model lookup by revision code (partial, most common models)
_PI_MODELS: dict[str, tuple[str, int, bool, bool]] = {
    # revision: (model, ram_mb, wifi, bluetooth)
    "9000c1": ("Pi Zero W", 512, True, True),
    "902120": ("Pi Zero 2 W", 512, True, True),
    "a02082": ("Pi 3B", 1024, True, True),
    "a22082": ("Pi 3B", 1024, True, True),
    "a020d3": ("Pi 3B+", 1024, True, True),
    "a03111": ("Pi 4B (1GB)", 1024, True, True),
    "b03111": ("Pi 4B (2GB)", 2048, True, True),
    "b03112": ("Pi 4B (2GB)", 2048, True, True),
    "c03111": ("Pi 4B (4GB)", 4096, True, True),
    "c03112": ("Pi 4B (4GB)", 4096, True, True),
    "d03114": ("Pi 4B (8GB)", 8192, True, True),
    "c04170": ("Pi 5 (4GB)", 4096, True, True),
    "d04170": ("Pi 5 (8GB)", 8192, True, True),
}

# Unsupported models (no WiFi)
_UNSUPPORTED_MODELS = {"Pi B+", "Pi A+", "Pi 2B"}


# RC522 and commonly sold clones identify themselves via the VersionReg
# (0x37). NXP original: 0x91/0x92. Fudan/FM17522 clones are widespread
# in budget RFID kits and report 0x88 or 0xB2 but speak the same
# protocol — rejecting them broke detection on otherwise-fine hardware.
_RC522_VERSION_IDS = {0x91, 0x92, 0x88, 0xB2}

# HID names (lowercased) that reveal the device is NOT an RFID reader.
# USB-RFID readers emulate a keyboard, but they report product names
# like "HXGCoLtd Human Interface" or "Sycreader USB Reader". Any device
# that clearly identifies as a keyboard/mouse/touchpad/gamepad/etc. is
# excluded from the RFID probe so users' keyboards don't get mapped.
_HID_NON_RFID_HINTS = (
    "keyboard",
    "keypad",
    "mouse",
    "touchpad",
    "trackpad",
    "gamepad",
    "joystick",
    "controller",
    "headset",
    "webcam",
)


def detect_pi_model() -> PiModel:
    """Detect the Raspberry Pi model from /proc/cpuinfo."""
    cpuinfo = Path("/proc/cpuinfo")
    if not cpuinfo.exists():
        return PiModel()

    try:
        content = cpuinfo.read_text()

        # Extract revision
        revision_match = re.search(r"^Revision\s*:\s*(\w+)$", content, re.MULTILINE)
        if not revision_match:
            return PiModel()

        revision = revision_match.group(1).strip()

        # Extract model name from "Model" line
        model_match = re.search(r"^Model\s*:\s*(.+)$", content, re.MULTILINE)
        model_name = model_match.group(1).strip() if model_match else "unknown"

        # Look up in known models
        info = _PI_MODELS.get(revision)
        if info:
            name, ram, wifi, bt = info
            supported = name not in _UNSUPPORTED_MODELS and wifi
            return PiModel(
                model=name,
                revision=revision,
                ram_mb=ram,
                has_wifi=wifi,
                has_bluetooth=bt,
                supported=supported,
            )

        # Fallback: use model name from cpuinfo
        has_wifi = "Zero W" in model_name or "3" in model_name or "4" in model_name or "5" in model_name
        return PiModel(
            model=model_name,
            revision=revision,
            ram_mb=0,
            has_wifi=has_wifi,
            has_bluetooth=has_wifi,
            supported=has_wifi,
        )

    except Exception as e:
        logger.warning("Could not detect Pi model: %s", e)
        return PiModel()


def _hid_device_name(index: int) -> str:
    """Read the human-readable HID product name for /dev/hidrawN.

    Returns an empty string if sysfs can't be read (mock systems, old
    kernels, permission issues).
    """
    uevent = Path(f"/sys/class/hidraw/hidraw{index}/device/uevent")
    if not uevent.exists():
        return ""
    try:
        for line in uevent.read_text().splitlines():
            if line.startswith("HID_NAME="):
                return line.split("=", 1)[1].strip()
    except OSError:
        pass
    return ""


def _hid_looks_like_rfid(name: str) -> bool:
    """Reject HID devices that clearly identify as something other than RFID."""
    if not name:
        # No name information: cautiously accept — this preserves detection
        # on systems where sysfs isn't mounted the way we expect.
        return True
    lower = name.lower()
    return not any(hint in lower for hint in _HID_NON_RFID_HINTS)


def detect_rfid() -> tuple[str, str]:
    """Detect connected RFID reader. Returns (type, device_path).

    Checks USB HID first (no config required), then SPI (RC522), then I2C (PN532).
    USB HID devices that report as keyboards/mice/etc. are skipped so a
    plugged-in keyboard doesn't get mis-assigned as the card reader.
    """
    # Check USB HID first — works without SPI/I2C config
    for i in range(4):
        hidraw = Path(f"/dev/hidraw{i}")
        if not hidraw.exists():
            continue
        name = _hid_device_name(i)
        if not _hid_looks_like_rfid(name):
            logger.debug("RFID: ignoring %s — looks like %s", hidraw, name)
            continue
        logger.info("RFID: USB HID reader detected on %s (%s)", hidraw, name or "unknown")
        return "usb", str(hidraw)

    # Check SPI (RC522) — verify chip responds, not just SPI device exists
    spi_device = Path("/dev/spidev0.0")
    if spi_device.exists():
        try:
            import spidev
            import time
            spi = spidev.SpiDev()
            spi.open(0, 0)
            spi.max_speed_hz = 1000000
            spi.mode = 0
            # Soft reset (command 0x0F to register 0x01) to init chip state
            spi.xfer2([0x01 << 1, 0x0F])
            time.sleep(0.05)
            # Read RC522 version register (0x37) twice for stability
            version = spi.xfer2([0x37 << 1 | 0x80, 0x00])[1]
            version2 = spi.xfer2([0x37 << 1 | 0x80, 0x00])[1]
            spi.close()
            # Accept official MFRC522 versions AND commonly sold FM17522
            # clones. Require stable read to filter out SPI noise.
            if version == version2 and version in _RC522_VERSION_IDS:
                logger.info("RFID: RC522 detected on SPI (version 0x%02x)", version)
                return "rc522", str(spi_device)
            else:
                logger.debug("RFID: SPI device found but no RC522 chip (got 0x%02x/0x%02x)", version, version2)
        except ImportError:
            logger.warning("RFID: SPI device found but spidev module not installed")
        except Exception as e:
            logger.debug("RFID: SPI probe failed: %s", e)
    else:
        logger.debug("RFID: SPI not available (enable with dtparam=spi=on in config.txt)")

    # Check I2C for PN532
    i2c_bus = Path("/dev/i2c-1")
    if i2c_bus.exists():
        try:
            import smbus2
            bus = smbus2.SMBus(1)
            try:
                # PN532 default address
                bus.read_byte(0x24)
                bus.close()
                logger.info("RFID: PN532 detected on I2C")
                return "pn532", str(i2c_bus)
            except OSError:
                bus.close()
        except ImportError:
            logger.warning("RFID: I2C device found but smbus2 module not installed")
    else:
        logger.debug("RFID: I2C not available (enable with dtparam=i2c_arm=on in config.txt)")

    return "none", ""


def detect_audio() -> list[AudioOutput]:
    """Detect available audio outputs."""
    outputs: list[AudioOutput] = []

    # Check ALSA cards
    cards_path = Path("/proc/asound/cards")
    if cards_path.exists():
        try:
            content = cards_path.read_text()
            for line in content.splitlines():
                line = line.strip()
                if not line or line[0].isdigit():
                    match = re.match(r"\s*(\d+)\s+\[(\w+)\s*\]:\s*(.+)", line)
                    if match:
                        card_num = match.group(1)
                        card_id = match.group(2)
                        card_name = match.group(3).strip()

                        if "bcm2835" in card_name.lower():
                            outputs.append(AudioOutput(
                                name="Eingebauter Audio-Ausgang (3.5mm)",
                                type="analog",
                                device=f"hw:{card_num}",
                            ))
                        elif "hdmi" in card_name.lower():
                            outputs.append(AudioOutput(
                                name="HDMI Audio",
                                type="hdmi",
                                device=f"hw:{card_num}",
                            ))
                        elif "hifiberry" in card_id.lower() or "i2s" in card_name.lower():
                            # Use friendly name for known DACs
                            friendly = card_name
                            if "hifiberry" in card_id.lower():
                                friendly = "HifiBerry DAC"
                            outputs.append(AudioOutput(
                                name=friendly,
                                type="i2s",
                                device=f"hw:{card_num}",
                                recommended=True,
                            ))
                        elif "usb" in card_name.lower():
                            outputs.append(AudioOutput(
                                name=f"USB Audio ({card_name})",
                                type="usb",
                                device=f"hw:{card_num}",
                            ))
                        else:
                            outputs.append(AudioOutput(
                                name=card_name,
                                type="unknown",
                                device=f"hw:{card_num}",
                            ))
        except Exception as e:
            logger.warning("Could not detect audio: %s", e)

    # If no I2S DAC found, mark analog as fallback recommendation
    if outputs and not any(a.recommended for a in outputs):
        for a in outputs:
            if a.type == "analog":
                a.recommended = True
                break

    return outputs


def is_gyro_present() -> bool:
    """Check if MPU6050 gyro sensor is connected on I2C."""
    i2c_bus = Path("/dev/i2c-1")
    if not i2c_bus.exists():
        return False

    try:
        import smbus2
        with smbus2.SMBus(1) as bus:
            return find_gyro_address(bus) is not None
    except (ImportError, OSError):
        return False


def detect_gpio() -> bool:
    """Check if GPIO is accessible."""
    return Path("/dev/gpiomem").exists() or Path("/dev/mem").exists()


# ---------------------------------------------------------------------------
# GPIO pin management for button feature
# ---------------------------------------------------------------------------

# GPIO pins occupied by known hardware
OCCUPIED_GPIOS: dict[str, set[int]] = {
    "hifiberry_i2s": {16, 18, 19, 20, 21, 26},
    "spi_rfid": {7, 8, 9, 10, 11, 24, 25},
    "i2c": {2, 3},
    "onoff_shim": {4, 17},  # GPIO 4 = power-off signal, GPIO 17 = shutdown button
    "uart": {14, 15},
    "eeprom": {0, 1},
    "status_led": {23},  # lit while the Pi has power (config.txt: gpio=23=op,dh)
}

# All usable BCM GPIO pins on the 40-pin header
ALL_USER_GPIOS: set[int] = {
    2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13,
    14, 15, 16, 17, 18, 19, 20, 21, 22, 23,
    24, 25, 26, 27,
}


def get_occupied_gpios(profile: HardwareProfile) -> set[int]:
    """Calculate which GPIOs are occupied based on detected hardware."""
    occupied: set[int] = set()
    occupied |= OCCUPIED_GPIOS["eeprom"]  # Always reserved
    occupied |= OCCUPIED_GPIOS["uart"]  # Always reserved (console)
    occupied |= OCCUPIED_GPIOS["status_led"]  # An output: a button here would short it

    # I2S audio (HifiBerry etc.)
    if any(a.type == "i2s" for a in profile.audio_outputs):
        occupied |= OCCUPIED_GPIOS["hifiberry_i2s"]

    # SPI RFID (RC522)
    if profile.rfid_reader == "rc522":
        occupied |= OCCUPIED_GPIOS["spi_rfid"]

    # I2C (gyro, battery board, PN532)
    if profile.gyro_detected or profile.battery_detected or profile.rfid_reader == "pn532":
        occupied |= OCCUPIED_GPIOS["i2c"]

    return occupied


def get_free_gpios(profile: HardwareProfile) -> list[int]:
    """Return sorted list of GPIOs available for button use."""
    occupied = get_occupied_gpios(profile)
    free = ALL_USER_GPIOS - occupied
    return sorted(free)


def detect_all(skip_rfid: bool = False) -> HardwareProfile:
    """Run full hardware detection and return a complete profile.

    Args:
        skip_rfid: If True, skip RFID SPI probe to avoid disrupting
                   a running card scan loop. RFID fields will be None.
    """
    logger.info("Starting hardware detection...")

    pi = detect_pi_model()
    if pi.model == "unknown":
        # Not running on a Pi — return mock profile
        logger.info("Not running on Raspberry Pi, returning mock profile")
        return HardwareProfile(is_mock=True)

    if skip_rfid:
        rfid_type, rfid_device = None, None
        logger.info("RFID: skipped (reader already running)")
    else:
        rfid_type, rfid_device = detect_rfid()
    audio = detect_audio()
    gyro = is_gyro_present()
    gpio = detect_gpio()
    battery = probe_pisugar() is not None

    profile = HardwareProfile(
        pi=pi,
        rfid_reader=rfid_type,
        rfid_device=rfid_device,
        audio_outputs=audio,
        gyro_detected=gyro,
        battery_detected=battery,
        gpio_available=gpio,
    )

    logger.info(
        "Hardware detected: %s, RFID=%s, Audio=%d outputs, Gyro=%s, GPIO=%s",
        pi.model, rfid_type, len(audio), gyro, gpio,
    )
    return profile
