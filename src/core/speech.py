"""Text-to-speech."""

import re
import sys
import threading
import time
from typing import List

from ..config.settings import Settings


class SpeechEngine:
    """Thread-safe wrapper around pyttsx3; prints only if no TTS is available."""

    def __init__(self, settings: Settings):
        self.settings = settings
        self.engine = None
        self.voices = []
        self._lock = threading.Lock()
        self._speaking = threading.Event()
        self._last_text = ""
        self._ended_at = 0.0
        try:
            import pyttsx3

            self.engine = pyttsx3.init("sapi5" if sys.platform == "win32" else None)
            self.voices = self.engine.getProperty("voices")
            self._configure()
        except Exception as e:
            print(f"Text-to-speech unavailable: {e}")

    @property
    def is_speaking(self) -> bool:
        return self._speaking.is_set()

    def is_echo(self, heard: str) -> bool:
        """True if the microphone most likely picked up Jarvis's own voice."""
        if not (self.is_speaking or time.monotonic() - self._ended_at < 3):
            return False
        words = re.findall(r"[a-z']+", heard.lower())
        spoken = set(re.findall(r"[a-z']+", self._last_text.lower()))
        return len(words) >= 3 and sum(w in spoken for w in words) >= 0.8 * len(words)

    def get_voice_list(self) -> List[str]:
        return [voice.name for voice in self.voices]

    def speak(self, text: str, voice_language: str = "") -> None:
        if not text:
            return
        print(f"Jarvis: {text}")
        if self.engine is None:
            return
        with self._lock:
            self._speaking.set()
            self._last_text = text
            try:
                voice = self._voice_for(voice_language)
                if voice:
                    self.engine.setProperty("voice", voice)
                self.engine.say(text)
                self.engine.runAndWait()
                if voice:
                    self._configure()
            except Exception as e:
                print(f"Error in speech synthesis: {e}")
            finally:
                self._speaking.clear()
                self._ended_at = time.monotonic()

    def stop(self) -> None:
        # Deliberately no lock: speak() holds it for the whole utterance.
        if self.engine is not None and self.is_speaking:
            try:
                self.engine.stop()
            except Exception as e:
                print(f"Error stopping speech: {e}")

    def update_settings(self) -> None:
        with self._lock:
            self._configure()

    def _voice_for(self, language: str):
        if not language:
            return None
        return next((v.id for v in self.voices if language.lower() in v.name.lower()), None)

    def _configure(self) -> None:
        if self.engine is None:
            return
        try:
            index = int(self.settings.voice_id)
            if 0 <= index < len(self.voices):
                self.engine.setProperty("voice", self.voices[index].id)
            self.engine.setProperty("rate", int(self.settings.speed))
        except Exception as e:
            print(f"Error configuring speech engine: {e}")
