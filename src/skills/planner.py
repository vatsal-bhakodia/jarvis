"""Alarms, reminders and tasks."""

from ..core.time_parser import parse_alarm
from .base import Command, Skill


class AlarmSkill(Skill):
    def matches(self, c: Command) -> bool:
        return c.has("alarm")

    def handle(self, c: Command) -> str:
        alarm = self.assistant.alarm
        if c.has("stop", "cancel", "off", "delete", "remove"):
            if alarm.cancel():
                self.sound("success")
                return "Alarm stopped."
            return "No alarm has been scheduled."
        try:
            target = parse_alarm(c.text)
            if not target:
                answer = self.ask("For what time?")
                if not answer:
                    return "Alarm cancelled."
                target = parse_alarm(f"alarm at {answer}")
        except ValueError as e:
            return str(e)
        if not target:
            return "I didn't catch a time. Try: set alarm for 7 30 AM."
        alarm.set(target)
        return f"The alarm has been set for {target:%I:%M %p}."


class ReminderSkill(Skill):
    def matches(self, c: Command) -> bool:
        return bool(c.search(r"\bremind me\b|\b(set|add)\b.*\breminder\b"))

    def handle(self, c: Command) -> str:
        try:
            spec = self.assistant.reminder_manager.add_reminder(c.text)
        except ValueError as e:
            self.sound("error")
            return str(e)
        if not spec:
            return "What should I remind you about? Try: remind me to call mom at 5 pm."
        self.sound("success")
        repeat = "" if spec.interval == "None" else f", repeating every {spec.interval.removeprefix('1 ')}"
        return f"I will remind you to {spec.task} on {spec.when:%d %B at %I:%M %p}{repeat}."


class TaskSkill(Skill):
    def matches(self, c: Command) -> bool:
        return bool(c.search(r"\bpending tasks?\b"))

    def handle(self, c: Command) -> str:
        tasks = [row[0] for row in self.assistant.database.get_tasks(completed="NO")]
        if not tasks:
            return "You currently have no tasks pending."
        noun = "task is" if len(tasks) == 1 else "tasks are"
        return f"The pending {noun} {', '.join(tasks)}."
