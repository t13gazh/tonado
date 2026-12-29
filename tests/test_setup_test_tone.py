"""The test tone in the setup wizard says why it did not play.

A box with no mixer configured (no I2S overlay, so no asound.conf from
audio-keepalive.sh) has one sound stream, and MPD holds it while music plays.
``aplay`` then fails with "Device or resource busy" — seen on the Pi 3B+ on
2026-12-11. The second attempt works, because MPD has paused by then, so the
output looked broken to whoever tested it once and moved on.

The tone is deliberately still played with aplay and not through MPD (which
the backlog proposed): MPD plays one thing at a time, so a tone through MPD
would stop the music instead of being heard next to it — and the busy case
would come back as an interrupted story rather than a message.
"""

import asyncio

import pytest
from fastapi import HTTPException

# Imported under another name: pytest would collect a function called
# test_audio as a test of its own and call it without arguments.
from core.routers.setup import test_audio as play_test_tone


class FakeProcess:
    def __init__(self, returncode: int, stderr: bytes) -> None:
        self.returncode = returncode
        self._stderr = stderr

    async def communicate(self, _input: bytes | None = None) -> tuple[bytes, bytes]:
        return b"", self._stderr


@pytest.fixture
def aplay(monkeypatch):
    """Replaces aplay. Returns a setter for what it should report."""
    state = {"returncode": 0, "stderr": b""}

    async def fake_exec(*_args, **kwargs):
        state["env"] = kwargs.get("env")
        return FakeProcess(state["returncode"], state["stderr"])

    monkeypatch.setattr(asyncio, "create_subprocess_exec", fake_exec)
    return state


async def test_a_working_output_reports_success(aplay) -> None:
    assert await play_test_tone() == {"success": True}


async def test_a_busy_sound_card_is_explained(aplay) -> None:
    aplay["returncode"] = 1
    aplay["stderr"] = b"aplay: main:831: audio open error: Device or resource busy"
    with pytest.raises(HTTPException) as exc:
        await play_test_tone()
    # 409, because the frontend passes exactly those through to the parent
    # verbatim (see toApiError in web/src/lib/api.ts).
    assert exc.value.status_code == 409
    assert "spielt gerade" in exc.value.detail
    assert "anhalten" in exc.value.detail


async def test_a_real_failure_stays_a_failure(aplay) -> None:
    """Anything else is not something a parent can act on."""
    aplay["returncode"] = 1
    aplay["stderr"] = b"aplay: main:831: audio open error: No such file or directory"
    with pytest.raises(HTTPException) as exc:
        await play_test_tone()
    assert exc.value.status_code == 500


async def test_the_error_message_never_carries_the_raw_output(aplay) -> None:
    """``aplay``'s own words are for the log, not for a parent."""
    aplay["returncode"] = 1
    aplay["stderr"] = b"aplay: main:831: audio open error: Device or resource busy"
    with pytest.raises(HTTPException) as exc:
        await play_test_tone()
    assert "aplay" not in exc.value.detail


async def test_aplay_is_asked_to_speak_english(aplay) -> None:
    """The busy branch reads aplay's own words. On a box with a German system
    locale it would say "Gerät oder Ressource ist belegt" and the parent would
    get the blanket failure this exists to replace."""
    await play_test_tone()
    assert aplay["env"]["LC_ALL"] == "C"
    # Not a replacement for the environment: aplay needs the one it was
    # started with to find the sound card at all.
    assert "PATH" in aplay["env"]
