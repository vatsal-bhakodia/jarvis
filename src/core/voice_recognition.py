"""
Voice recognition for speech-to-text functionality
"""

import speech_recognition as sr
from typing import Optional, Callable
import time
from threading import Thread, RLock
from ..config.settings import Settings
from .transcribers import ENGINES, Transcriber, TranscriptionError


class VoiceRecognition:
    """Handles speech recognition and voice input"""
    
    def __init__(self, settings: Settings, on_recognized: Optional[Callable[[str], None]] = None):
        self.settings = settings
        self.recognizer = sr.Recognizer()
        self.microphone = None
        self.on_recognized = on_recognized
        self.is_listening = False
        self.is_echo: Callable[[str], bool] = lambda text: False
        self._generation = 0
        self.language: Optional[str] = None  # temporary override
        self.current_status = "Not Listening"
        self._mic_lock = RLock()
        self._engines: dict = {}
        self._calibrated = False
        self.recognizer.pause_threshold = 0.8
        self._setup_microphone()
    
    def _setup_microphone(self) -> None:
        """Setup microphone with current settings"""
        try:
            with self._mic_lock:
                mic_index = self.settings.mic_index
                if mic_index is None or int(mic_index) < 0:
                    self.microphone = sr.Microphone()
                else:
                    selected = int(mic_index)
                    if self._is_valid_input_device_index(selected):
                        self.microphone = sr.Microphone(device_index=selected)
                    else:
                        print(f"Invalid microphone index {selected}; falling back to default microphone")
                        self.microphone = sr.Microphone()
        except Exception as e:
            print(f"Error setting up microphone: {e}")
            # Fallback to default microphone; if that fails, disable mic features.
            try:
                with self._mic_lock:
                    self.microphone = sr.Microphone()
            except Exception as e2:
                print(f"Error setting up default microphone: {e2}")
                with self._mic_lock:
                    self.microphone = None
                self.current_status = "Microphone Unavailable"

    def _is_valid_input_device_index(self, device_index: int) -> bool:
        """
        Validate PortAudio device index (global index).

        This prevents passing host-API-local indices (or output-only devices),
        which can trigger ALSA/PortAudio errors on Linux.
        """
        try:
            from pyaudio import PyAudio

            p = PyAudio()
            try:
                info = p.get_device_info_by_index(int(device_index))
                return int(info.get("maxInputChannels", 0)) > 0
            finally:
                try:
                    p.terminate()
                except Exception:
                    pass
        except Exception:
            return False
    
    def update_microphone(self, mic_index: int) -> bool:
        """Update microphone device"""
        try:
            with self._mic_lock:
                if mic_index < 0:
                    self.microphone = sr.Microphone()
                else:
                    selected = int(mic_index)
                    if self._is_valid_input_device_index(selected):
                        self.microphone = sr.Microphone(device_index=selected)
                    else:
                        raise ValueError(f"Invalid microphone index {selected}")
            return True
        except Exception as e:
            print(f"Error updating microphone: {e}")
            self.current_status = "Microphone Unavailable"
            return False
    
    @property
    def transcriber(self) -> Transcriber:
        """The engine chosen in settings. Never falls back to the online one by itself."""
        name = self.settings.get("speech_engine")
        name = name if name in ENGINES else "local"
        if name not in self._engines:
            self._engines[name] = ENGINES[name](self.settings)
        return self._engines[name]

    def listen(self, language: str = 'en-in') -> Optional[str]:
        """Listen for voice input and return recognized text"""
        if not self.microphone:
            print("Microphone not available")
            return None
        
        try:
            with self._mic_lock:
                if not self.microphone:
                    print("Microphone not available")
                    return None
                with self.microphone as source:
                    self.current_status = "Listening"
                    if not self._calibrated:
                        self.recognizer.adjust_for_ambient_noise(source)
                        self._calibrated = True
                    audio = self.recognizer.listen(source, timeout=5, phrase_time_limit=12)
            
            self.current_status = "Recognizing"
            text = self.transcriber.transcribe(audio, self.language or language)
            text = text.lower().strip(" .!?")
            self.current_status = "Not Listening"
            if not text:
                return None
            print(f"Heard: {text}")
            
            if self.on_recognized and not self.is_echo(text):
                self.on_recognized(text)
            
            return text
            
        except sr.WaitTimeoutError:
            self.current_status = "Not Listening"
            return None
        except TranscriptionError as e:
            print(e)
            self.current_status = "Speech Unavailable"
            time.sleep(10)
            return None
        except Exception as e:
            print(f"Error in voice recognition: {e}")
            time.sleep(2)
            self.current_status = "Not Listening"
            return None
    
    def get_status(self) -> str:
        """Get current listening status"""
        return self.current_status
    
    def start_continuous_listening(self, language: str = 'en-in') -> None:
        """Start continuous listening in a separate thread"""
        if not self.microphone:
            self.current_status = "Microphone Unavailable"
            return
        self.is_listening = True
        self._calibrated = False
        self._generation += 1
        Thread(target=self._continuous_listen, args=(language, self._generation), daemon=True).start()

    def stop_continuous_listening(self) -> None:
        """Stop continuous listening"""
        self.is_listening = False
        self._generation += 1

    def _continuous_listen(self, language: str, generation: int) -> None:
        # A restart bumps the generation, so the old thread always exits.
        try:
            self.current_status = "Loading speech model"
            self.transcriber.prepare()
        except TranscriptionError as e:
            print(e)
        while self.is_listening and generation == self._generation:
            self.listen(language)
