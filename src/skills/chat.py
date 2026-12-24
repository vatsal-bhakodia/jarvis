"""Fallback: anything no other skill handles goes to the selected AI model."""

import datetime as dt
import re

from ..ai import AIError
from .base import Command, Skill

SYSTEM = (
    "You are Jarvis, a desktop voice assistant. Your reply is read aloud, so answer in one to three short "
    "sentences of plain text without markdown, lists or emoji. Address the user as {salutation}. "
    "You can only talk: you cannot run actions, so never claim to have done something on the computer. "
    "It is {now}."
)


class ChatSkill(Skill):
    is_fallback = True

    def matches(self, c: Command) -> bool:
        return True

    def handle(self, c: Command) -> str:
        memory = self.assistant.memory
        system = SYSTEM.format(salutation=self.settings.salutation,
                               now=f"{dt.datetime.now():%A %d %B %Y, %I:%M %p}")
        history = memory.recent(limit=8)
        # The current request is stored already; send it as the final turn.
        if history and history[-1] == {"role": "user", "content": c.raw}:
            history.pop()
        while history and history[0]["role"] != "user":
            history.pop(0)
        context = []
        if facts := memory.facts():
            context.append("Things the user asked you to remember:\n" + "\n".join(f"- {f}" for f in facts))
        if older := memory.search(c.raw):
            context.append("Possibly relevant earlier conversation:\n" + "\n".join(older))
        if context:
            system += "\n\n" + "\n\n".join(context)
        try:
            answer = self.assistant.ai.chat(system, history + [{"role": "user", "content": c.raw}])
        except AIError as e:
            return str(e)
        return re.sub(r"[*_`#]+", "", answer)
