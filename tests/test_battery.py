"""Battery service and gyro address detection."""

import wave
from io import BytesIO
from unittest.mock import AsyncMock, MagicMock

import pytest

from core.hardware.battery import BatteryReading
from core.hardware.gyro import find_gyro_address
from core.services import system_service
from core.services.battery_service import (
    SHUTDOWN_READINGS,
    BatteryService,
    warning_tone,
)


def reading(percent: int, voltage: int = 3900, plugged: bool = False) -> BatteryReading:
    return BatteryReading(percent=percent, voltage_mv=voltage, plugged=plugged)


def make_service(sound: bool = True) -> BatteryService:
    config = MagicMock()
    config.get = AsyncMock(return_value=sound)
    system = MagicMock()
    system.shutdown = AsyncMock()
    player = MagicMock()
    player.state.volume = 50
    service = BatteryService(
        config, player, system,
        reader=lambda: None, probe=lambda: None,
        button=lambda: False,
        take_button=MagicMock(return_value=True),
        power_off=MagicMock(return_value=True),
    )
    service._present = True
    service._play_tone = AsyncMock(return_value=True)
    return service


@pytest.mark.asyncio
async def test_absent_battery_stays_inactive():
    service = make_service()
    service._present = False
    await service.start()
    assert service.health()["status"] == "not_present"
    assert service._task is None


@pytest.mark.asyncio
async def test_percent_is_smoothed():
    service = make_service()
    for percent in (85, 88, 85):
        await service.update(reading(percent))
    assert service.health()["percent"] == 85


@pytest.mark.asyncio
async def test_tone_once_per_discharge():
    service = make_service()
    for _ in range(3):
        await service.update(reading(12))
    assert service._play_tone.await_count == 1
    await service.update(reading(12, plugged=True))
    await service.update(reading(12))
    assert service._play_tone.await_count == 2


@pytest.mark.asyncio
async def test_low_charge_is_reported_once_and_cleared_on_charging():
    service = make_service()
    service._on_low = MagicMock()
    for _ in range(3):
        await service.update(reading(12))
    service._on_low.assert_called_once_with(True)
    await service.update(reading(12, plugged=True))
    service._on_low.assert_called_with(False)
    assert service._on_low.call_count == 2


@pytest.mark.asyncio
async def test_charge_between_warning_and_rearm_keeps_low_state():
    service = make_service()
    service._on_low = MagicMock()
    await service.update(reading(12))
    # Median of 12, 20 is 16: above the warning level, below the re-arm level.
    await service.update(reading(20))
    service._on_low.assert_called_once_with(True)


@pytest.mark.asyncio
async def test_unreadable_battery_ends_the_low_state():
    service = make_service()
    service._on_low = MagicMock()
    await service.update(reading(12))
    for _ in range(3):
        await service.update(None)
    service._on_low.assert_called_with(False)


@pytest.mark.asyncio
async def test_tone_disabled_by_default():
    service = make_service(sound=None)
    await service.update(reading(10))
    service._play_tone.assert_not_awaited()


@pytest.mark.asyncio
async def test_failed_tone_is_retried():
    service = make_service()
    service._play_tone.return_value = False
    await service.update(reading(10))
    await service.update(reading(10))
    assert service._play_tone.await_count == 2


@pytest.mark.asyncio
async def test_shutdown_after_consecutive_empty_readings():
    service = make_service()
    for _ in range(SHUTDOWN_READINGS - 1):
        await service.update(reading(3, voltage=3300))
    service._system.shutdown.assert_not_awaited()
    await service.update(reading(3, voltage=3300))
    service._system.shutdown.assert_awaited_once()
    # Tried again if the box is still running a minute later.
    for _ in range(SHUTDOWN_READINGS):
        await service.update(reading(3, voltage=3300))
    assert service._system.shutdown.await_count == 2


@pytest.mark.asyncio
@pytest.mark.parametrize("kwargs", [{"voltage": 3900}, {"voltage": 3300, "plugged": True}])
async def test_no_shutdown_when_voltage_ok_or_plugged(kwargs):
    service = make_service()
    for _ in range(SHUTDOWN_READINGS * 2):
        await service.update(reading(0, **kwargs))
    service._system.shutdown.assert_not_awaited()


@pytest.mark.asyncio
async def test_read_failures_hide_the_level():
    service = make_service()
    await service.update(reading(50))
    for _ in range(3):
        await service.update(None)
    assert service.health()["status"] == "error"


@pytest.mark.asyncio
async def test_muted_box_stays_silent_until_turned_up():
    service = make_service()
    service._player.state.volume = 0
    await service.update(reading(10))
    service._play_tone.assert_not_awaited()
    service._player.state.volume = 30
    await service.update(reading(10))
    service._play_tone.assert_awaited_once()


def test_warning_tone_is_a_wav():
    with wave.open(BytesIO(warning_tone(0))) as wav:
        assert wav.getnframes() > 0


class FakeBus:
    def __init__(self, registers: dict[int, int]) -> None:
        self.registers = registers

    def read_byte_data(self, address: int, register: int) -> int:
        if address not in self.registers:
            raise OSError
        return self.registers[address]


@pytest.mark.parametrize(
    ("registers", "expected"),
    [
        ({0x68: 0x68}, 0x68),
        ({0x68: 0x00}, None),  # battery board clock, not a gyro
        ({0x68: 0x00, 0x69: 0x68}, 0x69),
        ({0x68: 0x70}, 0x68),  # compatible chip
        ({0x68: 0x71}, 0x68),  # MPU9250
        ({}, None),
    ],
)
def test_find_gyro_address(registers, expected):
    assert find_gyro_address(FakeBus(registers)) == expected


@pytest.mark.asyncio
async def test_holding_the_button_shuts_down_once():
    service = make_service()
    for now, pressed in ((0, False), (1, True), (2.9, True)):
        await service.update_button(pressed, now)
    service._system.shutdown.assert_not_awaited()
    await service.update_button(True, 3.0)
    await service.update_button(True, 9.0)
    service._system.shutdown.assert_awaited_once()


@pytest.mark.asyncio
async def test_button_held_from_switching_on_is_ignored():
    service = make_service()
    for now in (0, 3, 6):
        await service.update_button(True, now)
    service._system.shutdown.assert_not_awaited()


@pytest.mark.asyncio
async def test_start_takes_over_the_button_and_stop_returns_it():
    service = make_service()
    service._probe = lambda: reading(80)
    await service.start()
    assert service._system.before_poweroff == service.arm_power_off
    await service.stop()
    assert [c.args for c in service._take_button.call_args_list] == [(True,), (False,)]


@pytest.mark.asyncio
async def test_failed_takeover_hands_the_button_back():
    service = make_service()
    service._probe = lambda: reading(80)
    service._take_button.return_value = False
    await service.start()
    assert service._button_task is None
    assert [c.args for c in service._take_button.call_args_list] == [(True,), (False,)]
    await service.stop()


@pytest.mark.asyncio
@pytest.mark.parametrize(("rc", "armed"), [(0, 1), (1, 0)])
async def test_power_cut_only_when_shutdown_is_permitted(monkeypatch, rc, armed):
    monkeypatch.setattr(system_service, "async_run", AsyncMock(return_value=(rc, "", "")))
    system = system_service.SystemService()
    system._is_pi = True
    system._fire_and_forget = MagicMock()
    system.before_poweroff = AsyncMock()
    await system.shutdown()
    assert system.before_poweroff.await_count == armed
    system._fire_and_forget.assert_called_once()
