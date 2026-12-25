"""WhatsApp messages and calls through WhatsApp Web."""

import os
import re
import sys
import time
import webbrowser
from typing import Iterable, Optional, Tuple
from urllib.parse import quote

from ..core.text import is_yes
from .base import Command, Skill


def find_contact(text: str, rows: Iterable[Tuple[str, str]]) -> Optional[Tuple[str, str]]:
    """The longest saved name that appears as whole words in the text."""
    found = [(str(n), str(p)) for n, p in rows
             if n and re.search(rf"\b{re.escape(str(n).lower())}\b", text)]
    return max(found, key=lambda row: len(row[0]), default=None)


def phone_number(raw: str) -> str:
    """Add the default country code (91 unless configured) to bare 10 digit numbers."""
    country_code = os.getenv("DEFAULT_COUNTRY_CODE", "")
    country_code = re.sub(r"\D", "", country_code) or "91"
    digits = re.sub(r"\D", "", raw)
    return digits if len(digits) > 10 else country_code + digits


class WhatsAppSkill(Skill):
    needs_name = True
    needs_internet = True
    LOAD_SECONDS = 15

    def matches(self, c: Command) -> bool:
        return c.has("whatsapp") and c.has("message", "msg", "call", "send")

    def handle(self, c: Command) -> str:
        group = c.has("group")
        table = "groups" if group else "contacts"
        contact = find_contact(c.text, self.assistant.database.get_contacts(table=table))
        if not contact:
            return f"That name is not in your {table}."
        name, target = contact
        if c.has("call") and not c.has("message", "msg"):
            return self._call(name, target, group)
        return self._message(name, target, group)

    def _confirmed_message(self, name: str) -> Optional[str]:
        message = self.ask(f"What's the message for {name.title()}?")
        for _ in range(3):
            if not message:
                return None
            answer = self.ask(f"{message}. Is this correct?")
            if is_yes(answer):
                return message
            if answer is None:
                return None
            message = self.ask("Please speak the new message")
        return None

    def _message(self, name: str, target: str, group: bool) -> str:
        message = self._confirmed_message(name)
        if not message:
            return "Okay, I did not send anything."
        try:
            import pyautogui

            if group:
                webbrowser.open("https://web.whatsapp.com/accept?code=" + quote(target))
            else:
                webbrowser.open(
                    f"https://web.whatsapp.com/send?phone={phone_number(target)}&text={quote(message)}")
            time.sleep(self.LOAD_SECONDS)
            if group:
                pyautogui.write(message)
            pyautogui.press("enter")
            time.sleep(3)
            pyautogui.hotkey("ctrl", "w")
        except Exception as e:
            print(f"WhatsApp error: {e}")
            return "Sorry, I couldn't send the message."
        self.sound("success")
        return f"I sent the message to {name.title()}."

    def _call(self, name: str, target: str, group: bool) -> str:
        if not is_yes(self.ask(f"Should I call {name.title()}?")):
            return "Okay."
        if sys.platform != "win32" or group:
            url = ("https://web.whatsapp.com/accept?code=" + quote(target) if group
                   else "https://web.whatsapp.com/send?phone=" + phone_number(target))
            webbrowser.open(url)
            return f"I opened the chat with {name.title()}. Please press the call button."
        # Windows desktop app: fixed screen positions, same as the original version.
        try:
            import pyautogui

            if not self.assistant.system_control.open_installed_app("whatsapp"):
                return "WhatsApp is not installed."
            time.sleep(6)
            pyautogui.leftClick(x=167, y=121)
            pyautogui.write(target)
            time.sleep(3)
            pyautogui.leftClick(x=288, y=216)
            time.sleep(2)
            pyautogui.leftClick(x=1252, y=72)
        except Exception as e:
            print(f"WhatsApp call error: {e}")
            return "Sorry, I couldn't start the call."
        self.say("Turning sleep mode on. Say hang up when you are done.")
        self.assistant.is_sleeping = True
        return ""
