"""Natural-language parsing for alarms and reminders."""

import datetime as dt
import re
from dataclasses import dataclass
from typing import Optional, Tuple

from dateutil.relativedelta import relativedelta

from .text import words_to_numbers

DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august",
          "september", "october", "november", "december"]

_DAY = "|".join(DAYS)
_MONTH = "|".join(MONTHS)
_UNIT = r"(second|sec|minute|min|hour|day|week|month|year)s?"
_RELATIVE = re.compile(rf"\b(?:in|after)\s+(\d+|an?)\s+{_UNIT}\b")
_EVERY = re.compile(rf"\bevery\s+(?:(\d+)\s+)?(day|week|month|year|{_DAY})s?\b")
_DAY_MONTH = re.compile(rf"\b(?:on\s+)?(\d{{1,2}})(?:st|nd|rd|th)?\s+(?:of\s+)?({_MONTH})\b")
_MONTH_DAY = re.compile(rf"\b(?:on\s+)?({_MONTH})\s+(\d{{1,2}})(?:st|nd|rd|th)?\b")
_ORDINAL = re.compile(r"\b(?:on\s+)?(?:the\s+)?(\d{1,2})(?:st|nd|rd|th)\b")
_WEEKDAY = re.compile(rf"\b(?:(?:on|next|this)\s+)?({_DAY})\b")
_NEXT = re.compile(r"\bnext\s+(week|month|year)\b")
_AMPM = r"(a\.?\s?m\.?|p\.?\s?m\.?)(?![a-z])"
_CLOCK = [
    re.compile(rf"(?:\b(?:at|for|by)\s+)?\b(\d{{1,2}})(?:[:. ](\d{{2}}))?\s*{_AMPM}"),
    re.compile(r"(?:\b(?:at|for|by)\s+)?\b(\d{1,2}):(\d{2})\b()"),
    re.compile(r"\b(?:at|by)\s+(\d{1,2})(?:\s+(\d{2}))?()\b"),
    re.compile(r"\b(\d{1,2})()\s+o'?\s?clock()"),
]
_PERIODS = {"morning": 7, "afternoon": 14, "evening": 18, "tonight": 20, "night": 20,
            "noon": 12, "midnight": 0, "end of day": 20}
_PERIOD = re.compile(
    r"\b(?:(?:in|at|by)\s+)?(?:the\s+|this\s+)?(end of day|morning|afternoon|evening|tonight|night|noon|midnight)\b"
)


@dataclass
class ReminderSpec:
    task: str
    when: dt.datetime
    interval: str = "None"  # "None", "2 week", "monday" ...


class _Scanner:
    """Matches patterns and cuts them out, so what is left over is the task."""

    def __init__(self, text: str):
        self.text = text

    def take(self, pattern) -> Optional[re.Match]:
        match = pattern.search(self.text)
        if match:
            self.text = f"{self.text[:match.start()]} | {self.text[match.end():]}"
        return match


def normalise(text: str) -> str:
    return " ".join(words_to_numbers(text.lower()).split())


def _clock(scanner: _Scanner) -> Optional[Tuple[int, int, str]]:
    for pattern in _CLOCK:
        match = pattern.search(scanner.text)
        if not match:
            continue
        hour, minute = int(match[1]), int(match[2] or 0)
        ampm = re.sub(r"[^apm]", "", match[3] or "")
        if hour > (12 if ampm else 23) or minute > 59 or (ampm and hour == 0):
            raise ValueError("That time doesn't look valid.")
        scanner.take(pattern)
        return hour, minute, ampm
    return None


def _resolve_time(clock, period, date: dt.date, now: dt.datetime) -> dt.datetime:
    """Combine a clock reading with a date, choosing am/pm when unstated."""
    hour, minute, ampm = clock
    if ampm:
        hours = [hour % 12 + (12 if ampm == "pm" else 0)]
    elif period and hour <= 12:
        hours = [hour % 12 + (12 if _PERIODS[period] >= 12 else 0)]
    elif 1 <= hour <= 12:
        hours = [hour % 12, hour % 12 + 12]
    else:
        hours = [hour]
    options = [dt.datetime.combine(date, dt.time(h, minute)) for h in hours]
    future = [o for o in options if o > now]
    return future[0] if future else options[0]


def _safe_date(year: int, month: int, day: int) -> dt.date:
    try:
        return dt.date(year, month, day)
    except ValueError:
        raise ValueError("That date doesn't exist.") from None


def parse_alarm(query: str, now: Optional[dt.datetime] = None) -> Optional[dt.datetime]:
    now = now or dt.datetime.now()
    scanner = _Scanner(normalise(query))
    relative = scanner.take(_RELATIVE)
    if relative:
        return now + _delta(relative[1], relative[2])

    # Speech often yields "7 30" or "730" without a colon.
    text = re.sub(r"\b(\d{1,2})([0-5]\d)\b", r"\1:\2", scanner.text)
    text = re.sub(r"\balarm (?:(?:for|at) )?(\d)", r"alarm at \1", text)
    scanner = _Scanner(text)
    clock = _clock(scanner)
    if not clock:
        return None
    period = scanner.take(_PERIOD)
    tomorrow = "tomorrow" in scanner.text
    date = now.date() + dt.timedelta(days=1 if tomorrow else 0)
    when = _resolve_time(clock, period[1] if period else None, date, now)
    return when if when > now else when + dt.timedelta(days=1)


def _delta(amount: str, unit: str) -> relativedelta:
    number = 1 if amount in ("a", "an") else int(amount)
    unit = {"sec": "second", "min": "minute"}.get(unit, unit)
    return relativedelta(**{f"{unit}s": number})


def parse_reminder(query: str, now: Optional[dt.datetime] = None) -> Optional[ReminderSpec]:
    """Return None if there is no task; raise ValueError for impossible dates/times."""
    now = now or dt.datetime.now()
    today = now.date()
    scanner = _Scanner(normalise(query))
    scanner.take(re.compile(
        r"^.*?\b(?:remind me|(?:set|add)(?: an?)?(?: new)? reminder)\b"
    ))

    date: Optional[dt.date] = None
    exact: Optional[dt.datetime] = None
    interval = "None"

    every = scanner.take(_EVERY)
    if every:
        number, unit = int(every[1] or 1), every[2]
        if unit in DAYS:
            interval = unit
            date = today + dt.timedelta(days=(DAYS.index(unit) - today.weekday()) % 7)
        else:
            interval = f"{number} {unit}"

    relative = scanner.take(_RELATIVE)
    if relative:
        moment = now + _delta(relative[1], relative[2])
        if relative[2] in ("second", "sec", "minute", "min", "hour"):
            exact = moment
        else:
            date = moment.date()

    if scanner.take(re.compile(r"\bday after tomorrow\b")):
        date = today + dt.timedelta(days=2)
    elif scanner.take(re.compile(r"\btomorrow\b")):
        date = today + dt.timedelta(days=1)
    elif scanner.take(re.compile(r"\btoday\b")):
        date = today

    named = scanner.take(_DAY_MONTH)
    day_month = (int(named[1]), MONTHS.index(named[2]) + 1) if named else None
    if not day_month:
        named = scanner.take(_MONTH_DAY)
        day_month = (int(named[2]), MONTHS.index(named[1]) + 1) if named else None

    if day_month:
        day, month = day_month
        date = _safe_date(today.year, month, day)
        if date < today:
            date = _safe_date(today.year + 1, month, day)
    elif ordinal := scanner.take(_ORDINAL):
        day = int(ordinal[1])
        if not 1 <= day <= 31:
            raise ValueError("That date doesn't exist.")
        for offset in range(13):
            candidate = today + relativedelta(months=offset, day=day)
            if candidate.day == day and candidate >= today:
                date = candidate
                break
    elif weekday := scanner.take(_WEEKDAY):
        ahead = (DAYS.index(weekday[1]) - today.weekday()) % 7 or 7
        date = today + dt.timedelta(days=ahead)
    elif coming := scanner.take(_NEXT):
        if coming[1] == "week":
            date = today + dt.timedelta(days=7 - today.weekday())
        else:
            date = today + _delta("1", coming[1])

    clock = _clock(scanner)
    period = scanner.take(_PERIOD)
    period_name = period[1] if period else None

    if exact and not clock:
        when = exact
    else:
        day = date or today
        if clock:
            when = _resolve_time(clock, period_name, day, now)
        else:
            hour = _PERIODS[period_name] if period_name else 7
            when = dt.datetime.combine(day, dt.time(hour))
        if when <= now:
            if date is None:
                when += dt.timedelta(days=1)
            elif interval != "None":
                when = next_occurrence(when, interval, now)
            else:
                raise ValueError("That time has already passed.")

    task = _clean_task(scanner.text)
    if not task:
        return None
    return ReminderSpec(task, when.replace(second=0, microsecond=0), interval)


def _clean_task(text: str) -> str:
    parts = [p.strip(" ,.") for p in text.split("|")]
    pieces = []
    for part in parts:
        part = re.sub(r"^(?:(?:to|that|for|about|and)\b\s*)+", "", part)
        part = re.sub(r"(?:\s*\b(?:at|on|in|by|to|and))+$", "", part)
        if part:
            pieces.append(part)
    return re.sub(r"\bmy\b", "your", " ".join(pieces)).strip()


def next_occurrence(when: dt.datetime, interval: str, now: dt.datetime) -> dt.datetime:
    """First repeat of `when` that lies strictly after `now`."""
    if interval in DAYS:
        step = relativedelta(weeks=1)
    else:
        number, unit = interval.split()
        step = _delta(number, unit)
    count = 1
    while when + step * count <= now:
        count += 1
    return when + step * count  # multiply from the start so 31st doesn't drift
