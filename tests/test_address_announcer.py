import io
import wave
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from core.services import address_announcer as announcer


def test_address_is_spelled_digit_by_digit() -> None:
    assert announcer.address_clips("10.0.1.25") == [
        "intro", "1", "0", "dot", "0", "dot", "1", "dot", "2", "5", "outro",
    ]


def test_every_clip_exists_and_joins_into_one_wav() -> None:
    clips = announcer.address_clips("123.45.67.89") + ["0", "failed"]
    with wave.open(io.BytesIO(announcer.build_wav(clips))) as wav:
        assert wav.getnchannels() == 1
        assert wav.getsampwidth() == 2
        assert wav.getnframes() > wav.getframerate() * 5


@pytest.mark.asyncio
async def test_waits_for_an_address_before_speaking(monkeypatch) -> None:
    speak = AsyncMock(return_value=True)
    monkeypatch.setattr(announcer, "announce_address", speak)
    monkeypatch.setattr(announcer, "ADDRESS_WAIT_SECONDS", 0)
    addresses = ["", "192.168.4.1", "10.0.0.7"]
    wifi = SimpleNamespace(
        status=AsyncMock(side_effect=[SimpleNamespace(ip_address=a) for a in addresses])
    )

    assert await announcer.announce_when_connected(wifi) is True
    speak.assert_awaited_once_with("10.0.0.7", None)


@pytest.mark.asyncio
async def test_reports_when_no_address_ever_comes(monkeypatch) -> None:
    speak = AsyncMock()
    monkeypatch.setattr(announcer, "announce_address", speak)
    monkeypatch.setattr(announcer, "ADDRESS_WAIT_SECONDS", 0)
    monkeypatch.setattr(announcer, "ADDRESS_TRIES", 3)
    wifi = SimpleNamespace(status=AsyncMock(return_value=SimpleNamespace(ip_address="")))

    assert await announcer.announce_when_connected(wifi) is False
    speak.assert_not_awaited()


@pytest.mark.asyncio
async def test_music_is_paused_before_every_attempt(monkeypatch) -> None:
    order: list[str] = []

    async def pause() -> None:
        order.append("pause")

    async def spawn(*args, **kwargs):
        order.append("play")
        raise OSError("Device or resource busy")

    monkeypatch.setattr(announcer.asyncio, "create_subprocess_exec", spawn)
    monkeypatch.setattr(announcer, "PAUSE_SECONDS", 0)

    # Nothing was heard, so the caller must not consider the address announced.
    assert await announcer.announce_address("10.0.0.7", pause) is False
    assert order == ["pause", "play"] * announcer.REPEATS
