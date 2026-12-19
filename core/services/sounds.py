"""The short tones the box answers with, and the one way they are played.

Three of them are the box's own small language: it acknowledges a figure it
knows, declines one it does not, and says once at the start that it is ready.
The low-battery warning (BatteryService) is built here too — it was the first
tone and the template for the rest.

Two things decide how a tone is built, and both were learned on real hardware:

* ``aplay`` has no volume control, so the loudness is encoded in the samples
  and follows the player volume.
* An I2S amplifier clicks audibly at the start and end of every sample, so
  each note is faded in and out over 10 ms.

They are played through ALSA's default device, like the battery warning that
has been running on a box since 0.5.0, never through MPD: MPD plays one thing
at a time, so a tone through MPD would interrupt the story it is commenting
on. Mixing a tone over running music needs the dmix device that
``system/audio-keepalive.sh`` sets up. Where no mixer is configured — a box on
the 3.5 mm jack — a tone during playback is refused by ALSA with "Device or
resource busy"; it is then skipped, never queued (see play_tone).
"""

import asyncio
import io
import math
import struct
import wave

RATE = 22050
FADE_SECONDS = 0.01  # 10 ms ramp against the click of an I2S amplifier
GAP_SECONDS = 0.08


def build_tone(
    volume: int,
    notes: tuple[tuple[int, float], ...],
    *,
    level: float = 0.5,
    gap: float = GAP_SECONDS,
) -> bytes:
    """A sequence of (frequency in Hz, seconds) notes as a mono WAV.

    ``volume`` is the player volume (0-100); below 20 the tone stays at the
    level of 20, so it is still audible when someone turned the music down.
    ``level`` is how loud this tone is relative to that — a tone that comments
    on music should not shout over it.
    """
    amplitude = level * max(20, min(volume, 100)) / 100 * 32767
    fade = int(RATE * FADE_SECONDS)
    frames = bytearray()
    for frequency, seconds in notes:
        count = int(RATE * seconds)
        for i in range(count):
            envelope = min(1.0, i / fade, (count - i) / fade)
            sample = amplitude * envelope * math.sin(2 * math.pi * frequency * i / RATE)
            frames += struct.pack("<h", int(sample))
        frames += bytes(int(RATE * gap) * 2)
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(RATE)
        wav.writeframes(bytes(frames))
    return buffer.getvalue()


def warning_tone(volume: int) -> bytes:
    """Two short falling beeps: the battery is low."""
    return build_tone(volume, ((660, 0.18), (440, 0.18)))


def ack_tone(volume: int) -> bytes:
    """Two short rising notes: this figure is known, here it comes.

    Deliberately quieter and shorter than the others — it plays on top of the
    music that is starting, several times an afternoon.
    """
    return build_tone(volume, ((880, 0.06), (1175, 0.08)), level=0.3, gap=0.0)


def reject_tone(volume: int) -> bytes:
    """One low note: this figure means nothing to the box.

    Until 0.6.0 an unknown figure did nothing at all, which looked like a box
    that had stopped working. It says no instead of staying silent (PO
    2026-12-16); low and single, so it reads as "not that one", not as a
    telling-off.
    """
    return build_tone(volume, ((196, 0.28),), level=0.35, gap=0.0)


def ready_tone(volume: int) -> bytes:
    """Three rising notes: the box is ready.

    Marks the start of the Tonado service, not the start of the box: the
    first 15 to 40 seconds after switching on stay silent, and nothing here
    can change that.
    """
    return build_tone(volume, ((523, 0.1), (659, 0.1), (784, 0.14)), level=0.4, gap=0.0)


async def play_tone(wav: bytes, timeout: float = 5.0) -> str | None:
    """Play one WAV through ALSA. Returns None, or the reason it did not play.

    A tone is a comment, never a job: if the card is busy or aplay is missing,
    the box stays quiet and says why in the log. It is never retried — a
    beep that arrives seconds late is worse than no beep.
    """
    proc = None
    try:
        proc = await asyncio.create_subprocess_exec(
            "aplay", "-q", "-",
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.PIPE,
        )
        _, stderr = await asyncio.wait_for(proc.communicate(wav), timeout=timeout)
    except (OSError, TimeoutError) as e:
        # wait_for cancels the coroutine, not the process behind it.
        if proc is not None and proc.returncode is None:
            proc.kill()
            await proc.wait()
        return str(e) or type(e).__name__
    if proc.returncode != 0:
        return stderr.decode(errors="replace").strip() or f"aplay exited {proc.returncode}"
    return None
