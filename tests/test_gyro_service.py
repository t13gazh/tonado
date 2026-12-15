"""Tests for the GyroService service layer (H6).

The gesture algorithm itself is covered by test_gyro.py. This file
exercises the service wrapper: enable/disable, calibration flow,
health reporting, and event publishing.
"""

import asyncio

import pytest
import pytest_asyncio

from core.hardware.gyro import AccelData, AxisMapping, MockGyroSensor
from core.services.config_service import ConfigService
from core.services.event_bus import EventBus
from core.services.gyro_service import GyroService


class ScriptedSensor(MockGyroSensor):
    """Sensor that returns pre-scripted readings in order."""

    def __init__(self, readings: list[AccelData]) -> None:
        super().__init__()
        self._readings = list(readings)
        self._idx = 0

    async def read_accel(self) -> AccelData:
        if not self._readings:
            return AccelData(x=0, y=0, z=1)
        reading = self._readings[self._idx % len(self._readings)]
        self._idx += 1
        return reading


@pytest.fixture
def sensor() -> ScriptedSensor:
    return ScriptedSensor([AccelData(x=0, y=0, z=1)])


@pytest.mark.asyncio
async def test_start_disabled_does_nothing(
    sensor: ScriptedSensor, event_bus: EventBus
) -> None:
    svc = GyroService(sensor, event_bus, enabled=False)
    await svc.start()
    assert svc._poll_task is None
    await svc.stop()


@pytest.mark.asyncio
async def test_health_reports_mock_sensor(
    sensor: ScriptedSensor, event_bus: EventBus
) -> None:
    svc = GyroService(sensor, event_bus, enabled=True)
    health = svc.health()
    assert health["status"] == "not_configured"
    assert "Mock" in health["detail"]


@pytest.mark.asyncio
async def test_enabled_setter(
    sensor: ScriptedSensor, event_bus: EventBus
) -> None:
    svc = GyroService(sensor, event_bus, enabled=True)
    assert svc.enabled is True
    svc.enabled = False
    assert svc.enabled is False


@pytest.mark.asyncio
async def test_calibration_requires_samples(
    sensor: ScriptedSensor, event_bus: EventBus
) -> None:
    """calibrate_save with no collected samples raises RuntimeError."""
    svc = GyroService(sensor, event_bus, enabled=False)
    with pytest.raises(RuntimeError, match="Missing samples"):
        await svc.calibrate_save()


@pytest.mark.asyncio
async def test_calibrate_collect_rest_needs_enough_samples(
    sensor: ScriptedSensor, event_bus: EventBus
) -> None:
    """A collect with < 10 samples must raise."""
    svc = GyroService(sensor, event_bus, enabled=False)
    await svc.calibrate_start()
    # Fire collect and finish immediately — no readings came in
    async def _finish():
        await asyncio.sleep(0.05)
        svc._collect_done.set()

    asyncio.create_task(_finish())
    with pytest.raises(RuntimeError, match="Too few rest"):
        await svc.calibrate_collect_rest()


@pytest.mark.asyncio
async def test_flip_forward_toggles_sign(
    sensor: ScriptedSensor,
    event_bus: EventBus,
    config_service: ConfigService,
) -> None:
    svc = GyroService(sensor, event_bus, config=config_service, enabled=False)
    initial = svc.axis_map.fwd
    await svc.flip_forward()
    assert svc.axis_map.fwd == tuple(-c for c in initial)
    # Second flip restores
    await svc.flip_forward()
    assert svc.axis_map.fwd == initial


@pytest.mark.asyncio
async def test_load_calibration_from_config(
    sensor: ScriptedSensor,
    event_bus: EventBus,
    config_service: ConfigService,
) -> None:
    """Stored calibration is rehydrated on start()."""
    custom = AxisMapping(fwd=(0.0, -1.0, 0.0)).to_dict()
    await config_service.set("gyro.axis_map", custom)
    await config_service.set("gyro.bias", {"x": 0.01, "y": 0.02, "z": 0.03})
    await config_service.set("gyro.calibrated", True)

    svc = GyroService(
        sensor, event_bus, config=config_service, enabled=True
    )
    await svc.start()
    try:
        # Give the poll loop a tick to run at least once
        await asyncio.sleep(0.05)
        assert svc.calibrated is True
        assert svc.axis_map.fwd == (0.0, -1.0, 0.0)
    finally:
        await svc.stop()


@pytest.mark.asyncio
async def test_stop_when_not_started_is_safe(
    sensor: ScriptedSensor, event_bus: EventBus
) -> None:
    """Stop must tolerate being called without a prior successful start()."""
    svc = GyroService(sensor, event_bus, enabled=False)
    await svc.stop()  # should not raise


# --- K8: gesture mapping follows card.remove_pauses ---

@pytest_asyncio.fixture
async def wired_config(tmp_db, event_bus: EventBus):
    """ConfigService with an EventBus wired in so config_changed fires."""
    svc = ConfigService(tmp_db, event_bus)
    await svc.start()
    yield svc


@pytest.mark.asyncio
async def test_gyro_starts_in_volume_mode_by_default(
    sensor: ScriptedSensor, event_bus: EventBus, wired_config: ConfigService
) -> None:
    """Default card.remove_pauses=False → tilts route to volume control."""
    # ConfigService seeds the default (False) at start()
    assert await wired_config.get("card.remove_pauses") is False
    svc = GyroService(sensor, event_bus, config=wired_config, enabled=True)
    try:
        await svc.start()
        assert svc._keep_playing_mode is True
    finally:
        await svc.stop()


@pytest.mark.asyncio
async def test_config_change_flips_gesture_mode(
    sensor: ScriptedSensor, event_bus: EventBus, wired_config: ConfigService
) -> None:
    """Toggling card.remove_pauses at runtime must re-route tilt gestures."""
    await wired_config.set("card.remove_pauses", True)
    svc = GyroService(sensor, event_bus, config=wired_config, enabled=True)
    try:
        await svc.start()
        assert svc._keep_playing_mode is False  # pause-mode → playback toggles

        # User toggles the setting to "keep playing"
        await wired_config.set("card.remove_pauses", False)
        assert svc._keep_playing_mode is True  # tilts now control volume
    finally:
        await svc.stop()


@pytest.mark.asyncio
async def test_stop_unsubscribes_config_listener(
    sensor: ScriptedSensor, event_bus: EventBus, wired_config: ConfigService
) -> None:
    """W-2: after stop(), config_changed events must not still flip the mode."""
    svc = GyroService(sensor, event_bus, config=wired_config, enabled=True)
    await svc.start()
    assert svc._config_subscribed is True

    await svc.stop()
    assert svc._config_subscribed is False

    # Snapshot, then fire a config change — dead subscription must be silent
    mode_before = svc._keep_playing_mode
    await wired_config.set("card.remove_pauses", not mode_before)
    assert svc._keep_playing_mode == mode_before


def test_gesture_maps_cover_all_gestures() -> None:
    """Both maps must agree on LEFT/RIGHT/SHAKE and diverge only on FORWARD/BACK."""
    from core.hardware.gyro import Gesture
    from core.services.gyro_service import GESTURE_ACTIONS, GESTURE_ACTIONS_KEEP_PLAYING

    assert set(GESTURE_ACTIONS) == set(GESTURE_ACTIONS_KEEP_PLAYING)
    for g in (Gesture.TILT_LEFT, Gesture.TILT_RIGHT, Gesture.SHAKE):
        assert GESTURE_ACTIONS[g] == GESTURE_ACTIONS_KEEP_PLAYING[g]
    # These are the K8-divergent ones
    assert GESTURE_ACTIONS[Gesture.TILT_FORWARD] == "play_pause"
    assert GESTURE_ACTIONS_KEEP_PLAYING[Gesture.TILT_FORWARD] == "volume_up"
    assert GESTURE_ACTIONS[Gesture.TILT_BACK] == "stop"
    assert GESTURE_ACTIONS_KEEP_PLAYING[Gesture.TILT_BACK] == "volume_down"


# --- M-10: an aborted calibration must not kill gestures permanently ---

@pytest.mark.asyncio
async def test_abandoned_calibration_resumes_gesture_detection(
    sensor: ScriptedSensor, event_bus: EventBus, monkeypatch
) -> None:
    """A client that vanishes mid-calibration must not pause gestures forever.

    Before the watchdog this left ``_calibrating`` cleared for good: no save,
    no cancel, no gestures until the box was restarted.
    """
    import core.services.gyro_service as gyro_mod

    monkeypatch.setattr(gyro_mod, "CALIBRATION_SESSION_TIMEOUT", 0.2)

    svc = GyroService(sensor, event_bus, enabled=True)
    await svc.start()
    try:
        seen: list[AccelData] = []
        real_detect = svc._detector.detect

        def spy(accel: AccelData):
            seen.append(accel)
            return real_detect(accel)

        monkeypatch.setattr(svc._detector, "detect", spy)

        await svc.calibrate_start()
        assert svc._calibrating.is_set() is False

        # Gesture detection is paused while calibrating.
        seen.clear()
        await asyncio.sleep(0.1)
        assert seen == []

        # Client is gone — nobody calls save or cancel.
        await asyncio.sleep(0.3)
        assert svc._calibrating.is_set() is True
        assert svc._collecting is None
        assert svc._cal_watchdog is None

        # ... and the poll loop feeds the detector again.
        seen.clear()
        await asyncio.sleep(0.1)
        assert seen, "gesture detection did not resume after the aborted calibration"
    finally:
        await svc.stop()


@pytest.mark.asyncio
async def test_calibration_step_rearms_watchdog(
    sensor: ScriptedSensor, event_bus: EventBus, monkeypatch
) -> None:
    """Each wizard step restarts the clock, so a slow user is not cut off."""
    import core.services.gyro_service as gyro_mod

    monkeypatch.setattr(gyro_mod, "CALIBRATION_SESSION_TIMEOUT", 0.3)

    svc = GyroService(sensor, event_bus, enabled=False)
    await svc.calibrate_start()
    first = svc._cal_watchdog

    async def _finish():
        await asyncio.sleep(0.05)
        svc._collect_done.set()

    asyncio.create_task(_finish())
    with pytest.raises(RuntimeError, match="Too few rest"):
        await svc.calibrate_collect_rest()

    assert svc._cal_watchdog is not None
    assert svc._cal_watchdog is not first  # re-armed
    assert first.cancelled() or first.done()
    # Still paused — the user may retry this step.
    assert svc._calibrating.is_set() is False
    await svc.calibrate_cancel()
    assert svc._cal_watchdog is None
    assert svc._calibrating.is_set() is True


@pytest.mark.asyncio
async def test_stop_during_calibration_cancels_watchdog(
    sensor: ScriptedSensor, event_bus: EventBus
) -> None:
    """stop() must leave no watchdog task behind on a dead service."""
    svc = GyroService(sensor, event_bus, enabled=True)
    await svc.start()
    await svc.calibrate_start()
    watchdog = svc._cal_watchdog
    assert watchdog is not None

    await svc.stop()
    assert svc._cal_watchdog is None
    assert watchdog.cancelled() or watchdog.done()
    assert svc._poll_task is not None and svc._poll_task.done()


# --- Settings must apply without a restart ---

@pytest.mark.asyncio
async def test_enabling_at_runtime_starts_polling(
    sensor: ScriptedSensor, event_bus: EventBus, wired_config: ConfigService
) -> None:
    """A service that booted disabled must start once the toggle is flipped."""
    svc = GyroService(sensor, event_bus, config=wired_config, enabled=False)
    await svc.start()
    try:
        await wired_config.set("gyro.enabled", True)
        assert svc.enabled is True
        assert svc._poll_task is not None and not svc._poll_task.done()

        # Toggling again must not spawn a second poll loop.
        first = svc._poll_task
        await wired_config.set("gyro.enabled", False)
        assert svc.enabled is False
        await wired_config.set("gyro.enabled", True)
        assert svc._poll_task is first
    finally:
        await svc.stop()


@pytest.mark.asyncio
async def test_sensitivity_change_applies_at_runtime(
    sensor: ScriptedSensor, event_bus: EventBus, wired_config: ConfigService
) -> None:
    svc = GyroService(sensor, event_bus, config=wired_config, enabled=True)
    await svc.start()
    try:
        await wired_config.set("gyro.sensitivity", "wild")
        assert svc._detector._roll_trig == 10.0
    finally:
        await svc.stop()


async def _feed(svc: GyroService, target: str, readings: list[AccelData]) -> None:
    """Stand in for the poll loop: deliver samples to the open collection."""
    await asyncio.sleep(0.05)
    getattr(svc, f"_{target}_samples").extend(readings)
    svc._collect_done.set()


@pytest.mark.asyncio
async def test_rest_step_rejects_a_moving_box_at_once(
    sensor: ScriptedSensor, event_bus: EventBus
) -> None:
    """A rest pose far from 1 g fails at the rest step, not after the tilt step."""
    svc = GyroService(sensor, event_bus, enabled=False)
    await svc.calibrate_start()
    task = asyncio.create_task(_feed(svc, "rest", [AccelData(x=0.2, y=0.2, z=0.3)] * 20))
    with pytest.raises(ValueError, match="Rest pose"):
        await svc.calibrate_collect_rest()
    await task
    await svc.calibrate_cancel()


@pytest.mark.asyncio
async def test_tilt_step_rejects_a_pose_equal_to_rest(
    sensor: ScriptedSensor, event_bus: EventBus
) -> None:
    svc = GyroService(sensor, event_bus, enabled=False)
    await svc.calibrate_start()
    flat = [AccelData(x=0.0, y=0.0, z=1.0)] * 20
    task = asyncio.create_task(_feed(svc, "rest", flat))
    await svc.calibrate_collect_rest()
    await task
    task = asyncio.create_task(_feed(svc, "tilt", flat))
    with pytest.raises(ValueError, match="Tilt too small"):
        await svc.calibrate_collect_tilt()
    await task
    await svc.calibrate_cancel()


@pytest.mark.asyncio
async def test_full_calibration_on_a_slanted_mount(
    sensor: ScriptedSensor, event_bus: EventBus
) -> None:
    svc = GyroService(sensor, event_bus, enabled=False)
    await svc.calibrate_start()
    rest = [AccelData(x=-0.54, y=-0.27, z=0.69)] * 20
    tilt = [AccelData(x=-0.2, y=-0.27, z=0.95)] * 20
    for target, readings, step in (("rest", rest, svc.calibrate_collect_rest),
                                   ("tilt", tilt, svc.calibrate_collect_tilt)):
        task = asyncio.create_task(_feed(svc, target, readings))
        await step()
        await task
    result = await svc.calibrate_save()
    assert svc.calibrated is True
    assert set(result["axis_map"]) == {"right", "fwd", "up"}
    mapped = svc.axis_map.remap(rest[0])
    assert mapped.z > 0.9 and abs(mapped.x) < 1e-6 and abs(mapped.y) < 1e-6
