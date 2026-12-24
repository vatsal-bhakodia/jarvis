"""Alarm clock running on its own thread."""

import datetime as dt
import threading
from typing import Optional

from .sound_manager import SoundManager


class AlarmClock:
    MAX_RING = dt.timedelta(minutes=5)

    def __init__(self, sounds: SoundManager):
        self.sounds = sounds
        self.target: Optional[dt.datetime] = None
        self._cancel = threading.Event()

    def set(self, target: dt.datetime) -> None:
        self.cancel()
        self._cancel = threading.Event()  # each alarm owns its event
        self.target = target
        threading.Thread(target=self._run, args=(target, self._cancel), daemon=True).start()

    @property
    def ringing(self) -> bool:
        return self.target is not None and dt.datetime.now() >= self.target

    def cancel(self) -> bool:
        active = self.target is not None
        self._cancel.set()
        self.target = None
        return active

    def _run(self, target: dt.datetime, cancel: threading.Event) -> None:
        while dt.datetime.now() < target:
            if cancel.wait(0.5):
                return
        while not cancel.is_set() and dt.datetime.now() < target + self.MAX_RING:
            self.sounds.play("alarm")
            cancel.wait(1.5)
        if not cancel.is_set():
            self.target = None
