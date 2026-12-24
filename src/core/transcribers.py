"""Speech-to-text engines. The local one keeps all audio on this computer."""

import threading
from abc import ABC, abstractmethod

import numpy as np
import speech_recognition as sr

from ..config.settings import Settings


class TranscriptionError(Exception):
    """The engine can't work right now (missing package, model or network)."""


class Transcriber(ABC):
    def __init__(self, settings: Settings):
        self.settings = settings

    def prepare(self) -> None:
        """Load whatever is slow to load."""

    @abstractmethod
    def transcribe(self, audio: sr.AudioData, language: str) -> str:
        """Return the spoken text, or '' if there was no clear speech."""


class WhisperTranscriber(Transcriber):
    """faster-whisper on the CPU. The model is downloaded once, then works offline."""

    DEFAULT_MODEL = "small"
    MIN_CONFIDENCE = -1.0  # average log probability
    MAX_NO_SPEECH = 0.6

    def __init__(self, settings: Settings):
        super().__init__(settings)
        self._model = None
        self._name = None
        self._lock = threading.Lock()

    @property
    def model_name(self) -> str:
        return self.settings.get("whisper_model") or self.DEFAULT_MODEL

    def prepare(self) -> None:
        with self._lock:
            if self._model is not None and self._name == self.model_name:
                return
            try:
                from faster_whisper import WhisperModel

                name = self.model_name
                try:  # no network access at all once the model is cached
                    self._model = WhisperModel(name, device="cpu", compute_type="int8", local_files_only=True)
                except Exception:
                    print(f"Downloading speech model '{name}' (first run only)...")
                    self._model = WhisperModel(name, device="cpu", compute_type="int8")
                self._name = name
            except Exception as e:
                raise TranscriptionError(f"Local speech recognition unavailable: {e}") from None

    def transcribe(self, audio, language):
        self.prepare()
        raw = audio.get_raw_data(convert_rate=16000, convert_width=2)
        samples = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
        segments, _ = self._model.transcribe(
            samples, language=language.split("-")[0], beam_size=5, vad_filter=True,
            condition_on_previous_text=False, hotwords="Jarvis")
        # Whisper invents text from noise; drop segments it is unsure about.
        return " ".join(
            s.text.strip() for s in segments
            if s.avg_logprob >= self.MIN_CONFIDENCE and s.no_speech_prob <= self.MAX_NO_SPEECH
        ).strip()


class GoogleTranscriber(Transcriber):
    """Online recognition: every captured phrase is sent to Google."""

    def __init__(self, settings: Settings):
        super().__init__(settings)
        self._recognizer = sr.Recognizer()

    def transcribe(self, audio, language):
        try:
            return self._recognizer.recognize_google(audio, language=language)
        except sr.UnknownValueError:
            return ""
        except sr.RequestError as e:
            raise TranscriptionError(f"Could not reach Google: {e}") from None


ENGINES = {"local": WhisperTranscriber, "google": GoogleTranscriber}
