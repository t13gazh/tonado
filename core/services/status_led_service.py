"""Status LED blink patterns.

Lit steadily means "running". Two things change that:

- the battery is low: slow blink, until it is charged again;
- the box is shutting down or restarting: fast blink. This is the answer to
  holding the power button, so it shows at once that the press was understood.

Shutting down wins over low battery and never goes back.
"""

import asyncio
import logging
from enum import StrEnum

from core.hardware.status_led import StatusLedOutput
from core.services.base import BaseService

logger = logging.getLogger(__name__)


class LedPattern(StrEnum):
    ON = "on"
    LOW_BATTERY = "low_battery"
    SHUTTING_DOWN = "shutting_down"


# (lit, seconds) steps, repeated. `None` = hold until the pattern changes.
PATTERNS: dict[LedPattern, tuple[tuple[bool, float | None], ...]] = {
    LedPattern.ON: ((True, None),),
    LedPattern.LOW_BATTERY: ((True, 1.0), (False, 1.0)),
    LedPattern.SHUTTING_DOWN: ((True, 0.15), (False, 0.15)),
}


class StatusLedService(BaseService):
    def __init__(self, output: StatusLedOutput) -> None:
        super().__init__()
        self._output = output
        self._low_battery = False
        self._halting = False
        self._changed = asyncio.Event()
        self._task: asyncio.Task | None = None

    @property
    def pattern(self) -> LedPattern:
        if self._halting:
            return LedPattern.SHUTTING_DOWN
        if self._low_battery:
            return LedPattern.LOW_BATTERY
        return LedPattern.ON

    def set_low_battery(self, low: bool) -> None:
        self._low_battery = low
        self._changed.set()

    def halting(self, active: bool = True) -> None:
        """The box is about to shut down or restart (or, False, it will not)."""
        self._halting = active
        self._changed.set()

    async def start(self) -> None:
        try:
            self._output.open()
        except (OSError, ImportError) as e:
            # No LED is not a reason to stop the box: it only goes without blinking.
            logger.warning("Status LED not available: %s", e)
            return
        self._task = asyncio.create_task(self._run())

    async def stop(self) -> None:
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            except Exception:
                logger.exception("Status LED loop had failed")
            finally:
                self._task = None
                self._output.close()

    def health(self) -> dict:
        if self._task is None or self._task.done():
            return {"status": "not_present", "detail": "Status-LED nicht verfügbar"}
        return {"status": "ok", "detail": self.pattern.value}

    async def _run(self) -> None:
        while True:
            steps = PATTERNS[self.pattern]
            self._changed.clear()
            for lit, seconds in steps:
                try:
                    self._output.set(lit)
                except Exception:
                    logger.exception("Status LED write failed, giving up")
                    return
                try:
                    await asyncio.wait_for(self._changed.wait(), seconds)
                except TimeoutError:
                    continue
                break  # pattern changed: start over with the new one
