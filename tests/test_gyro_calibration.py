"""Calibration works for any mounting angle of the sensor."""

import itertools
import math

import pytest

from core.hardware.gyro import (
    AccelData,
    AxisMapping,
    calibrate_from_readings,
    check_rest_pose,
    check_tilt_pose,
)


def _rotations() -> list[tuple[tuple[float, ...], ...]]:
    """The 24 axis-aligned mounts: signed permutation matrices with det +1."""
    found = []
    for perm in itertools.permutations(range(3)):
        for signs in itertools.product((1.0, -1.0), repeat=3):
            m = tuple(
                tuple(signs[r] if perm[r] == c else 0.0 for c in range(3)) for r in range(3)
            )
            det = (
                m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1])
                - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0])
                + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0])
            )
            if det > 0:
                found.append(m)
    return found


def _rotation_about_x(deg: float) -> tuple[tuple[float, ...], ...]:
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return ((1.0, 0.0, 0.0), (0.0, c, -s), (0.0, s, c))


def _apply(m, v) -> AccelData:
    return AccelData(*(sum(m[r][c] * v[c] for c in range(3)) for r in range(3)))


def _matmul(a, b):
    return tuple(
        tuple(sum(a[r][k] * b[k][c] for k in range(3)) for c in range(3)) for r in range(3)
    )


# What the box reads in its own frame (x right, y forward, z up).
REST = (0.0, 0.0, 1.0)
TILT_RIGHT = (0.7, 0.0, 0.7)
TILT_FORWARD = (0.0, 0.7, 0.7)


def _samples(m, v, n=30) -> list[AccelData]:
    return [_apply(m, v) for _ in range(n)]


def _assert_close(got: AccelData, want: tuple[float, float, float]) -> None:
    assert (got.x, got.y, got.z) == pytest.approx(want, abs=1e-6)


@pytest.mark.parametrize("mount", _rotations())
def test_every_axis_aligned_mount_is_recovered(mount) -> None:
    assert len(_rotations()) == 24
    mapping, bias = calibrate_from_readings(_samples(mount, REST), _samples(mount, TILT_RIGHT))
    assert (bias.x, bias.y, bias.z) == (0.0, 0.0, 0.0)
    _assert_close(mapping.remap(_apply(mount, REST)), REST)
    _assert_close(mapping.remap(_apply(mount, TILT_RIGHT)), TILT_RIGHT)
    # Forward was never measured: the right-handed system must supply it.
    _assert_close(mapping.remap(_apply(mount, TILT_FORWARD)), TILT_FORWARD)


@pytest.mark.parametrize("angle", [15.0, 30.0, 45.0, 90.0, 135.0])
def test_slanted_mount_is_recovered(angle: float) -> None:
    mount = _matmul(_rotation_about_x(angle), _rotations()[7])
    mapping, _ = calibrate_from_readings(_samples(mount, REST), _samples(mount, TILT_RIGHT))
    _assert_close(mapping.remap(_apply(mount, TILT_FORWARD)), TILT_FORWARD)
    _assert_close(mapping.remap(_apply(mount, (-0.7, 0.0, 0.7))), (-0.7, 0.0, 0.7))


def test_calibrate_tolerates_a_weak_reading_of_gravity() -> None:
    # A box lying 40 degrees off flat reads under 0.8 g on every axis.
    weak = [AccelData(x=-0.54, y=-0.27, z=0.69)] * 20
    tilted = [AccelData(x=-0.2, y=-0.27, z=0.95)] * 20
    mapping, _ = calibrate_from_readings(weak, tilted)
    rest = mapping.remap(weak[0])
    assert rest.z > 0.9 and abs(rest.x) < 1e-6 and abs(rest.y) < 1e-6


def test_rest_pose_must_be_about_one_g() -> None:
    check_rest_pose((0.0, 0.0, 1.0))
    for bad in [(0.0, 0.0, 0.5), (0.9, 0.9, 0.9), (0.0, 0.0, 0.0)]:
        with pytest.raises(ValueError, match="Rest pose"):
            check_rest_pose(bad)


def test_tilt_must_differ_from_rest() -> None:
    rest = (0.0, 0.0, 1.0)
    check_tilt_pose(rest, TILT_RIGHT)
    # 5 degrees sideways is noise, not a tilt.
    with pytest.raises(ValueError, match="Tilt too small"):
        check_tilt_pose(rest, (0.09, 0.0, 0.996))
    with pytest.raises(ValueError, match="Tilt too small"):
        check_tilt_pose(rest, rest)


def test_legacy_axis_map_still_remaps_identically() -> None:
    """Stored calibrations from before the rotation model keep their behaviour."""
    legacy = {"tilt_axis": "y", "tilt_sign": -1.0, "fwd_axis": "z", "fwd_sign": 1.0}
    mapping = AxisMapping.from_dict(legacy)
    got = mapping.remap(AccelData(x=0.3, y=0.5, z=-0.2))
    # Old rule: x = -y, y = z, z = the unused axis (x) with a plus sign.
    _assert_close(got, (-0.5, -0.2, 0.3))


def test_default_legacy_dict_is_identity() -> None:
    mapping = AxisMapping.from_dict(
        {"tilt_axis": "x", "tilt_sign": 1.0, "fwd_axis": "y", "fwd_sign": 1.0}
    )
    assert mapping == AxisMapping()


def test_round_trip_through_dict() -> None:
    mount = _matmul(_rotation_about_x(30.0), _rotations()[5])
    mapping, _ = calibrate_from_readings(_samples(mount, REST), _samples(mount, TILT_RIGHT))
    probe = AccelData(0.1, 0.2, 0.3)
    again = AxisMapping.from_dict(mapping.to_dict()).remap(probe)
    want = mapping.remap(probe)
    assert (again.x, again.y, again.z) == pytest.approx((want.x, want.y, want.z))


@pytest.mark.parametrize(
    "bad",
    [
        {"right": [1, 0], "fwd": [0, 1, 0], "up": [0, 0, 1]},
        {"right": [2, 0, 0], "fwd": [0, 1, 0], "up": [0, 0, 1]},
        {"right": [float("nan"), 0, 0], "fwd": [0, 1, 0], "up": [0, 0, 1]},
        {"tilt_axis": "x", "fwd_axis": "x"},
        {"tilt_axis": "w", "fwd_axis": "y"},
    ],
)
def test_corrupt_stored_mapping_is_rejected(bad: dict) -> None:
    with pytest.raises(ValueError):
        AxisMapping.from_dict(bad)
