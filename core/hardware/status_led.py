"""Status LED output on GPIO 23 (the LED inside the power button).

`config.txt` already drives the pin high from the firmware (`gpio=23=op,dh`),
so the LED is lit from the moment the Pi has power. Requesting the line here
only takes over that output to let it blink; releasing it hands the pin back,
which switches the LED off.

gpiod is imported lazily, like in `gpio_buttons.py`.
"""

import logging
from abc import ABC, abstractmethod

logger = logging.getLogger(__name__)

STATUS_LED_GPIO = 23


class StatusLedOutput(ABC):
    """One digital output that drives the LED."""

    @abstractmethod
    def open(self) -> None:
        """Claim the pin, LED on. Raises OSError if it is not available."""

    @abstractmethod
    def set(self, on: bool) -> None:
        """Switch the LED on or off."""

    @abstractmethod
    def close(self) -> None:
        """Release the pin (the LED goes dark)."""


class GpiodStatusLed(StatusLedOutput):
    def __init__(self, gpio: int = STATUS_LED_GPIO, chip: str = "/dev/gpiochip0") -> None:
        self._gpio = gpio
        self._chip_path = chip
        self._request = None

    def open(self) -> None:
        import gpiod
        from gpiod.line import Direction, Value

        self._request = gpiod.request_lines(
            self._chip_path,
            consumer="tonado-status-led",
            config={
                self._gpio: gpiod.LineSettings(
                    direction=Direction.OUTPUT, output_value=Value.ACTIVE
                )
            },
        )

    def set(self, on: bool) -> None:
        from gpiod.line import Value

        if self._request:
            self._request.set_value(self._gpio, Value.ACTIVE if on else Value.INACTIVE)

    def close(self) -> None:
        if self._request:
            self._request.release()
            self._request = None


class MockStatusLed(StatusLedOutput):
    """Records what was switched, for development and tests."""

    def __init__(self) -> None:
        self.is_open = False
        self.history: list[bool] = []

    def open(self) -> None:
        self.is_open = True
        self.history.append(True)

    def set(self, on: bool) -> None:
        self.history.append(on)

    def close(self) -> None:
        self.is_open = False
