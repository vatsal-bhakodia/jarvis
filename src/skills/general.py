"""Assistant window commands, date/time and stop-speaking."""

import datetime as dt

from .base import Command, Skill


class InterfaceSkill(Skill):
    def matches(self, c: Command) -> bool:
        return bool(c.search(
            r"\b(clear( the)? chat|(show|open)( me)?( the| my)? (settings|tasks?|task planner|contacts))\b"
        ))

    def handle(self, c: Command) -> str:
        if "chat" in c.words:
            self.ui.clear_chat()
            self.sound("success")
            return ""
        name = "settings" if "settings" in c.words else "contacts" if "contacts" in c.words else "tasks"
        self.ui.show_window(name)
        self.sound("click")
        return ""


class DateTimeSkill(Skill):
    """Only answers real questions, so 'open date app' or 'every day' don't match."""

    PATTERN = (r"\b(what(?:'s| is)?|tell me|current|today'?s)\b.*\b(date|day|time)\b"
               r"|^(date|day|time)$")

    def matches(self, c: Command) -> bool:
        return bool(c.search(self.PATTERN))

    def handle(self, c: Command) -> str:
        now = dt.datetime.now()
        parts = []
        if c.has("date"):
            parts.append(f"Today is {now:%d %B}.")
        if c.has("day"):
            parts.append(f"Today is {now:%A}.")
        if c.has("time") or not parts:
            parts.append(f"It's {now:%I:%M %p}.")
        return " ".join(parts)
