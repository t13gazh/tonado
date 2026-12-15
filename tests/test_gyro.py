"""Tests for gyro gesture detection.

The detector uses wall-clock timing (warmup, dwell, debounce). Tests
drive a fake clock so readings cross these thresholds deterministically.
"""

import math
from unittest.mock import patch

import pytest

from core.hardware.gyro import AccelData, Gesture, GestureDetector


class _Clock:
    """Monotonic clock driven manually by tests (in seconds, matching time.monotonic)."""

    def __init__(self) -> None:
        self.t = 0.0  # seconds

    def __call__(self) -> float:
        return self.t

    def advance(self, ms: float) -> None:
        self.t += ms / 1000.0


_FLAT = AccelData(x=0.0, y=0.0, z=1.0)


def _warm_up(detector: GestureDetector, clock: _Clock, step_ms: float = 100.0) -> None:
    """Feed flat readings for 3s so the warmup + base-gravity lock completes."""
    for _ in range(30):
        detector.detect(_FLAT)
        clock.advance(step_ms)


def _drive(
    detector: GestureDetector,
    clock: _Clock,
    accel: AccelData,
    *,
    readings: int = 30,
    step_ms: float = 100.0,
    warm: bool = True,
) -> Gesture | None:
    """Feed the detector with one accel value, advancing the clock between calls.

    Returns the first gesture the detector emits, or None. When ``warm``
    is set the detector first sees 3s of flat readings so it locks onto
    (0, 0, 1) as its neutral gravity.
    """
    if warm:
        _warm_up(detector, clock, step_ms)
    for _ in range(readings):
        result = detector.detect(accel)
        if result is not None:
            return result
        clock.advance(step_ms)
    return None


@pytest.fixture
def clock():
    c = _Clock()
    with patch("core.hardware.gyro.time.monotonic", side_effect=c):
        yield c


def test_no_gesture_when_flat(clock: _Clock) -> None:
    detector = GestureDetector(sensitivity="normal")
    result = _drive(detector, clock, AccelData(x=0.0, y=0.0, z=1.0))
    assert result is None


def test_tilt_left_detected(clock: _Clock) -> None:
    detector = GestureDetector(sensitivity="normal")
    # Roll negative (x = -sin θ) → TILT_LEFT. 50° roll is well past normal trigger.
    result = _drive(detector, clock, AccelData(x=-0.77, y=0.0, z=0.64))
    assert result == Gesture.TILT_LEFT


def test_tilt_right_detected(clock: _Clock) -> None:
    detector = GestureDetector(sensitivity="normal")
    result = _drive(detector, clock, AccelData(x=0.77, y=0.0, z=0.64))
    assert result == Gesture.TILT_RIGHT


def test_tilt_forward_detected(clock: _Clock) -> None:
    detector = GestureDetector(sensitivity="normal")
    # Pitch negative (y = -sin θ) → TILT_FORWARD (head of box down)
    result = _drive(detector, clock, AccelData(x=0.0, y=-0.77, z=0.64))
    assert result == Gesture.TILT_FORWARD


def test_tilt_back_detected(clock: _Clock) -> None:
    detector = GestureDetector(sensitivity="normal")
    # Pitch positive (y = +sin θ) → TILT_BACK
    result = _drive(detector, clock, AccelData(x=0.0, y=0.77, z=0.64))
    assert result == Gesture.TILT_BACK


def test_shake_detected(clock: _Clock) -> None:
    detector = GestureDetector(sensitivity="normal")
    # Magnitude ~3.46g — far above G_MAX. Shake uses raw magnitude so no warmup.
    result = _drive(detector, clock, AccelData(x=2.0, y=2.0, z=2.0))
    assert result == Gesture.SHAKE


def test_cooldown_after_gesture(clock: _Clock) -> None:
    detector = GestureDetector(sensitivity="normal")
    first = _drive(detector, clock, AccelData(x=-0.77, y=0.0, z=0.64))
    assert first == Gesture.TILT_LEFT
    # Same tilt immediately after — detector is in the un-armed state until
    # the box returns to neutral, so no second gesture.
    result = detector.detect(AccelData(x=-0.77, y=0.0, z=0.64))
    assert result is None


def test_gentle_sensitivity_needs_more_tilt(clock: _Clock) -> None:
    detector = GestureDetector(sensitivity="gentle")
    # ~17° tilt — trips "normal" (trigger 14°) but not "gentle" (trigger 18°)
    result = _drive(detector, clock, AccelData(x=-0.3, y=0.0, z=0.954))
    assert result is None


def test_wild_sensitivity_triggers_easily(clock: _Clock) -> None:
    detector = GestureDetector(sensitivity="wild")
    # ~24° tilt — ignored by "normal", but "wild" has a lower trigger.
    result = _drive(detector, clock, AccelData(x=-0.4, y=0.0, z=0.9))
    assert result == Gesture.TILT_LEFT


def _hold(detector: GestureDetector, clock: _Clock, accel: AccelData, ms: float) -> list:
    """Feed one reading every 100 ms for ``ms`` and return the gestures seen."""
    seen = []
    for _ in range(int(ms / 100)):
        got = detector.detect(accel)
        if got is not None:
            seen.append(got)
        clock.advance(100.0)
    return seen


def test_rest_pose_that_drifted_still_rearms(clock: _Clock) -> None:
    """The box comes to rest 11 degrees off its old rest pose: it must re-arm.

    Seen on a real box: a rest pose more than NEUTRAL_DEG from the old base kept
    the detector disarmed for good, so only shake still worked.
    """
    detector = GestureDetector(sensitivity="normal")
    _warm_up(detector, clock)
    assert _hold(detector, clock, AccelData(x=0.77, y=0.0, z=0.64), 1500) == [Gesture.TILT_RIGHT]
    assert _hold(detector, clock, AccelData(x=0.0, y=0.17, z=0.90), 3000) == []
    assert detector._armed is True
    # Armed with the new rest pose: a tilt to the left must be recognised.
    assert Gesture.TILT_LEFT in _hold(detector, clock, AccelData(x=-0.77, y=0.17, z=0.64), 1500)


def test_long_stillness_near_level_rearms_a_far_base(clock: _Clock) -> None:
    """The old base was 30 degrees off level; the box now rests near level."""
    detector = GestureDetector(sensitivity="normal")
    _warm_up(detector, clock)
    detector._base_g = (0.0, 0.5, 0.866)
    detector._armed = False
    rest = AccelData(x=0.0, y=0.17, z=0.90)
    _hold(detector, clock, rest, 3000)
    assert detector._armed is False  # not yet: stillness is shorter than 4 s
    _hold(detector, clock, rest, 2500)
    assert detector._armed is True


def test_held_tilt_never_rearms_and_going_back_is_no_gesture(clock: _Clock) -> None:
    """Hold a steep tilt for ages, then put the box back: nothing may fire."""
    detector = GestureDetector(sensitivity="normal")
    _warm_up(detector, clock)
    tilt = AccelData(x=0.77, y=0.0, z=0.64)
    assert _hold(detector, clock, tilt, 1500) == [Gesture.TILT_RIGHT]
    assert _hold(detector, clock, tilt, 8000) == []
    assert detector._armed is False
    assert _hold(detector, clock, _FLAT, 3000) == []  # the opposite gesture must not fire
    assert detector._armed is True


def test_slow_movement_is_not_mistaken_for_stillness(clock: _Clock) -> None:
    """Each reading moves under 2 degrees, but the box is on its way: not still."""
    detector = GestureDetector(sensitivity="normal")
    _warm_up(detector, clock)
    _hold(detector, clock, AccelData(x=0.77, y=0.0, z=0.64), 1500)
    longest = 0.0
    for i in range(40):  # 0.6 degrees per reading, 24 degrees in all
        deg = 30.0 - 0.6 * i
        rad = math.radians(deg)
        detector.detect(AccelData(x=math.sin(rad), y=0.0, z=math.cos(rad)))
        clock.advance(100.0)
        if detector._still_since is not None:
            longest = max(longest, (clock.t - detector._still_since / 1000.0) * 1000.0)
    # The window restarts every 2 degrees, i.e. about every 3 readings.
    assert longest < 700.0


def test_shake_discards_earlier_stillness(clock: _Clock) -> None:
    detector = GestureDetector(sensitivity="normal")
    _warm_up(detector, clock)
    _hold(detector, clock, AccelData(x=0.77, y=0.0, z=0.64), 1500)  # disarm
    _hold(detector, clock, AccelData(x=0.0, y=0.17, z=0.90), 300)  # becomes still
    assert detector._still_since is not None
    seen = _hold(detector, clock, AccelData(x=2.5, y=2.5, z=2.5), 900)
    assert Gesture.SHAKE in seen
    assert detector._armed is False
    # The stillness from before the shake is gone: it starts over afterwards.
    assert detector._still_since is None


def test_moving_box_never_counts_as_still(clock: _Clock) -> None:
    detector = GestureDetector(sensitivity="normal")
    _warm_up(detector, clock)
    _hold(detector, clock, AccelData(x=0.77, y=0.0, z=0.64), 1500)
    # Wobbling between 11 and 15 degrees: outside the neutral zone, inside the
    # trigger angle, never still for a dwell time, so it must stay disarmed.
    for i in range(80):
        x = 0.26 if i % 2 else 0.20
        detector.detect(AccelData(x=x, y=0.0, z=0.96))
        clock.advance(100.0)
    assert detector._armed is False
