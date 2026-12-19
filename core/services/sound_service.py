"""The box's own small language: ready, figure known, figure unknown.

Everything else stays in the app on the phone (PO 2026-12-16). A box that
beeps about WiFi, updates or errors teaches a child nothing it can act on; a
box that answers when a figure is put on it teaches exactly one thing.

There is no switch for these (PO 2026-12-18). They are short, they follow the
player volume, and a tone nobody can hear being turned off is one setting more
for a parent to understand.
"""

import asyncio
from collections.abc import Awaitable, Callable

from core.services.base import BaseService
from core.services.event_bus import EventBus
from core.services.player_service import PlayerService
from core.services.sounds import ack_tone, play_tone, ready_tone, reject_tone


class SoundService(BaseService):
    """Plays a tone when the box has something to answer."""

    def __init__(
        self,
        event_bus: EventBus,
        player: PlayerService,
        enabled: bool = True,
        play: Callable[[bytes], Awaitable[str | None]] = play_tone,
    ) -> None:
        super().__init__()
        self._event_bus = event_bus
        self._player = player
        self._enabled = enabled
        self._play = play
        self._subscribed = False
        # Tones in flight. EventBus.publish awaits its handlers, and the card
        # loop awaits publish -- so an aplay that hangs instead of returning
        # "busy" would hold up card detection for the whole timeout. The tone
        # is therefore started, not awaited. The set keeps a reference, which
        # is the only thing between a task and the garbage collector.
        self._tasks: set[asyncio.Task] = set()

    async def start(self) -> None:
        """Subscribe only. The ready tone is announce_ready(), further down.

        The card service begins scanning the moment it starts, so every
        subscriber has to be in place before it — but "the box is ready" is
        only true once the whole boot is through, which is several services
        later.
        """
        if not self._enabled:
            return
        self._event_bus.subscribe("card_scanned", self._on_card_scanned)
        self._event_bus.subscribe("card_unknown", self._on_card_unknown)
        self._subscribed = True

    async def announce_ready(self) -> None:
        """Three rising notes, once, when the box can be used.

        This is the start of the Tonado service, 15 to 40 seconds after
        someone pressed the button — the wait itself stays silent and dark,
        and only the LED can cover it (backlog).
        """
        if self._enabled:
            await self._tone(ready_tone)

    async def stop(self) -> None:
        for task in list(self._tasks):
            task.cancel()
        self._tasks.clear()
        if self._subscribed:
            self._event_bus.unsubscribe("card_scanned", self._on_card_scanned)
            self._event_bus.unsubscribe("card_unknown", self._on_card_unknown)
            self._subscribed = False

    async def _on_card_scanned(self, **_) -> None:
        self._start(ack_tone)

    async def _on_card_unknown(self, for_registration: bool = False, **_) -> None:
        # Silent while the figure wizard is waiting for exactly this scan: the
        # figure is unknown because it is being taught, and a refusal tone
        # there says the opposite of what is happening.
        if not for_registration:
            self._start(reject_tone)

    def _start(self, build: Callable[[int], bytes]) -> None:
        task = asyncio.create_task(self._tone(build))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def _tone(self, build: Callable[[int], bytes]) -> None:
        """A tone never gets in the way of what it comments on.

        Its failure is logged at debug level, not as a warning: on a box with
        no mixer configured ALSA refuses a second stream while music plays
        (see sounds.play_tone), and that would otherwise fill the log with one
        line per figure.
        """
        reason = await self._play(build(self._player.state.volume))
        if reason is not None:
            self.logger.debug("Tone skipped: %s", reason)
