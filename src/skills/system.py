"""Applications, websites, volume, windows and power."""

import re
import threading
import webbrowser
from typing import Optional

import requests

from ..core.text import is_yes, strip_words, words_to_numbers
from .base import Command, Skill


class PowerSkill(Skill):
    needs_name = True
    DELAY = 15

    def __init__(self, assistant):
        super().__init__(assistant)
        self._timer: Optional[threading.Timer] = None

    def matches(self, c: Command) -> bool:
        if not c.has("shutdown", "restart", "reboot") and "shut down" not in c.text:
            return False
        return c.has("system", "pc", "computer", "laptop", "cancel", "stop", "abort")

    def handle(self, c: Command) -> str:
        if c.has("cancel", "stop", "abort"):
            return "Shutdown has been cancelled." if self.cancel() else "No shutdown has been scheduled."
        action = "restart" if c.has("restart", "reboot") else "shutdown"
        self.cancel()
        self._timer = threading.Timer(self.DELAY, self.assistant.system_control.power_command, [action])
        self._timer.daemon = True
        self._timer.start()
        return f"Okay, the system will {action} in {self.DELAY} seconds. Say cancel {action} to stop it."

    def cancel(self) -> bool:
        pending = bool(self._timer and self._timer.is_alive())
        if self._timer:
            self._timer.cancel()
        return pending


class VolumeSkill(Skill):
    def matches(self, c: Command) -> bool:
        return c.has("volume", "mute", "unmute")

    @staticmethod
    def parse(text: str):
        """Return (action, amount)."""
        text = words_to_numbers(text)
        number = re.search(r"\d+", text)
        value = min(100, int(number[0])) if number else None
        words = set(text.split())
        if "unmute" in words:
            return "unmute", None
        if "mute" in words:
            return "mute", None
        if words & {"increase", "raise", "up"}:
            return "increase", value
        if words & {"decrease", "lower", "reduce", "down"}:
            return "decrease", value
        if words & {"max", "maximum", "full"}:
            return "max", None
        if value is not None:
            return "set", value
        return None, None

    def handle(self, c: Command) -> str:
        action, value = self.parse(c.text)
        if not action:
            return "Do you want the volume up, down, or set to a number?"
        if not self.assistant.system_control.control_volume(action, value):
            return "Sorry, I couldn't control the volume."
        self.sound("adjust")
        return {"mute": "Audio muted.", "unmute": "Audio unmuted.", "increase": "Volume increased.",
                "decrease": "Volume decreased.", "max": "Volume set to maximum.",
                "set": f"Volume set to {value} percent."}[action]


class WindowSkill(Skill):
    ACTIONS = {"maximize": "maximize", "maximise": "maximize", "minimize": "minimize",
               "minimise": "minimize", "switch": "switch"}

    def matches(self, c: Command) -> bool:
        return c.has("window", "windows") and c.has(*self.ACTIONS)

    def handle(self, c: Command) -> str:
        action = next(v for k, v in self.ACTIONS.items() if k in c.words)
        if not self.assistant.system_control.window_automation(action):
            return "Sorry, I couldn't perform that window operation."
        self.sound("success")
        return ""


class OpenSkill(Skill):
    PATTERN = r"^(?:jarvis |please |can you |could you )*(?:open|start|launch)\s+(.+)$"
    DOMAIN = r"(?:https?://)?(?:[\w-]+\.)+[a-z]{2,}(?:/\S*)?"

    def matches(self, c: Command) -> bool:
        return bool(c.search(self.PATTERN))

    def handle(self, c: Command) -> str:
        target = strip_words(c.search(self.PATTERN)[1], "please", "the app", "application")
        control = self.assistant.system_control

        if domain := re.search(self.DOMAIN, target.replace(" dot ", ".")):
            return self._open_website(domain[0])
        if target.startswith("my "):
            platform = strip_words(target, "my", "channel", "profile", "account")
            if control.open_social(platform):
                self.sound("success")
                return f"Opening your {platform}."
            return "Please fill that social media field in the Settings window first."
        if control.open_installed_app(target):
            self.sound("success")
            return f"Opening {target}."
        self.sound("error")
        return f"Sorry, I could not find the application {target}."

    def _open_website(self, domain: str) -> str:
        url = domain if domain.startswith("http") else "https://" + domain
        try:
            requests.get(url, timeout=8)  # any HTTP answer means the site exists
        except requests.RequestException:
            self.sound("error")
            if not is_yes(self.ask("I couldn't reach that website. Do you still want to visit it?")):
                return "Okay."
        webbrowser.open(url)
        self.sound("success")
        return f"Opening {domain}."


class CloseSkill(Skill):
    needs_name = True
    PATTERN = r"^(?:jarvis |please |can you |could you )*(?:close|stop)\s+(.+)$"

    def matches(self, c: Command) -> bool:
        return bool(c.search(self.PATTERN))

    def handle(self, c: Command) -> str:
        target = strip_words(c.search(self.PATTERN)[1], "please", "the", "app", "application")
        control = self.assistant.system_control
        if target in ("this window", "window"):
            done = control.close_current_window()
        elif target.endswith("tab"):
            done = control.close_browser_tab()
        else:
            done = bool(target) and control.close_app(target)
        if not done:
            return f"Sorry, I couldn't close {target or 'that'}."
        self.sound("close")
        return ""
