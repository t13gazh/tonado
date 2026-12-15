"""Status LED service: steady light, low-battery blink, shutdown blink."""

import asyncio
import time

import pytest

from core.hardware.status_led import MockStatusLed, StatusLedOutput
from core.services import status_led_service, system_service
from core.services.status_led_service import LedPattern, StatusLedService
from core.services.system_service import SystemService


@pytest.fixture(autouse=True)
def fast_patterns(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(
        status_led_service.PATTERNS, LedPattern.LOW_BATTERY, ((True, 0.01), (False, 0.01))
    )
    monkeypatch.setitem(
        status_led_service.PATTERNS, LedPattern.SHUTTING_DOWN, ((True, 0.01), (False, 0.01))
    )


async def settle() -> None:
    await asyncio.sleep(0.1)


@pytest.mark.asyncio
async def test_steady_light_does_not_blink() -> None:
    led = MockStatusLed()
    service = StatusLedService(led)
    await service.start()
    await settle()
    assert led.history and all(led.history)
    assert service.pattern == LedPattern.ON
    await service.stop()


@pytest.mark.asyncio
async def test_low_battery_blinks_and_returns_to_steady() -> None:
    led = MockStatusLed()
    service = StatusLedService(led)
    await service.start()
    service.set_low_battery(True)
    await settle()
    assert False in led.history
    service.set_low_battery(False)
    await settle()
    count = len(led.history)
    await settle()
    assert len(led.history) == count  # no more toggling
    assert led.history[-1] is True
    await service.stop()


@pytest.mark.asyncio
async def test_shutdown_beats_low_battery_and_is_permanent() -> None:
    service = StatusLedService(MockStatusLed())
    await service.start()
    service.set_low_battery(True)
    service.halting()
    assert service.pattern == LedPattern.SHUTTING_DOWN
    service.set_low_battery(False)
    assert service.pattern == LedPattern.SHUTTING_DOWN
    await service.stop()


@pytest.mark.asyncio
async def test_stop_releases_the_pin() -> None:
    led = MockStatusLed()
    service = StatusLedService(led)
    await service.start()
    assert led.is_open
    await service.stop()
    assert not led.is_open


class BrokenLed(StatusLedOutput):
    def open(self) -> None:
        raise OSError("line busy")

    def set(self, on: bool) -> None:
        raise AssertionError("never opened")

    def close(self) -> None:
        raise AssertionError("never opened")


@pytest.mark.asyncio
async def test_missing_led_does_not_stop_the_box() -> None:
    service = StatusLedService(BrokenLed())
    await service.start()
    assert service.health()["status"] == "not_present"
    service.halting()  # must not raise
    await service.stop()


@pytest.mark.asyncio
async def test_shutdown_and_reboot_start_the_blinking() -> None:
    # Not a Pi: shutdown() only announces, it must not halt the test machine.
    system = SystemService()
    system._is_pi = False
    calls: list[str] = []
    system.on_halting = calls.append
    await system.shutdown()
    await system.reboot()
    assert calls == [True, True]


@pytest.mark.asyncio
async def test_halt_that_is_not_permitted_stops_the_blinking() -> None:
    system = SystemService()
    system._is_pi = True
    calls: list[bool] = []
    system.on_halting = calls.append
    system.before_poweroff = lambda: asyncio.sleep(0)
    system._may_run = lambda *cmd: asyncio.sleep(0, result=False)
    system._fire_and_forget = lambda *a, **k: None  # never halt the test machine
    await system.shutdown()
    await system.reboot()
    assert calls == [True, False, True, False]


@pytest.mark.asyncio
async def test_permitted_halt_blinks_before_the_command_fires(monkeypatch) -> None:
    monkeypatch.setattr(system_service, "HALT_BLINK_SECONDS", 0.05)
    system = SystemService()
    system._is_pi = True
    events: list[str] = []
    system.on_halting = lambda active: events.append("blink")
    system._may_run = lambda *cmd: asyncio.sleep(0, result=True)
    system._fire_and_forget = lambda *a, **k: events.append("fire")
    await system.reboot()
    await system.shutdown()
    assert events == ["blink", "fire", "blink", "fire"]


@pytest.mark.asyncio
async def test_halt_command_waits_for_the_blink(monkeypatch) -> None:
    monkeypatch.setattr(system_service, "HALT_BLINK_SECONDS", 0.2)
    system = SystemService()
    system._is_pi = True
    system._may_run = lambda *cmd: asyncio.sleep(0, result=True)
    fired: list[float] = []
    system._fire_and_forget = lambda *a, **k: fired.append(time.monotonic())
    start = time.monotonic()
    await system.reboot()
    assert fired[0] - start >= 0.2


@pytest.mark.asyncio
async def test_halting_can_be_withdrawn() -> None:
    service = StatusLedService(MockStatusLed())
    service.halting()
    service.halting(False)
    assert service.pattern == LedPattern.ON


class FailingLed(MockStatusLed):
    def set(self, on: bool) -> None:
        raise ValueError("request released")


@pytest.mark.asyncio
async def test_failing_loop_still_releases_the_pin_on_stop() -> None:
    led = FailingLed()
    service = StatusLedService(led)
    await service.start()
    await settle()
    await service.stop()
    assert not led.is_open
