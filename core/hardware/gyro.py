"""Gyroscope hardware abstraction layer for MPU6050.

Based on phonie-gyro logic (https://github.com/t13gazh/phonie-gyro).
Detects gestures: tilt left/right (skip), tilt forward/back (play/stop), shake (shuffle).
"""

import asyncio
import logging
import math
import time
from abc import ABC, abstractmethod
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from enum import StrEnum

logger = logging.getLogger(__name__)


class Gesture(StrEnum):
    TILT_LEFT = "tilt_left"
    TILT_RIGHT = "tilt_right"
    TILT_FORWARD = "tilt_forward"
    TILT_BACK = "tilt_back"
    SHAKE = "shake"


@dataclass
class AccelData:
    """Raw accelerometer data in g-force units."""

    x: float
    y: float
    z: float


Vec = tuple[float, float, float]

_UNIT = {"x": (1.0, 0.0, 0.0), "y": (0.0, 1.0, 0.0), "z": (0.0, 0.0, 1.0)}


@dataclass
class AxisMapping:
    """Rotation from sensor axes to the frame the gesture detector reads.

    ``right`` is the direction the reading moves when the box is tilted to the
    right, ``up`` the direction of gravity at rest, ``fwd`` the direction in
    which a forward tilt reads negative (the detector's convention). Each field
    is a unit vector in sensor coordinates, so the sensor may sit at any angle
    in the case. The default is identity.
    """

    right: Vec = (1.0, 0.0, 0.0)
    fwd: Vec = (0.0, 1.0, 0.0)
    up: Vec = (0.0, 0.0, 1.0)

    def remap(self, raw: AccelData) -> AccelData:
        """Project a sensor reading onto the box axes."""
        v = (raw.x, raw.y, raw.z)
        return AccelData(x=_dot(self.right, v), y=_dot(self.fwd, v), z=_dot(self.up, v))

    def to_dict(self) -> dict:
        return {"right": list(self.right), "fwd": list(self.fwd), "up": list(self.up)}

    @classmethod
    def from_dict(cls, data: dict) -> "AxisMapping":
        if "right" in data:
            return cls(
                right=_unit_vector(data["right"]),
                fwd=_unit_vector(data["fwd"]),
                up=_unit_vector(data["up"]),
            )
        return cls._from_legacy(data)

    @classmethod
    def _from_legacy(cls, data: dict) -> "AxisMapping":
        """Read the axis-aligned format of releases before the rotation model.

        Reproduces the old remap exactly: the third box axis was the unused
        sensor axis with a plus sign.
        """
        tilt_axis = data.get("tilt_axis", "x")
        fwd_axis = data.get("fwd_axis", "y")
        if tilt_axis not in _UNIT or fwd_axis not in _UNIT:
            raise ValueError(f"Invalid axes: {tilt_axis}, {fwd_axis}")
        if tilt_axis == fwd_axis:
            raise ValueError("tilt_axis and fwd_axis must differ")
        third = next(a for a in ("x", "y", "z") if a not in (tilt_axis, fwd_axis))
        tilt_sign = float(data.get("tilt_sign", 1.0))
        fwd_sign = float(data.get("fwd_sign", 1.0))
        return cls(
            right=tuple(c * tilt_sign for c in _UNIT[tilt_axis]),
            fwd=tuple(c * fwd_sign for c in _UNIT[fwd_axis]),
            up=_UNIT[third],
        )


def _unit_vector(raw: object) -> Vec:
    """Validate a stored axis: three finite numbers of length ~1."""
    if not isinstance(raw, (list, tuple)) or len(raw) != 3:
        raise ValueError(f"Axis must have 3 components: {raw!r}")
    v = (float(raw[0]), float(raw[1]), float(raw[2]))
    if not all(math.isfinite(c) for c in v) or abs(math.sqrt(_dot(v, v)) - 1.0) > 0.05:
        raise ValueError(f"Axis is not a unit vector: {raw!r}")
    return v


@dataclass
class AccelBias:
    """Zero-g offset calibration (subtracted from every reading)."""

    x: float = 0.0
    y: float = 0.0
    z: float = 0.0

    def apply(self, raw: AccelData) -> AccelData:
        return AccelData(x=raw.x - self.x, y=raw.y - self.y, z=raw.z - self.z)

    def to_dict(self) -> dict:
        return {"x": self.x, "y": self.y, "z": self.z}

    @classmethod
    def from_dict(cls, data: dict) -> "AccelBias":
        return cls(x=float(data.get("x", 0)), y=float(data.get("y", 0)), z=float(data.get("z", 0)))


# Gravity must read this close to 1 g at rest, otherwise the box was moving.
REST_G_MIN = 0.8
REST_G_MAX = 1.2
# The tilt-right pose must differ from rest by at least this much sideways
# (about 15 degrees); a smaller tilt lets sensor noise pick the "right" axis.
MIN_TILT_G = 0.25


def _mean(samples: list[AccelData]) -> Vec:
    n = len(samples)
    return (
        sum(s.x for s in samples) / n,
        sum(s.y for s in samples) / n,
        sum(s.z for s in samples) / n,
    )


def check_rest_pose(rest: Vec) -> None:
    """Reject a rest measurement that is not a steady 1 g."""
    mag = math.sqrt(_dot(rest, rest))
    if not REST_G_MIN <= mag <= REST_G_MAX:
        raise ValueError(f"Rest pose invalid: {mag:.2f}g (expected ~1.0g)")


def _sideways(rest: Vec, tilt: Vec) -> Vec:
    """Part of the tilt movement that is perpendicular to gravity."""
    up = _norm(rest)
    d = (tilt[0] - rest[0], tilt[1] - rest[1], tilt[2] - rest[2])
    along = _dot(d, up)
    return (d[0] - along * up[0], d[1] - along * up[1], d[2] - along * up[2])


def check_tilt_pose(rest: Vec, tilt: Vec) -> None:
    """Reject a tilt measurement that is too close to the rest pose."""
    side = math.sqrt(_dot(_sideways(rest, tilt), _sideways(rest, tilt)))
    if side < MIN_TILT_G:
        raise ValueError(f"Tilt too small: {side:.2f}g sideways (need {MIN_TILT_G}g)")


def calibrate_from_readings(
    rest_samples: list[AccelData],
    tilt_samples: list[AccelData],
) -> tuple[AxisMapping, AccelBias]:
    """Build the box coordinate system from a rest and a tilt-right pose.

    Works for any mounting angle: "up" is the rest gravity direction, "right"
    is the sideways part of the tilt movement. "Forward" follows from the two
    by one convention: the person calibrating stands in front of the box and
    tilts it to *their* right, and the box front is the side facing them. The
    reading moves to the left while the right edge goes down, so the detector's
    frame is mirrored and forward is up x right. A single pose cannot tell a
    sensor offset from a sloped mount, so the returned bias is always zero.
    """
    rest = _mean(rest_samples)
    tilt = _mean(tilt_samples)
    check_rest_pose(rest)
    check_tilt_pose(rest, tilt)

    up = _norm(rest)
    right = _norm(_sideways(rest, tilt))
    fwd = _cross(up, right)
    mapping = AxisMapping(right=right, fwd=fwd, up=up)
    logger.info(
        "Calibration: up=(%.2f, %.2f, %.2f) right=(%.2f, %.2f, %.2f) "
        "fwd=(%.2f, %.2f, %.2f)",
        *up, *right, *fwd,
    )
    return mapping, AccelBias()


# --- Sensor hardware ---


class GyroSensor(ABC):
    """Abstract base class for gyro/accelerometer sensors."""

    @abstractmethod
    async def start(self) -> None:
        """Initialize the sensor hardware."""

    @abstractmethod
    async def stop(self) -> None:
        """Release hardware resources."""

    @abstractmethod
    async def read_accel(self) -> AccelData:
        """Read current accelerometer values."""


class MockGyroSensor(GyroSensor):
    """Mock gyro sensor for development without hardware."""

    def __init__(self) -> None:
        self._accel = AccelData(x=0.0, y=0.0, z=1.0)

    async def start(self) -> None:
        logger.info("Mock gyro sensor started")

    async def stop(self) -> None:
        logger.info("Mock gyro sensor stopped")

    async def read_accel(self) -> AccelData:
        return self._accel

    def simulate_gesture(self, gesture: Gesture) -> None:
        match gesture:
            case Gesture.TILT_LEFT:
                self._accel = AccelData(x=-0.7, y=0.0, z=0.7)
            case Gesture.TILT_RIGHT:
                self._accel = AccelData(x=0.7, y=0.0, z=0.7)
            case Gesture.TILT_FORWARD:
                self._accel = AccelData(x=0.0, y=0.7, z=0.7)
            case Gesture.TILT_BACK:
                self._accel = AccelData(x=0.0, y=-0.7, z=0.7)
            case Gesture.SHAKE:
                self._accel = AccelData(x=2.5, y=2.5, z=2.5)

    def reset(self) -> None:
        self._accel = AccelData(x=0.0, y=0.0, z=1.0)


class Mpu6050Sensor(GyroSensor):
    """MPU6050 accelerometer/gyroscope via I2C (smbus2).

    Ported from phonie-gyro: ±2g range, DLPF filter, dedicated thread executor.
    """

    _PWR_MGMT_1 = 0x6B
    _SMPLRT_DIV = 0x19
    _CONFIG = 0x1A
    _ACCEL_XOUT_H = 0x3B
    _ACCEL_CONFIG = 0x1C
    _ACCEL_SENS = 16384.0  # ±2g range

    def __init__(self, bus: int = 1, address: int = 0x68) -> None:
        self._bus_num = bus
        self._address = address
        self._bus = None
        # Dedicated single-thread executor to avoid blocking the event loop
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="gyro-i2c")

    async def start(self) -> None:
        try:
            import smbus2
            self._bus = smbus2.SMBus(self._bus_num)
            # Wake up
            self._bus.write_byte_data(self._address, self._PWR_MGMT_1, 0x00)
            # Sample rate divider: 1kHz / (7+1) = 125 Hz internal
            self._bus.write_byte_data(self._address, self._SMPLRT_DIV, 0x07)
            # DLPF: ~94 Hz bandwidth (smooths high-frequency noise)
            self._bus.write_byte_data(self._address, self._CONFIG, 0x02)
            # ±2g range (double resolution vs ±4g)
            self._bus.write_byte_data(self._address, self._ACCEL_CONFIG, 0x00)
            logger.info("MPU6050 started: ±2g, DLPF=94Hz, bus %d addr 0x%02x", self._bus_num, self._address)
        except ImportError:
            raise RuntimeError("smbus2 not available — install with: pip install smbus2")
        except OSError as e:
            raise RuntimeError(f"Could not initialize MPU6050: {e}")

    async def stop(self) -> None:
        if self._bus:
            self._bus.close()
            self._bus = None
        self._executor.shutdown(wait=False)

    async def read_accel(self) -> AccelData:
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(self._executor, self._read_sync)

    def _read_sync(self) -> AccelData:
        assert self._bus is not None
        data = self._bus.read_i2c_block_data(self._address, self._ACCEL_XOUT_H, 6)
        ax = self._to_signed(data[0] << 8 | data[1]) / self._ACCEL_SENS
        ay = self._to_signed(data[2] << 8 | data[3]) / self._ACCEL_SENS
        az = self._to_signed(data[4] << 8 | data[5]) / self._ACCEL_SENS
        return AccelData(x=ax, y=ay, z=az)

    @staticmethod
    def _to_signed(value: int) -> int:
        return value - 65536 if value > 32767 else value


# --- Gesture detection (ported from phonie-gyro) ---

# Sensitivity profiles: (roll_trigger_deg, pitch_trigger_deg, axis_margin_deg, dwell_ms)
SENSITIVITY_PROFILES = {
    "gentle": (18, 20, 10, 400),
    "normal": (14, 16, 8, 300),
    "wild": (10, 12, 6, 200),
}


def _dot(a: tuple, b: tuple) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a: tuple, b: tuple) -> tuple:
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def _norm(v: tuple) -> tuple:
    mag = math.sqrt(v[0] ** 2 + v[1] ** 2 + v[2] ** 2)
    if mag < 1e-9:
        return (0.0, 0.0, 1.0)
    return (v[0] / mag, v[1] / mag, v[2] / mag)


def _angle_between(a: tuple, b: tuple) -> float:
    """Angle in degrees between two unit vectors."""
    return math.degrees(math.acos(max(-1.0, min(1.0, _dot(a, b)))))


def _angle_about_axis(axis: tuple, g0: tuple, g: tuple) -> float:
    """Signed angle between g0 and g, projected onto rotation around axis."""
    c = _cross(g0, g)
    num = _dot(axis, c)
    den = max(-1.0, min(1.0, _dot(g0, g)))
    return math.degrees(math.atan2(num, den))


class GestureDetector:
    """Detects gestures from filtered accelerometer data.

    Ported from phonie-gyro: EMA filter, angle-based detection relative
    to base gravity, dwell timers, neutral-zone re-arm.
    """

    # EMA filter coefficient (0.16 = strong smoothing, matches phonie-gyro)
    ALPHA = 0.16
    # Plausibility: gravity magnitude must be in this range
    G_MIN = 0.7
    G_MAX = 1.3
    # Neutral zone: both angles must be below this (degrees)
    NEUTRAL_DEG = 10.0
    NEUTRAL_DWELL_MS = 700.0
    # A box that is put down differently is still resting: after a gesture the
    # detector also re-arms when the box has been still for the dwell time and
    # sits within the trigger angle of its old rest pose, or after STILL_REARM_MS
    # when it lies within the trigger angle of level (the calibrated "up").
    # Without it a rest pose drifting by more than NEUTRAL_DEG keeps the
    # detector disarmed for good, and only shake works. Never re-arm in a pose
    # that is itself a tilt gesture: holding a tilt and putting the box back
    # would then read as the opposite gesture.
    # Still = every reading within STILL_DEG of the reading that started the
    # window (not of the previous one, or a slow movement would look still).
    STILL_DEG = 2.0
    STILL_REARM_MS = 4000.0
    # Filtered and raw gravity may differ by this much when re-arming, else the
    # filter still lags behind the pose and would give a wrong base.
    FILTER_LAG_DEG = 3.0
    # Debounce between gestures
    DEBOUNCE_MS = 900.0
    # Shake: consecutive implausible readings
    SHAKE_COUNT = 4
    SHAKE_WINDOW = 8

    def __init__(self, sensitivity: str = "normal") -> None:
        profile = SENSITIVITY_PROFILES.get(sensitivity, SENSITIVITY_PROFILES["normal"])
        self._roll_trig = float(profile[0])
        self._pitch_trig = float(profile[1])
        self._axis_margin = float(profile[2])
        self._dwell_ms = float(profile[3])

        # Filtered accelerometer values
        self._fx = 0.0
        self._fy = 0.0
        self._fz = 1.0
        self._initialized = False

        # Base gravity vector (set during re-arm)
        self._base_g: tuple = (0.0, 0.0, 1.0)

        # State machine
        self._armed = False
        self._warmup_until = 0.0  # ms timestamp

        # Dwell timers (ms timestamp when angle first exceeded threshold)
        self._roll_pos_since = 0.0
        self._roll_neg_since = 0.0
        self._pitch_pos_since = 0.0
        self._pitch_neg_since = 0.0

        # Neutral zone timer
        self._neutral_since = 0.0

        # Stillness tracking (unfiltered direction of gravity)
        self._still_ref: tuple | None = None
        self._still_since: float | None = None

        # Debounce
        self._last_action_time = 0.0

        # Shake detection
        self._implausible_count = 0
        self._implausible_window = 0

    def reset_base(self, accel: AccelData | None = None) -> None:
        """Set the base gravity vector (rest position).

        Without a reading the next reading becomes the base. Callers use this
        when the frame changed (calibration, flipped axis) or the box was moved
        around: the old base would sit far from the new rest pose, and the
        detector would then never see the neutral zone again.
        """
        if accel is None:
            self._initialized = False
        if accel:
            self._base_g = _norm((accel.x, accel.y, accel.z))
            self._fx = accel.x
            self._fy = accel.y
            self._fz = accel.z
            self._initialized = True
        self._armed = True
        self._warmup_until = time.monotonic() * 1000 + 2000
        self._neutral_since = 0.0
        self._roll_pos_since = 0.0
        self._roll_neg_since = 0.0
        self._pitch_pos_since = 0.0
        self._pitch_neg_since = 0.0
        self._implausible_count = 0
        self._still_ref = None
        self._still_since = None

    def detect(self, accel: AccelData) -> Gesture | None:
        """Process one accelerometer reading and return a gesture or None."""
        now = time.monotonic() * 1000  # ms

        # Initialize filter on first reading
        if not self._initialized:
            self._fx, self._fy, self._fz = accel.x, accel.y, accel.z
            self._base_g = _norm((accel.x, accel.y, accel.z))
            self._initialized = True
            self._armed = True
            self._warmup_until = now + 2000
            return None

        # EMA low-pass filter
        a = self.ALPHA
        self._fx = a * accel.x + (1 - a) * self._fx
        self._fy = a * accel.y + (1 - a) * self._fy
        self._fz = a * accel.z + (1 - a) * self._fz

        # Shake detection uses RAW magnitude (unfiltered) — the EMA filter
        # dampens peaks so heavily that filtered magnitude never exceeds 1.3g
        raw_mag = math.sqrt(accel.x ** 2 + accel.y ** 2 + accel.z ** 2)
        if raw_mag < self.G_MIN or raw_mag > self.G_MAX:
            # Implausible reading — might be shaking
            self._implausible_window += 1
            self._implausible_count += 1
            if self._implausible_count >= self.SHAKE_COUNT:
                self._implausible_count = 0
                self._implausible_window = 0
                if now - self._last_action_time >= self.DEBOUNCE_MS:
                    self._last_action_time = now
                    self._armed = False
                    return Gesture.SHAKE
            if self._implausible_window > self.SHAKE_WINDOW:
                self._implausible_count = 0
                self._implausible_window = 0
            # Shaking is not rest, and any stillness before it is history.
            self._still_ref = None
            self._still_since = None
            return None

        # Reset shake counter on plausible reading
        if self._implausible_window > 0:
            self._implausible_window += 1
            if self._implausible_window > self.SHAKE_WINDOW:
                self._implausible_count = 0
                self._implausible_window = 0

        # Warmup period — no gestures
        if now < self._warmup_until:
            return None

        # Compute angles relative to base gravity
        g = _norm((self._fx, self._fy, self._fz))
        dr = _angle_about_axis((0, 1, 0), self._base_g, g)  # Roll (left/right)
        dp = _angle_about_axis((1, 0, 0), self._base_g, g)  # Pitch (fwd/back)

        abs_r = abs(dr)
        abs_p = abs(dp)

        # Is the box still? Compare the unfiltered direction of gravity with the
        # reading that started the window; the filter would hide slow movement.
        raw_g = _norm((accel.x, accel.y, accel.z))
        if self._still_ref is None or _angle_between(self._still_ref, raw_g) >= self.STILL_DEG:
            self._still_ref = raw_g
            self._still_since = now
        still_ms = now - (self._still_since if self._still_since is not None else now)

        # --- Re-arm logic: must come to rest ---
        if not self._armed:
            if abs_r < self.NEUTRAL_DEG and abs_p < self.NEUTRAL_DEG:
                if self._neutral_since == 0:
                    self._neutral_since = now
                rearm = now - self._neutral_since >= self.NEUTRAL_DWELL_MS
            else:
                self._neutral_since = 0.0
                rearm = False
            if not rearm and still_ms >= self.NEUTRAL_DWELL_MS:
                # Still, and the filter has caught up with the pose.
                if _angle_between(g, raw_g) < self.FILTER_LAG_DEG:
                    near_base = abs_r < self._roll_trig and abs_p < self._pitch_trig
                    level = (0.0, 0.0, 1.0)
                    near_level = (
                        abs(_angle_about_axis((0, 1, 0), level, g)) < self._roll_trig
                        and abs(_angle_about_axis((1, 0, 0), level, g)) < self._pitch_trig
                    )
                    rearm = near_base or (still_ms >= self.STILL_REARM_MS and near_level)
            if rearm:
                # Re-arm with new base gravity
                self._base_g = _norm((self._fx, self._fy, self._fz))
                self._armed = True
                self._neutral_since = 0.0
                self._roll_pos_since = 0.0
                self._roll_neg_since = 0.0
                self._pitch_pos_since = 0.0
                self._pitch_neg_since = 0.0
            return None

        # Debounce
        if now - self._last_action_time < self.DEBOUNCE_MS:
            return None

        # --- Gesture detection with dwell timer ---
        # Determine dominant axis (must be clearly dominant)
        gesture = None

        if abs_r >= self._roll_trig and (abs_r - abs_p) >= self._axis_margin:
            # Roll dominant
            if dr > 0:
                if self._roll_pos_since == 0:
                    self._roll_pos_since = now
                elif now - self._roll_pos_since >= self._dwell_ms:
                    gesture = Gesture.TILT_RIGHT
            else:
                if self._roll_neg_since == 0:
                    self._roll_neg_since = now
                elif now - self._roll_neg_since >= self._dwell_ms:
                    gesture = Gesture.TILT_LEFT
            # Reset pitch timers
            self._pitch_pos_since = 0.0
            self._pitch_neg_since = 0.0

        elif abs_p >= self._pitch_trig and (abs_p - abs_r) >= self._axis_margin:
            # Pitch dominant
            if dp > 0:
                if self._pitch_pos_since == 0:
                    self._pitch_pos_since = now
                elif now - self._pitch_pos_since >= self._dwell_ms:
                    gesture = Gesture.TILT_FORWARD
            else:
                if self._pitch_neg_since == 0:
                    self._pitch_neg_since = now
                elif now - self._pitch_neg_since >= self._dwell_ms:
                    gesture = Gesture.TILT_BACK
            # Reset roll timers
            self._roll_pos_since = 0.0
            self._roll_neg_since = 0.0

        else:
            # No dominant axis — reset all timers
            self._roll_pos_since = 0.0
            self._roll_neg_since = 0.0
            self._pitch_pos_since = 0.0
            self._pitch_neg_since = 0.0

        if gesture is not None:
            self._last_action_time = now
            self._armed = False  # Must re-arm through neutral zone
            logger.debug("Gesture: %s (roll=%.1f° pitch=%.1f°)", gesture, dr, dp)
            return gesture

        return None


# WHO_AM_I of the MPU6050 and register-compatible chips (6500, 9250, 9255, clones).
_GYRO_IDS = {0x68, 0x70, 0x71, 0x72, 0x73, 0x98}


def find_gyro_address(bus) -> int | None:
    """Return the I2C address of the gyro (0x68, or 0x69 with AD0 high).

    Checks the chip identity: battery boards put a clock at 0x68 which answers
    reads but must never be treated (and written to) as a gyro.
    """
    for address in (0x69, 0x68):
        try:
            chip_id = bus.read_byte_data(address, 0x75)
        except OSError:
            continue
        if chip_id in _GYRO_IDS:
            return address
        logger.info("Ignoring chip at 0x%02x: unknown gyro id 0x%02x", address, chip_id)
    return None


def detect_gyro(hardware_mode: str = "auto") -> GyroSensor:
    """Detect and return the appropriate gyro sensor."""
    if hardware_mode == "mock":
        return MockGyroSensor()

    if hardware_mode in ("auto", "pi"):
        try:
            import smbus2  # noqa: F401
            from pathlib import Path
            if Path("/dev/i2c-1").exists():
                with smbus2.SMBus(1) as bus:
                    address = find_gyro_address(bus)
                if address is not None:
                    logger.info("Auto-detected MPU6050 gyro sensor at 0x%02x", address)
                    return Mpu6050Sensor(address=address)
        except ImportError:
            pass

    logger.info("No gyro sensor detected, using mock")
    return MockGyroSensor()
