"""Tests for PlayerService using MockMPDClient."""

import asyncio
import logging

import pytest
import pytest_asyncio

from core.services import player_service
from core.services.event_bus import EventBus
from core.services.player_service import PlaybackState, PlayerService, RepeatMode
from tests.mock_mpd import MockMPDClient


@pytest_asyncio.fixture
async def player(event_bus: EventBus):
    """Create a PlayerService with a mock MPD client."""
    svc = PlayerService(event_bus=event_bus)
    svc._client = MockMPDClient()
    await svc.start()
    yield svc
    await svc.stop()


# --- Connection ---


@pytest.mark.asyncio
async def test_start_connects(player: PlayerService):
    assert player._connected is True
    assert player.health()["status"] == "connected"


@pytest.mark.asyncio
async def test_health_disconnected(event_bus: EventBus):
    svc = PlayerService(event_bus=event_bus)
    assert svc.health()["status"] == "disconnected"


# --- Playback control ---


@pytest.mark.asyncio
async def test_play_folder(player: PlayerService, event_bus: EventBus):
    events: list[dict] = []

    async def collect(state, **_):
        events.append(state)

    event_bus.subscribe("player_state_changed", collect)

    await player.play_folder("Music/Album1")

    assert player.state.state == PlaybackState.PLAYING
    assert player.state.current_uri == "Music/Album1"
    assert len(player.state.playlist) == 1
    assert len(events) > 0


@pytest.mark.asyncio
async def test_play_urls(player: PlayerService):
    urls = ["http://radio.example.com/stream1", "http://radio.example.com/stream2"]
    await player.play_urls(urls, start_index=0)

    assert player.state.state == PlaybackState.PLAYING
    assert player.state.current_uri == urls[0]
    assert len(player.state.playlist) == 2


@pytest.mark.asyncio
async def test_play_urls_start_index(player: PlayerService):
    urls = ["http://a.mp3", "http://b.mp3", "http://c.mp3"]
    await player.play_urls(urls, start_index=1)

    assert player.state.current_uri == urls[1]
    # Playlist: b.mp3 (playing) + c.mp3 (queued)
    assert len(player.state.playlist) == 2


@pytest.mark.asyncio
async def test_play_url_stream(player: PlayerService):
    await player.play_url("http://stream.example.com/live")
    assert player.state.state == PlaybackState.PLAYING
    assert player.state.current_uri == "http://stream.example.com/live"


@pytest.mark.asyncio
async def test_pause_resume(player: PlayerService):
    await player.play_folder("Music/Test")
    assert player.state.state == PlaybackState.PLAYING

    await player.pause()
    assert player.state.state == PlaybackState.PAUSED

    await player.play()
    assert player.state.state == PlaybackState.PLAYING


@pytest.mark.asyncio
async def test_toggle(player: PlayerService):
    await player.play_folder("Music/Test")
    await player.toggle()
    assert player.state.state == PlaybackState.PAUSED
    await player.toggle()
    assert player.state.state == PlaybackState.PLAYING


@pytest.mark.asyncio
async def test_stop_playback(player: PlayerService):
    await player.play_folder("Music/Test")
    await player.stop_playback()
    assert player.state.state == PlaybackState.STOPPED


# --- Navigation ---


@pytest.mark.asyncio
async def test_next_previous(player: PlayerService):
    urls = ["http://a.mp3", "http://b.mp3", "http://c.mp3"]
    await player.play_urls(urls)

    await player.next_track()
    assert player.state.playlist_position == 1

    await player.previous_track()
    assert player.state.playlist_position == 0


@pytest.mark.asyncio
async def test_next_at_end_no_crash(player: PlayerService):
    await player.play_url("http://single.mp3")
    # Should not crash, just log
    await player.next_track()


# --- Volume ---


@pytest.mark.asyncio
async def test_set_volume(player: PlayerService):
    await player.set_volume(75)
    assert player.state.volume == 75


@pytest.mark.asyncio
async def test_volume_clamped(player: PlayerService):
    await player.set_volume(150)
    assert player.state.volume == 100
    await player.set_volume(-10)
    assert player.state.volume == 0


@pytest.mark.asyncio
async def test_adjust_volume(player: PlayerService):
    await player.set_volume(50)
    await player.adjust_volume(10)
    assert player.state.volume == 60
    await player.adjust_volume(-20)
    assert player.state.volume == 40


# --- Seek ---


@pytest.mark.asyncio
async def test_seek(player: PlayerService):
    await player.play_folder("Music/Test")
    await player.seek(42.5)
    assert player.state.elapsed == 42.5


# --- Shuffle / Repeat ---


@pytest.mark.asyncio
async def test_toggle_random(player: PlayerService):
    assert player.state.shuffle is False
    result = await player.toggle_random()
    assert result is True
    assert player.state.shuffle is True
    result = await player.toggle_random()
    assert result is False


@pytest.mark.asyncio
async def test_cycle_repeat(player: PlayerService):
    assert player.state.repeat_mode == RepeatMode.OFF
    mode = await player.cycle_repeat()
    assert mode == RepeatMode.ALL
    mode = await player.cycle_repeat()
    assert mode == RepeatMode.SINGLE
    mode = await player.cycle_repeat()
    assert mode == RepeatMode.OFF


# --- Outputs ---


@pytest.mark.asyncio
async def test_list_outputs(player: PlayerService):
    outputs = await player.list_outputs()
    assert len(outputs) == 1
    assert outputs[0]["name"] == "Default"
    assert outputs[0]["enabled"] is True


@pytest.mark.asyncio
async def test_toggle_output(player: PlayerService):
    await player.toggle_output(0, False)
    outputs = await player.list_outputs()
    assert outputs[0]["enabled"] is False

    await player.toggle_output(0, True)
    outputs = await player.list_outputs()
    assert outputs[0]["enabled"] is True


# --- State serialization ---


@pytest.mark.asyncio
async def test_state_to_dict(player: PlayerService):
    await player.play_url("http://stream.example.com/live")
    d = player.state.to_dict()
    assert d["state"] == "playing"
    assert "is_stream" in d
    assert "loading" in d
    assert "shuffle" in d
    assert d["playlist_length"] == 1


# --- Disconnected graceful degradation ---


@pytest.mark.asyncio
async def test_operations_when_disconnected(event_bus: EventBus):
    svc = PlayerService(event_bus=event_bus)
    # All operations should be no-ops, not crash
    await svc.play_folder("test")
    await svc.play_url("http://test")
    await svc.play()
    await svc.pause()
    await svc.stop_playback()
    await svc.next_track()
    await svc.set_volume(50)
    await svc.seek(10)
    result = await svc.toggle_random()
    assert result is False
    elapsed = await svc.get_elapsed()
    assert elapsed == 0.0
    outputs = await svc.list_outputs()
    assert outputs == []


# --- Empty queue (M-9) ---


@pytest.mark.asyncio
async def test_play_urls_empty_list_is_noop(player: PlayerService):
    """An empty queue must not raise IndexError (used to surface as HTTP 500)."""
    await player.play_urls([])
    assert player.state.state == PlaybackState.STOPPED
    assert player.state.playlist == []


@pytest.mark.asyncio
async def test_play_urls_clamps_out_of_range_index(player: PlayerService):
    await player.play_urls(["http://a.mp3", "http://b.mp3"], start_index=99)
    assert player.state.current_uri == "http://b.mp3"


# --- Reconnect after MPD restart (M-2) ---


class FlakyMPDClient(MockMPDClient):
    """MockMPDClient whose connection can drop and whose connect can fail.

    ``fail_on`` holds 1-based connect attempt numbers that raise;
    ``drops`` is how often ``idle()`` raises a lost connection.
    """

    def __init__(self, fail_on: set[int] | None = None, drops: int = 0) -> None:
        super().__init__()
        self.fail_on = fail_on or set()
        self.connect_calls = 0
        self.connect_times: list[float] = []
        self._drops = drops

    async def connect(self, host: str, port: int) -> None:
        self.connect_calls += 1
        self.connect_times.append(asyncio.get_running_loop().time())
        if self.connect_calls in self.fail_on:
            raise ConnectionRefusedError("MPD not running")
        await super().connect(host, port)

    async def idle(self, subsystems: list[str] | None = None):
        if self._drops > 0:
            self._drops -= 1
            raise ConnectionError("Connection lost while idling")
        await asyncio.sleep(3600)
        yield ["player"]


@pytest.fixture
def fast_backoff(monkeypatch):
    """Shrink the reconnect backoff.

    50 ms, not 1 ms: Windows' timer granularity is ~16 ms, so smaller delays
    are indistinguishable from each other when measuring the growth.
    """
    monkeypatch.setattr(player_service, "_RECONNECT_DELAY_START", 0.05, raising=False)
    monkeypatch.setattr(player_service, "_RECONNECT_DELAY_MAX", 1.0, raising=False)


@pytest.mark.asyncio
async def test_reconnects_after_mpd_restart(event_bus: EventBus, fast_backoff):
    # Connect 1 succeeds (start), idle drops, connects 2+3 fail, 4 succeeds.
    client = FlakyMPDClient(fail_on={2, 3}, drops=1)
    svc = PlayerService(event_bus=event_bus)
    svc._client = client
    await svc.start()
    assert svc._connected is True

    reconnected = False
    for _ in range(100):
        await asyncio.sleep(0.01)
        if client.connect_calls >= 4 and svc._connected:
            reconnected = True
            break
    await svc.stop()
    assert reconnected, f"no reconnect after {client.connect_calls} attempts"


@pytest.mark.asyncio
async def test_reconnect_backs_off_instead_of_logging_every_second(
    event_bus: EventBus, fast_backoff, caplog
):
    """One log line per outage, and growing delays between retries."""
    client = FlakyMPDClient(fail_on=set(range(2, 100)), drops=1)
    svc = PlayerService(event_bus=event_bus)
    svc._client = client
    caplog.set_level(logging.WARNING, logger="core.services.player_service")
    await svc.start()
    await asyncio.sleep(0.7)
    await svc.stop()

    loud = [r for r in caplog.records if r.levelno >= logging.WARNING]
    assert len(loud) == 1, f"expected one outage log line, got {[r.message for r in loud]}"
    assert svc._connected is False

    # Retry gaps must grow (exponential), not stay at a fixed interval.
    gaps = [b - a for a, b in zip(client.connect_times[1:], client.connect_times[2:])]
    assert len(gaps) >= 2, f"too few retries to judge backoff: {client.connect_times}"
    assert gaps[-1] > gaps[0] * 2, f"backoff not growing: {gaps}"


@pytest.mark.asyncio
async def test_startup_volume_applied_when_mpd_connects_late(event_bus: EventBus, fast_backoff):
    """MPD not reachable at boot: the power-on volume must still arrive, once."""
    client = FlakyMPDClient(fail_on={1}, drops=0)
    svc = PlayerService(event_bus=event_bus)
    svc._client = client
    await svc.start()
    assert svc._connected is False
    await svc.set_startup_volume(19)
    for _ in range(100):
        await asyncio.sleep(0.02)
        if svc._connected and svc.state.volume == 19:
            break
    assert svc.state.volume == 19
    assert svc._pending_startup_volume is None
    await svc.stop()


@pytest.mark.asyncio
async def test_startup_volume_not_reapplied_after_later_reconnect(event_bus: EventBus, fast_backoff):
    """A user's volume must survive an MPD restart: the startup value is one-shot."""
    client = FlakyMPDClient(drops=1)
    svc = PlayerService(event_bus=event_bus)
    svc._client = client
    await svc.start()
    await svc.set_startup_volume(19)
    await svc.set_volume(40)
    for _ in range(100):
        await asyncio.sleep(0.02)
        if client.connect_calls >= 2 and svc._connected:
            break
    assert svc.state.volume == 40
    await svc.stop()


@pytest.mark.asyncio
async def test_volume_limit_is_never_exceeded_even_briefly(player: PlayerService):
    """The cap is applied BEFORE MPD hears the value, not corrected afterwards."""
    sent: list[int] = []
    original = player._client.setvol

    async def spy(v):
        sent.append(v)
        return await original(v)

    player._client.setvol = spy
    await player.set_volume_limit(86)
    await player.set_volume(95)
    assert sent == [86]
    assert player.state.volume == 86


@pytest.mark.asyncio
async def test_lowering_the_limit_lowers_a_louder_volume_at_once(player: PlayerService):
    await player.set_volume(95)
    await player.set_volume_limit(60)
    assert player.state.volume == 60


@pytest.mark.asyncio
async def test_mpd_restored_volume_above_limit_is_capped_on_connect(event_bus: EventBus, fast_backoff):
    """MPD can come up with a volume of its own (restored state, default 100)."""
    client = FlakyMPDClient(fail_on={1}, drops=0)
    client._volume = 100
    svc = PlayerService(event_bus=event_bus)
    svc._client = client
    await svc.start()
    await svc.set_volume_limit(86)
    for _ in range(100):
        await asyncio.sleep(0.02)
        if svc._connected and svc.state.volume <= 86:
            break
    assert svc.state.volume == 86
    await svc.stop()


@pytest.mark.asyncio
async def test_volume_limit_is_part_of_the_published_state(player: PlayerService):
    """The app stops its slider at this value, live, over the existing state channel."""
    assert player.state.to_dict()["volume_limit"] == 100
    await player.set_volume_limit(86)
    assert player.state.to_dict()["volume_limit"] == 86
    await player.set_volume_limit(None)
    assert player.state.to_dict()["volume_limit"] == 100
