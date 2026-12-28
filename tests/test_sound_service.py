"""The three tones the box answers with, and when it stays quiet.

The waveform tests are not decoration: both properties they check were learned
on real hardware. ``aplay`` has no volume control, so a tone that ignores the
player volume is either inaudible or startling; and an I2S amplifier clicks
audibly whenever a sample starts or ends at a non-zero value, which is why
every note is faded in and out. Both are easy to lose in a refactor and
impossible to notice without a box.
"""

import asyncio
import time
import wave
from io import BytesIO

import pytest

from core.services.event_bus import EventBus
from core.services.sound_service import SoundService
from core.services.sounds import (
    ack_tone,
    build_tone,
    ready_tone,
    reject_tone,
    warning_tone,
)

TONES = {
    "ack": ack_tone,
    "reject": reject_tone,
    "ready": ready_tone,
    "warning": warning_tone,
}


def _samples(wav_bytes: bytes) -> list[int]:
    with wave.open(BytesIO(wav_bytes)) as wav:
        assert wav.getnchannels() == 1
        assert wav.getsampwidth() == 2
        frames = wav.readframes(wav.getnframes())
    return [
        int.from_bytes(frames[i : i + 2], "little", signed=True)
        for i in range(0, len(frames), 2)
    ]


@pytest.mark.parametrize("name", sorted(TONES))
def test_every_tone_is_a_playable_wav(name: str) -> None:
    samples = _samples(TONES[name](60))
    assert samples, f"{name} has no audio in it"


@pytest.mark.parametrize("name", sorted(TONES))
def test_every_tone_leaves_headroom_at_full_volume(name: str) -> None:
    """Measured at volume 100, which is the only place it can be measured.

    A tone that uses the full range cracks on an I2S amplifier and drowns the
    story it comments on; half the range is the level the battery warning has
    been running at since 0.5.0.
    """
    peak = max(abs(s) for s in _samples(TONES[name](100)))
    assert peak <= 32767 * 0.5, f"{name} peaks at {peak}"


@pytest.mark.parametrize("name", sorted(TONES))
def test_every_tone_starts_and_ends_silent(name: str) -> None:
    """The 10 ms ramp against the click of an I2S amplifier."""
    samples = _samples(TONES[name](60))
    assert samples[0] == 0
    assert abs(samples[1]) < 1000, "the attack is too steep to be a 10 ms ramp"
    first_note = samples[: int(22050 * 0.05)]
    assert max(abs(s) for s in first_note) > 0, "the ramp swallowed the note"


@pytest.mark.parametrize("name", sorted(TONES))
def test_the_loudness_follows_the_player_volume(name: str) -> None:
    quiet = max(abs(s) for s in _samples(TONES[name](25)))
    loud = max(abs(s) for s in _samples(TONES[name](100)))
    assert loud > quiet * 2


@pytest.mark.parametrize("name", sorted(TONES))
def test_a_muted_box_still_beeps_audibly(name: str) -> None:
    """Volume 0 is not silence here: the warning and the refusal have to
    reach someone who turned the music down. Below 20 every tone stays at the
    level of 20."""
    assert _samples(TONES[name](0)) == _samples(TONES[name](20))
    assert max(abs(s) for s in _samples(TONES[name](0))) > 150


def test_the_refusal_is_lower_than_the_acknowledgement() -> None:
    """PO 2026-12-16: a *deeper* tone for a figure the box does not know.

    Measured as the zero crossings per second, which is the frequency without
    a Fourier transform: the tones are single sine notes.
    """

    def crossings_per_second(wav_bytes: bytes) -> float:
        samples = _samples(wav_bytes)
        loud = [s for s in samples if abs(s) > 100]
        crossings = sum(
            1 for a, b in zip(loud, loud[1:]) if (a < 0) != (b < 0)
        )
        return crossings / (len(loud) / 22050)

    assert crossings_per_second(reject_tone(60)) < crossings_per_second(ack_tone(60))


def test_the_acknowledgement_is_the_shortest_of_them() -> None:
    """It plays several times an afternoon, on top of music that is starting."""
    lengths = {name: len(_samples(tone(60))) for name, tone in TONES.items()}
    assert lengths["ack"] == min(lengths.values())


def test_a_tone_without_notes_is_an_empty_wav() -> None:
    """The builder is shared; an empty note list must not raise."""
    assert _samples(build_tone(60, ())) == []


# --------------------------------------------------------------------------
# The service
# --------------------------------------------------------------------------


class FakePlayer:
    class state:  # noqa: N801 - mirrors PlayerService.state.volume
        volume = 55


@pytest.fixture
def box():
    played: list[bytes] = []

    async def play(wav: bytes) -> str | None:
        played.append(wav)
        return None

    bus = EventBus()
    service = SoundService(bus, FakePlayer(), play=play)
    return {"bus": bus, "service": service, "played": played}


async def _settle() -> None:
    """Let the started tone tasks run. They are deliberately not awaited by
    the handler, so without this a test would look before they played."""
    for _ in range(3):
        await asyncio.sleep(0)


async def test_a_known_figure_is_acknowledged(box) -> None:
    await box["service"].start()
    await box["bus"].publish("card_scanned", card_id="04A1", mapping={})
    await _settle()
    assert box["played"] == [ack_tone(55)]


async def test_an_unknown_figure_is_declined(box) -> None:
    await box["service"].start()
    await box["bus"].publish("card_unknown", card_id="04A1")
    await _settle()
    assert box["played"] == [reject_tone(55)]


async def test_a_figure_being_registered_is_not_declined(box) -> None:
    """A figure in the wizard is unknown because it is being taught. The
    refusal tone there says the opposite of what is happening."""
    await box["service"].start()
    await box["bus"].publish("card_unknown", card_id="04A1", for_registration=True)
    await _settle()
    assert box["played"] == []


async def test_a_hanging_tone_does_not_hold_up_the_card_loop(box) -> None:
    """EventBus.publish awaits its handlers and the card scan loop awaits
    publish, so a tone that blocks would stop the box noticing figures."""

    async def slow(wav: bytes) -> str | None:
        await asyncio.sleep(5)
        return None

    service = SoundService(box["bus"], FakePlayer(), play=slow)
    await service.start()
    started = time.perf_counter()
    await box["bus"].publish("card_scanned", card_id="04A1", mapping={})
    assert time.perf_counter() - started < 0.5
    await service.stop()  # cancels the tone instead of waiting it out


async def test_the_ready_tone_is_not_part_of_starting(box) -> None:
    """Starting only subscribes — the card service scans from its first
    second, so subscribers go in early, while "ready" is only true at the end
    of the boot."""
    await box["service"].start()
    assert box["played"] == []
    await box["service"].announce_ready()
    assert box["played"] == [ready_tone(55)]


async def test_a_stopped_service_stays_quiet(box) -> None:
    """Subscribing in start() needs unsubscribing in stop(), or a restarted
    service answers every figure twice."""
    await box["service"].start()
    await box["service"].stop()
    await box["bus"].publish("card_scanned", card_id="04A1", mapping={})
    await box["bus"].publish("card_unknown", card_id="04A1")
    await _settle()
    assert box["played"] == []


async def test_a_restarted_service_answers_once(box) -> None:
    await box["service"].start()
    await box["service"].stop()
    await box["service"].start()
    await box["bus"].publish("card_scanned", card_id="04A1", mapping={})
    await _settle()
    assert len(box["played"]) == 1


async def test_a_development_machine_makes_no_noise() -> None:
    """hardware_mode=mock: no sound card, and nothing to subscribe to either."""
    played: list[bytes] = []

    async def play(wav: bytes) -> str | None:
        played.append(wav)
        return None

    bus = EventBus()
    service = SoundService(bus, FakePlayer(), enabled=False, play=play)
    await service.start()
    await service.announce_ready()
    await bus.publish("card_scanned", card_id="04A1", mapping={})
    await _settle()
    assert played == []


async def test_a_tone_that_cannot_play_is_not_an_error(box) -> None:
    """A busy sound card is the normal case on a box without a mixer. The
    figure still plays; only the comment on it is missing."""

    async def refuse(wav: bytes) -> str | None:
        return "audio open error: Device or resource busy"

    service = SoundService(box["bus"], FakePlayer(), play=refuse)
    await service.start()
    await box["bus"].publish("card_scanned", card_id="04A1", mapping={})
    await _settle()
    await service.announce_ready()  # must not raise either


# --------------------------------------------------------------------------
# The wiring, which no unit test reaches
# --------------------------------------------------------------------------


def test_the_box_is_wired_to_answer_at_all() -> None:
    """Order, not just presence: the card service scans from its first
    second, so the subscription has to be older than that — and "ready" has to
    be younger than the last service that could still fail the boot.
    """
    main = (
        __import__("pathlib").Path(__file__).resolve().parent.parent / "core" / "main.py"
    ).read_text(encoding="utf-8")
    subscribe_at = main.find("await sound_service.start()")
    scan_at = main.find("card_service.start(),")
    ready_at = main.find("await sound_service.announce_ready()")
    assert subscribe_at != -1, "nothing starts the SoundService"
    assert ready_at != -1, "the box never says it is ready"
    assert subscribe_at < scan_at, (
        "the card service scans before the tones are subscribed — "
        "the first figure of a session gets no answer"
    )
    assert scan_at < ready_at, "the box says it is ready before it is"
    assert '"sound_service",' in main, (
        "the service is never stopped, so its subscriptions outlive it"
    )


def _peak(wav_bytes: bytes) -> int:
    import io
    import struct
    import wave

    with wave.open(io.BytesIO(wav_bytes)) as wav:
        frames = wav.readframes(wav.getnframes())
    return max(abs(s) for (s,) in struct.iter_unpack("<h", frames))


def test_mpd_curve_matches_mpd_for_known_points():
    from core.services.sounds import mpd_software_gain

    assert mpd_software_gain(100) == pytest.approx(1.0)
    assert mpd_software_gain(0) == 0.0
    # (e^(19/25) - 1) / (e^4 - 1)
    assert mpd_software_gain(19) == pytest.approx(0.02123, abs=1e-4)
    assert mpd_software_gain(50) == pytest.approx(0.1192, abs=1e-3)


def test_answer_tones_are_not_louder_than_music_at_the_same_volume():
    """At 19 % the ready tone was ~4x the music (linear scaling); now it follows MPD."""
    from core.services.sounds import mpd_software_gain

    for build, level in ((ready_tone, 0.4), (ack_tone, 0.3), (reject_tone, 0.35)):
        # Mid and high volume: exactly the MPD curve, no floor in play.
        for volume in (50, 80):
            expected = level * mpd_software_gain(volume) * 32767
            assert _peak(build(volume)) == pytest.approx(expected, rel=0.02), (build.__name__, volume)
        # Low volume: still the curve (the level of 20), far below the old linear value.
        old_linear = level * 0.20 * 32767
        assert _peak(build(19)) == pytest.approx(level * mpd_software_gain(20) * 32767, rel=0.02)
        assert _peak(build(19)) < old_linear * 0.15, build.__name__


def test_warning_tone_stays_audible_at_low_volume():
    """The battery warning keeps the proportional loudness on purpose."""
    peak = _peak(warning_tone(19))
    assert peak == pytest.approx(0.5 * 0.2 * 32767, rel=0.02)
