"""Battery monitoring: charge level, low-battery tone, power button, safe shutdown.

Only active when a battery board is detected at startup.
"""

import asyncio
import io
import logging
import math
import statistics
import struct
import wave
from collections import deque
from collections.abc import Callable

from core.hardware.battery import (
    BatteryReading,
    cut_power_after,
    probe_pisugar,
    read_button,
    read_pisugar,
    take_over_button,
)
from core.services.base import BaseService
from core.services.config_service import ConfigService
from core.services.player_service import PlayerService
from core.services.system_service import SystemService

logger = logging.getLogger(__name__)

POLL_SECONDS = 10.0
WARN_PERCENT = 15
REARM_PERCENT = 25
SHUTDOWN_PERCENT = 5
# The percentage alone must not switch the box off: a misread would do so on
# every boot. The voltage has to confirm that the cell is really empty.
SHUTDOWN_VOLTAGE_MV = 3500
SHUTDOWN_READINGS = 6  # consecutive polls, about one minute
MAX_READ_FAILURES = 3
BUTTON_POLL_SECONDS = 0.2
BUTTON_HOLD_SECONDS = 2.0
# Time for the Pi to halt before the board cuts the power.
POWER_OFF_DELAY_SECONDS = 45


def warning_tone(volume: int) -> bytes:
    """Two short falling beeps as WAV. Loudness follows the player volume.

    aplay has no volume control, so the level is encoded in the samples.
    """
    rate = 22050
    amplitude = 0.5 * max(20, min(volume, 100)) / 100 * 32767
    frames = bytearray()
    for frequency in (660, 440):
        count = int(rate * 0.18)
        fade = rate // 100  # 10 ms ramp against clicks
        for i in range(count):
            envelope = min(1.0, i / fade, (count - i) / fade)
            sample = amplitude * envelope * math.sin(2 * math.pi * frequency * i / rate)
            frames += struct.pack("<h", int(sample))
        frames += bytes(int(rate * 0.08) * 2)
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(rate)
        wav.writeframes(bytes(frames))
    return buffer.getvalue()


class BatteryService(BaseService):
    """Polls the battery and reacts to a low charge level."""

    def __init__(
        self,
        config: ConfigService,
        player: PlayerService,
        system: SystemService,
        reader: Callable[[], BatteryReading | None] = read_pisugar,
        enabled: bool = True,
        probe: Callable[[], BatteryReading | None] = probe_pisugar,
        button: Callable[[], bool | None] = read_button,
        take_button: Callable[[bool], bool] = take_over_button,
        power_off: Callable[[int], bool] = cut_power_after,
        on_low: Callable[[bool], None] | None = None,
    ) -> None:
        super().__init__()
        # Told when the charge drops to the warning level and when it recovers.
        self._on_low = on_low
        self._low = False
        self._config = config
        self._player = player
        self._system = system
        self._reader = reader
        self._enabled = enabled
        self._probe = probe
        self._button = button
        self._take_button = take_button
        self._power_off = power_off
        # A button still held from switching on must not switch off again.
        self._button_armed = False
        self._pressed_since: float | None = None
        self._button_task: asyncio.Task | None = None
        self._tone_error_logged = False
        self._present = False
        self._reading: BatteryReading | None = None
        # The reported percentage jumps by a few points between reads.
        self._percents: deque[int] = deque(maxlen=5)
        self._failures = 0
        self._low_readings = 0
        self._warned = False
        self._task: asyncio.Task | None = None

    async def start(self) -> None:
        if not self._enabled:
            return
        reading = await asyncio.to_thread(self._probe)
        if reading is None:
            return
        self._present = True
        await self.update(reading)
        self._task = asyncio.create_task(self._poll_loop())
        self._system.before_poweroff = self.arm_power_off
        if await asyncio.to_thread(self._take_button, True):
            self._button_task = asyncio.create_task(self._button_loop())
        else:
            # Half taken over would mean a button that does nothing at all.
            await asyncio.to_thread(self._take_button, False)
        logger.info("Battery detected: %d %%", reading.percent)

    async def stop(self) -> None:
        for task in (self._task, self._button_task):
            if task:
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    pass
        self._task = None
        if self._button_task:
            self._button_task = None
            # Without us the board's own hard switch-off has to work again.
            await asyncio.to_thread(self._take_button, False)

    async def arm_power_off(self) -> None:
        """Called right before the system halts, whatever triggered it."""
        if not await asyncio.to_thread(self._power_off, POWER_OFF_DELAY_SECONDS):
            logger.error("Battery board stays on after shutdown")

    async def update_button(self, pressed: bool | None, now: float) -> None:
        """Process one button sample; holding it shuts the box down."""
        if not pressed:
            self._pressed_since = None
            if pressed is False:
                self._button_armed = True
            return
        if not self._button_armed:
            return
        if self._pressed_since is None:
            self._pressed_since = now
        elif now - self._pressed_since >= BUTTON_HOLD_SECONDS:
            self._button_armed = False
            logger.info("Power button held, shutting down")
            await self._system.shutdown()

    def health(self) -> dict:
        if not self._present:
            return {"status": "not_present", "detail": "Kein Akku erkannt"}
        if self._reading is None:
            return {"status": "error", "detail": "Akku nicht lesbar"}
        percent = int(statistics.median(self._percents))
        return {
            "status": "ok",
            "detail": f"{percent} %",
            "percent": percent,
            "plugged": self._reading.plugged,
        }

    async def update(self, reading: BatteryReading | None) -> None:
        """Process one reading."""
        if reading is None:
            self._failures += 1
            self._low_readings = 0
            if self._failures >= MAX_READ_FAILURES:
                self._reading = None
                self._percents.clear()
                self._set_low(False)  # state unknown: do not keep blinking
            return
        self._failures = 0
        self._reading = reading
        self._percents.append(reading.percent)
        percent = int(statistics.median(self._percents))

        if reading.plugged or percent >= REARM_PERCENT:
            self._warned = False
            self._set_low(False)
        elif percent <= WARN_PERCENT:
            self._set_low(True)
        if reading.plugged:
            self._low_readings = 0
            return

        if percent <= SHUTDOWN_PERCENT and reading.voltage_mv < SHUTDOWN_VOLTAGE_MV:
            self._low_readings += 1
            if self._low_readings >= SHUTDOWN_READINGS:
                # Counting restarts, so a failed shutdown is tried again.
                self._low_readings = 0
                logger.warning("Battery empty (%d %%), shutting down", percent)
                await self._system.shutdown()
                return
        else:
            self._low_readings = 0

        # A muted box stays silent; the tone follows once it is turned up.
        if percent <= WARN_PERCENT and not self._warned and self._player.state.volume > 0:
            if await self._config.get("battery.warning_sound") is True:
                # Stays unarmed until a playback succeeds, so a busy audio
                # device only delays the tone.
                self._warned = await self._play_tone()

    def _set_low(self, low: bool) -> None:
        if low != self._low:
            self._low = low
            if self._on_low:
                self._on_low(low)

    async def _play_tone(self) -> bool:
        proc = None
        try:
            proc = await asyncio.create_subprocess_exec(
                "aplay", "-q", "-",
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.DEVNULL,
                stderr=asyncio.subprocess.PIPE,
            )
            _, stderr = await asyncio.wait_for(
                proc.communicate(warning_tone(self._player.state.volume)), timeout=5
            )
        except (OSError, TimeoutError) as e:
            if proc is not None and proc.returncode is None:
                proc.kill()
                await proc.wait()
            self._log_tone_error(str(e))
            return False
        if proc.returncode != 0:
            self._log_tone_error(stderr.decode(errors="replace").strip())
            return False
        return True

    def _log_tone_error(self, reason: str) -> None:
        """Warn once; the tone is retried every poll while the device is busy."""
        if not self._tone_error_logged:
            self._tone_error_logged = True
            logger.warning("Low-battery tone failed: %s", reason)

    async def _poll_loop(self) -> None:
        while True:
            await asyncio.sleep(POLL_SECONDS)
            try:
                await self.update(await asyncio.to_thread(self._reader))
            except Exception:
                logger.exception("Battery poll failed")

    async def _button_loop(self) -> None:
        while True:
            await asyncio.sleep(BUTTON_POLL_SECONDS)
            try:
                pressed = await asyncio.to_thread(self._button)
                await self.update_button(pressed, asyncio.get_running_loop().time())
            except Exception:
                logger.exception("Button poll failed")
