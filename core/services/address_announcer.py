"""Speak the box's address after the setup has moved it to the home WiFi.

The phone that ran the setup was connected to the box's own network, which is
gone by then. The speaker is the one channel that still reaches the parent.
The voice clips in assets/voice/ are pre-recorded, see the README there.
"""

import asyncio
import io
import logging
import wave
from array import array
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from core.services.wifi_service import WifiService

logger = logging.getLogger(__name__)

VOICE_DIR = Path(__file__).resolve().parent.parent.parent / "assets" / "voice"
# Time for the parent to pick up a pen and to hear it more than once.
REPEATS = 4
PAUSE_SECONDS = 10.0
# aplay has no volume control, so the level is applied to the samples.
LOUDNESS = 0.35
PLAY_TIMEOUT = 60
# Some routers take a while to hand out an address after a reboot.
ADDRESS_TRIES = 90
ADDRESS_WAIT_SECONDS = 2.0

# Set by the WebSocket endpoint: a phone reached the box, so the parent has
# the address and the speaker can stop talking.
listener_connected = asyncio.Event()

# Stops the music: it holds the sound card and aplay would fail.
Pause = Callable[[], Awaitable[None]] | None


def address_clips(ip: str) -> list[str]:
    """Clip names for an IPv4 address, digit by digit: easier to type."""
    clips = ["intro"]
    for index, part in enumerate(ip.split(".")):
        if index:
            clips.append("dot")
        clips.extend(part)
    clips.append("outro")
    return clips


def build_wav(clips: list[str]) -> bytes:
    """Join the clips into one WAV, with a short gap between them."""
    frames = array("h")
    rate = 0
    for name in clips:
        with wave.open(str(VOICE_DIR / f"{name}.wav"), "rb") as clip:
            rate = clip.getframerate()
            frames.extend(array("h", clip.readframes(clip.getnframes())))
        frames.extend(array("h", bytes(int(rate * 0.15) * 2)))
    scaled = array("h", (int(sample * LOUDNESS) for sample in frames))
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(rate)
        wav.writeframes(scaled.tobytes())
    return buffer.getvalue()


async def _play(data: bytes, pause: Pause = None) -> bool:
    if pause is not None:
        try:
            await pause()
        except Exception as e:  # speaking matters more than a clean pause
            logger.warning("Could not pause the music: %s", e)
    proc = None
    try:
        proc = await asyncio.create_subprocess_exec(
            "aplay", "-q", "-",
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.PIPE,
        )
        _, stderr = await asyncio.wait_for(proc.communicate(data), PLAY_TIMEOUT)
    except asyncio.CancelledError:
        if proc is not None and proc.returncode is None:
            proc.kill()
            await proc.wait()
        raise
    except (OSError, TimeoutError) as e:
        if proc is not None and proc.returncode is None:
            proc.kill()
            await proc.wait()
        logger.warning("Announcement failed: %s", e)
        return False
    if proc.returncode != 0:
        logger.warning("Announcement failed: %s", stderr.decode(errors="replace").strip())
        return False
    return True


async def announce_address(ip: str, pause: Pause = None) -> bool:
    """Read the address aloud several times, until a phone connects.

    False if none of them played and nobody connected.
    """
    data = await asyncio.to_thread(build_wav, address_clips(ip))
    logger.info("Announcing the address %s", ip)
    listener_connected.clear()
    played = 0
    for attempt in range(REPEATS):
        if attempt:
            try:
                await asyncio.wait_for(listener_connected.wait(), PAUSE_SECONDS)
            except TimeoutError:
                pass
        if listener_connected.is_set():
            break
        speaking = asyncio.ensure_future(_play(data, pause))
        heard = asyncio.ensure_future(listener_connected.wait())
        try:
            await asyncio.wait({speaking, heard}, return_when=asyncio.FIRST_COMPLETED)
        finally:
            heard.cancel()
            if not speaking.done():
                speaking.cancel()
                await asyncio.gather(speaking, return_exceptions=True)
        if speaking.done() and not speaking.cancelled():
            played += speaking.result()
    if listener_connected.is_set():
        logger.info("A phone connected, the announcement stops")
        return True
    if not played:
        logger.error("The address could not be played at all")
    return played > 0


async def announce_when_connected(
    wifi: "WifiService", ip: str | None = None, pause: Pause = None
) -> bool:
    """Announce the address, waiting for one first if none is known yet."""
    for _ in range(ADDRESS_TRIES):
        if ip and ip != "192.168.4.1":
            return await announce_address(ip, pause)
        await asyncio.sleep(ADDRESS_WAIT_SECONDS)
        ip = (await wifi.status()).ip_address
    logger.warning("No home network address, nothing to announce")
    return False


async def announce_failure(pause: Pause = None) -> None:
    """Tell the parent that the switch failed and the setup network is back."""
    await _play(await asyncio.to_thread(build_wav, ["failed"]), pause)
