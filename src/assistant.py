"""The orchestrator: takes input, routes it to a skill, speaks the answer."""

import datetime as dt
import queue
import random
import re
import threading
from typing import Optional

from .ai import AIManager
from .config.database import DatabaseConfig
from .config.settings import Settings
from .core.addressing import OPEN, WAKE as WAKE_MODE, AddressFilter
from .core.alarm import AlarmClock
from .core.net import is_connected
from .core.reminder_manager import ReminderManager
from .core.sound_manager import SoundManager
from .core.speech import SpeechEngine
from .core.voice_recognition import VoiceRecognition
from .features.system_control import SystemControl
from .features.weather import WeatherService
from .memory import MemoryStore
from .skills import SKILL_CLASSES
from .skills.assistant_control import MemorySkill
from .skills.base import Command
from .ui_bridge import NullUI

SLEEP = r"\b(go to sleep|sleep mode|you need a break)\b"
WAKE = r"\b(wake up|hang up)\b"
EXIT = r"^(jarvis )?(quit|exit|bye|goodbye|good bye|bye bye)( jarvis)?$"
SHUT_UP = r"\b(stop (speaking|talking|reading)|be quiet)\b"


class JarvisAssistant:
    """All input (voice and typed) goes through one queue and one worker thread."""

    ASK_TIMEOUT = 30
    FOLLOW_UP_SECONDS = 15

    def __init__(self, settings=None, database=None, speech=None, sounds=None,
                 system_control=None, ai=None, memory=None):
        self.settings = settings or Settings()
        self.database = database or DatabaseConfig()
        self.speech_engine = speech or SpeechEngine(self.settings)
        self.sound_manager = sounds or SoundManager()
        self.system_control = system_control or SystemControl(self.settings)
        self.weather_service = WeatherService()
        self.ai = ai or AIManager(self.settings)
        self.memory = memory or MemoryStore(self.database)
        self.addressing = AddressFilter()
        self._awaiting = False  # a follow-up question is waiting for its answer
        self.alarm = AlarmClock(self.sound_manager)
        self.reminder_manager = ReminderManager(self.database, self.say)
        self.voice_recognition = VoiceRecognition(self.settings, self.submit)
        self.voice_recognition.is_echo = getattr(self.speech_engine, "is_echo", lambda text: False)
        self.ui = NullUI()
        self.first_run = not self.settings.is_configured()
        self.skills = [cls(self) for cls in SKILL_CLASSES]

        self.is_running = False
        self.is_sleeping = False
        self.interrupted = threading.Event()  # set by "stop speaking"
        self._inbox: "queue.Queue[str]" = queue.Queue()

    # ----- lifecycle -----------------------------------------------------
    def start(self) -> None:
        if self.is_running:
            return
        self.is_running = True
        threading.Thread(target=self._run, daemon=True).start()

    def stop(self) -> None:
        self.is_running = False
        self.interrupted.set()
        self.alarm.cancel()
        self.reminder_manager.stop_monitoring()
        self.voice_recognition.stop_continuous_listening()

    def _run(self) -> None:
        try:
            self._greet()
        except Exception as e:
            print(f"Greeting failed: {e}")
        if not self.is_running:
            return
        self.reminder_manager.start_monitoring()
        self.voice_recognition.start_continuous_listening()
        while self.is_running:
            try:
                text = self._inbox.get(timeout=0.3)
            except queue.Empty:
                continue
            self.process(text)

    # ----- input/output --------------------------------------------------
    @property
    def listen_mode(self) -> str:
        return self.settings.get("listen_mode") or WAKE_MODE

    def submit(self, text: str, typed: bool = False) -> None:
        """Entry point for voice and typed input; safe from any thread."""
        text = text.strip()
        if not text:
            return
        request = self._addressed(text, typed)
        if request is None:
            print("(ignored: not addressed to Jarvis)")
            return
        if not request:  # just the name
            self.addressing.open_window(self.FOLLOW_UP_SECONDS)
            if self.is_sleeping:
                return
            request = "jarvis"
        self.ui.message("user", text)
        if re.search(SHUT_UP, request.lower()):
            self.interrupted.set()
            self.speech_engine.stop()
            return
        self._inbox.put(request)

    def _addressed(self, text: str, typed: bool) -> Optional[str]:
        """The request to act on, or None to ignore it. No AI or network involved."""
        named = self.addressing.strip_name(text)
        if named is not None:
            return named
        if typed or self._awaiting or self.listen_mode == OPEN:
            return text
        lowered = text.lower().strip(" .!?")
        # Urgent commands that only make sense while something is happening.
        if self.speech_engine.is_speaking and re.search(SHUT_UP, lowered):
            return text
        if self.alarm.ringing and re.fullmatch(r"(stop|cancel)( the)?( alarm)?", lowered):
            return "stop alarm"
        if self.is_sleeping:
            return text if lowered == "hang up" else None
        # Follow-up: only clear commands, so chatter isn't answered.
        if self.addressing.window_open:
            command = Command(text)
            skill = self._match(command)
            if skill and not skill.is_fallback and not skill.needs_name:
                return text
        return None

    def say(self, text: str, voice_language: str = "") -> None:
        if not text:
            return
        self.ui.message("jarvis", text)
        self.speech_engine.speak(text, voice_language)

    def ask(self, question: str, language: str = "") -> Optional[str]:
        """Ask a follow-up question. None means no answer or 'cancel'."""
        while not self._inbox.empty():
            self._inbox.get_nowait()
        self._awaiting = True  # set first: people often answer before the question ends
        self.say(question)
        if language:  # listen for the answer in another language
            self.voice_recognition.language = language
        try:
            answer = self._inbox.get(timeout=self.ASK_TIMEOUT)
        except queue.Empty:
            return None
        finally:
            self._awaiting = False
            self.voice_recognition.language = None
        if re.search(r"^(cancel|never ?mind|forget it)\b", answer.lower()):
            return None
        return answer

    # ----- command handling ----------------------------------------------
    def process(self, text: str) -> None:
        command = Command(text)
        if not command.text:
            return
        self.interrupted.clear()
        if re.search(EXIT, command.text):
            self.quit()
        elif self.is_sleeping:
            if re.search(WAKE, command.text):
                self._wake_up(command)
        elif re.search(SLEEP, command.text) and not command.has("remind", "reminder", "note"):
            self._sleep()
        elif re.search(WAKE, command.text) and len(command.words) <= 3:
            self._wake_up(command)
        else:
            try:
                self._dispatch(command)
            except Exception as e:
                print(f"Error while handling {command.text!r}: {type(e).__name__}: {e}")
                self.sound_manager.play("error")
                self.say("I apologize, I was unable to complete the task as requested.")

    def _match(self, command: Command):
        return next((skill for skill in self.skills if skill.matches(command)), None)

    def _dispatch(self, command: Command) -> None:
        if command.text == "jarvis":
            self.say(f"Yes {self.settings.salutation}?")
        else:
            skill = self._match(command)
            remember = not isinstance(skill, MemorySkill)  # facts are stored separately
            if remember:
                self.memory.add("user", command.raw)
            answer = skill.run(command)
            if remember and answer:
                self.memory.add("assistant", answer)
            self.say(answer)
        # Count the follow-up time from when Jarvis finishes talking.
        self.addressing.open_window(self.FOLLOW_UP_SECONDS)

    def _greet(self) -> None:
        self.sound_manager.play("screen_on")
        hour = dt.datetime.now().hour
        part = "morning" if hour < 12 else "afternoon" if hour < 16 else "evening"
        self.say(f"Good {part}!")
        name = self.settings.salutation
        if self.first_run:
            self.say("I am Jarvis, the virtual artificial intelligence, and I am here to assist you "
                     "with a variety of tasks as best I can, 24 hours a day, 7 days a week.")
        else:
            self.say(random.choice([
                f"Welcome back {name}, how may I help you?",
                f"Good to see you again, {name}. Is there something specific you need assistance with?",
                f"Hello {name}, how can I be of service to you today?",
                f"{name}, it's a pleasure to see you again. How may I help you?",
            ]))
        self.sound_manager.play("start_listening")
        if not is_connected():
            self.sound_manager.play("error")
            self.say("Offline: Limited functionality")

    def _sleep(self) -> None:
        self.say(f"Okay {self.settings.salutation}, you can call me anytime! Just say wake up Jarvis!")
        self.sound_manager.play("stop_listening")
        self.is_sleeping = True
        self.addressing.close_window()

    def _wake_up(self, command: Command) -> None:
        if "hang up" in command.text:
            self.system_control.close_app("whatsapp")
        self.is_sleeping = False
        self.sound_manager.play("screen_on")
        self.say(f"I am online {self.settings.salutation}")
        self.sound_manager.play("start_listening")

    def quit(self) -> None:
        self.sound_manager.play("stop_listening")
        self.stop()
        self.ui.quit()

    # ----- used by the GUI -----------------------------------------------
    def get_listening_status(self) -> str:
        return "Sleeping" if self.is_sleeping else self.voice_recognition.get_status()

    def update_settings(self) -> None:
        self.speech_engine.update_settings()
        was_listening = self.voice_recognition.is_listening
        self.voice_recognition.stop_continuous_listening()
        ok = self.voice_recognition.update_microphone(self.settings.mic_index)
        if was_listening and ok:
            self.voice_recognition.start_continuous_listening()
