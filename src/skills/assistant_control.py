"""Switching AI models, listening mode and memory."""

import re

from ..ai import AIError
from ..ai.manager import ALIASES
from ..core.addressing import OPEN, WAKE
from ..core.text import is_yes
from .base import Command, Skill

_PROVIDER = "|".join(sorted(map(re.escape, ALIASES), key=len, reverse=True))


class ModelSkill(Skill):
    SWITCH = r"^(?:switch|change)(?: ai| the ai)?(?: provider)?(?: model)? (?:to )?(.+)$|^use (.+)$"

    def matches(self, c: Command) -> bool:
        if c.search(r"\b(which|what) (ai|model)\b|\blist( the| all)?( ai)? models\b|\bai settings\b"):
            return True
        match = c.search(self.SWITCH)
        if not match:
            return False
        target = match[1] or match[2]
        return "model" in c.words or bool(re.match(rf"({_PROVIDER})\b", target))

    def handle(self, c: Command) -> str:
        ai = self.assistant.ai
        if "settings" in c.words:
            self.ui.show_window("ai")
            return ""
        try:
            if "list" in c.words:
                models = ai.list_models()
                more = f", and {len(models) - 8} more" if len(models) > 8 else ""
                return f"{ai.provider.label} models: {', '.join(models[:8])}{more}." if models else "No models found."
            match = c.search(self.SWITCH)
            if match:
                self._switch(match[1] or match[2])
            model = ai.model_for(ai.provider) or "no model selected"
            return f"Using {ai.provider.label}, {model}."
        except AIError as e:
            return str(e)

    def _switch(self, target: str) -> None:
        ai = self.assistant.ai
        target = re.sub(r"^(the )?(model )", "", target)
        found = re.match(rf"({_PROVIDER})\b(.*)$", target)
        if found:
            name = ALIASES[found[1]]
            ai.select(name)
            rest = re.sub(r"\b(model|ai)\b", "", found[2]).strip()
            if not rest:
                return
            # "claude haiku" names a model that starts with the provider name
            target = f"{found[1]} {rest}" if name in ("claude", "gemini") else rest
        ai.select(ai.provider.name, ai.find_model(target))


class ListeningModeSkill(Skill):
    needs_name = True
    def matches(self, c: Command) -> bool:
        return bool(c.search(r"\b(open|always|continuous) listening\b|\bwake word( mode)?\b"
                             r"|\bonly (respond|listen) (to|when i say) (your name|jarvis)\b"))

    def handle(self, c: Command) -> str:
        mode = OPEN if c.has("open", "always", "continuous") and "only" not in c.words else WAKE
        self.settings.set("listen_mode", mode)
        if mode == OPEN:
            return "Open listening is on. I will act on everything I hear."
        return "I will only respond when you say my name."


class MemorySkill(Skill):
    needs_name = True
    REMEMBER = r"^(?:please )?remember (?:that )?(.+)$"

    def matches(self, c: Command) -> bool:
        return bool(c.search(self.REMEMBER) or c.search(
            r"\bwhat do you (remember|know about me)\b|\b(forget|clear|delete) (everything|(your|the|my) memory)\b"))

    def handle(self, c: Command) -> str:
        memory = self.assistant.memory
        if c.has("forget", "clear", "delete") and not c.text.startswith("remember"):
            if not is_yes(self.ask("Should I erase everything I remember?")):
                return "Okay, I kept it."
            memory.clear()
            return "My memory is cleared."
        if match := c.search(self.REMEMBER):
            memory.add("fact", c.raw[match.start(1):match.end(1)])
            return "I will remember that."
        facts = memory.facts(8)
        return "You told me: " + "; ".join(facts) + "." if facts else "You haven't asked me to remember anything."
