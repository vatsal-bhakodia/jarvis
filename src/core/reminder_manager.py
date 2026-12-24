"""Stores reminders and announces them when they are due."""

import datetime as dt
import threading
from typing import Callable, Optional

from ..config.database import DatabaseConfig
from .time_parser import ReminderSpec, next_occurrence, parse_reminder


class ReminderManager:
    CHECK_SECONDS = 5
    MISSED_AFTER = dt.timedelta(minutes=2)

    def __init__(self, database: DatabaseConfig, announce: Callable[[str], None]):
        self.database = database
        self.announce = announce
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None

    def start_monitoring(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._monitor, daemon=True)
        self._thread.start()

    def stop_monitoring(self) -> None:
        self._stop.set()

    def add_reminder(self, query: str) -> Optional[ReminderSpec]:
        """Parse and store. Raises ValueError with a speakable message."""
        spec = parse_reminder(query)
        if spec:
            self.database.insert_reminder(
                spec.task, spec.when.strftime("%Y-%m-%d"),
                spec.when.strftime("%I:%M %p"), spec.interval,
            )
        return spec

    def _monitor(self) -> None:
        while not self._stop.is_set():
            try:
                self.check()
            except Exception as e:
                print(f"Error monitoring reminders: {e}")
            self._stop.wait(self.CHECK_SECONDS)

    def check(self, now: Optional[dt.datetime] = None) -> None:
        now = now or dt.datetime.now()
        for row in self.database.get_reminders():
            try:
                due = self._due_at(row[1], row[2], now)
            except (ValueError, TypeError) as e:
                print(f"Skipping unreadable reminder {row}: {e}")
                continue
            if due > now:
                continue
            task, date, time_str, interval = row
            # Update storage first so a speech failure can't cause endless repeats.
            if interval in (None, "None"):
                self.database.delete_reminder(task, date, time_str, interval)
            else:
                following = next_occurrence(due, interval, now)
                self.database.update_reminder_date(
                    task, date, time_str, interval, following.strftime("%Y-%m-%d"))
            if now - due > self.MISSED_AFTER:
                day = "" if due.date() == now.date() else f" on {due:%d %B}"
                self.announce(f"You missed a {time_str} reminder{day} to {task}")
            else:
                self.announce(f"It's {time_str}, you have to {task}")

    @staticmethod
    def _due_at(date_str: str, time_str: str, now: dt.datetime) -> dt.datetime:
        time = dt.datetime.strptime(time_str, "%I:%M %p").time()
        if date_str in (None, "None"):
            date = now.date()
        elif str(date_str).isdigit():  # legacy "day of month only" rows
            date = now.date().replace(day=int(date_str))
        else:
            date = dt.datetime.strptime(date_str, "%Y-%m-%d").date()
        return dt.datetime.combine(date, time)
