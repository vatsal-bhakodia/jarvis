"""Decides, locally and for free, whether speech is meant for Jarvis."""

import re
import time
from typing import Iterable, Optional

WAKE, OPEN = "wake", "open"
NAMES = ("jarvis", "jarvish", "jervis")


class AddressFilter:
    """wake mode: needs the name, except briefly after Jarvis has answered.
    open mode: everything heard is treated as a command (the old behaviour)."""

    def __init__(self, names: Iterable[str] = NAMES, clock=time.monotonic):
        name = "|".join(map(re.escape, names))
        self.leading = re.compile(rf"^(?:(?:hey|ok|okay|hello|hi|yo)[ ,]+)?(?:{name})\b[ ,.!?]*", re.I)
        self.trailing = re.compile(rf"[ ,]+(?:{name})[ .!?]*$", re.I)
        self.clock = clock
        self._until = 0.0

    def open_window(self, seconds: float) -> None:
        self._until = self.clock() + seconds

    def close_window(self) -> None:
        self._until = 0.0

    @property
    def window_open(self) -> bool:
        return self.clock() < self._until

    def strip_name(self, text: str) -> Optional[str]:
        """The request without the name, or None if Jarvis wasn't addressed.
        A name in the middle of a sentence ('I told jarvis to...') doesn't count."""
        text = text.strip()
        if match := self.leading.match(text):
            return text[match.end():].strip()
        if match := self.trailing.search(text):
            return text[:match.start()].strip()
        return None
