"""Base class for everything Jarvis can do."""

import re
from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Optional, Set

from ..core.net import is_connected

if TYPE_CHECKING:
    from ..assistant import JarvisAssistant


class Command:
    """A normalised user request."""

    def __init__(self, text: str):
        self.raw = " ".join(text.split())
        self.text = self.raw.lower().rstrip("?.! ")
        self.words: Set[str] = set(re.findall(r"[a-z0-9']+", self.text))

    def has(self, *words: str) -> bool:
        return bool(self.words.intersection(words))

    def search(self, pattern: str) -> Optional[re.Match]:
        return re.search(pattern, self.text)


class Skill(ABC):
    """One capability: decides whether it applies, then does the job."""

    needs_internet = False
    is_fallback = False  # catch-all, used only when nothing else matches
    needs_name = False   # risky: never run from a follow-up without "Jarvis"

    def __init__(self, assistant: "JarvisAssistant"):
        self.assistant = assistant

    @abstractmethod
    def matches(self, command: Command) -> bool: ...

    @abstractmethod
    def handle(self, command: Command) -> str:
        """Return what Jarvis should say ('' for nothing)."""

    def run(self, command: Command) -> str:
        if self.needs_internet and not is_connected():
            self.sound("error")
            return "Sorry, I need an internet connection for that."
        return self.handle(command)

    # Shortcuts used by most skills
    def say(self, text: str) -> None:
        self.assistant.say(text)

    def ask(self, question: str, language: str = "") -> Optional[str]:
        return self.assistant.ask(question, language)

    def sound(self, name: str) -> None:
        self.assistant.sound_manager.play(name)

    @property
    def settings(self):
        return self.assistant.settings

    @property
    def ui(self):
        return self.assistant.ui
