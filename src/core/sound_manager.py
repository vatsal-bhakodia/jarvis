"""
Sound manager for audio feedback and sound effects
"""

import pygame.mixer
from pathlib import Path
from typing import Dict, Optional, Union


class SoundManager:
    """Manages audio feedback and sound effects"""
    
    def __init__(self, sounds_path: Optional[Union[str, Path]] = None):
        # Default to `src/sounds` (where the repo stores wavs).
        if sounds_path is None:
            self.sounds_path = Path(__file__).resolve().parents[1] / "sounds"
        else:
            self.sounds_path = Path(sounds_path)
        self.sounds: Dict[str, pygame.mixer.Sound] = {}
        self._initialize_mixer()
        self._load_sounds()
    
    def _initialize_mixer(self) -> None:
        """Initialize pygame mixer"""
        try:
            pygame.mixer.init()
        except Exception as e:
            print(f"Error initializing audio mixer: {e}")
    
    def _load_sounds(self) -> None:
        """Load all sound files"""
        sound_files = {
            'adjust': 'sound_adjust.wav',
            'click': 'ButtonClick.wav',
            'close': 'close.wav',
            'error': 'error.wav',
            'popup': 'popup.wav',
            'screenshot': 'screenshot.wav',
            'screen_on': 'Screen_On.wav',
            'screen_off': 'Screen_Off.wav',
            'start_listening': 'listening_start.wav',
            'stop_listening': 'listening_stopped.wav',
            'show_window': 'Screen_On.wav',
            'start_up': 'file_import.wav',
            'success': 'success.wav',
            'alarm': 'alarm.wav'
        }
        
        for sound_name, filename in sound_files.items():
            sound_path = self.sounds_path / filename
            if sound_path.exists():
                try:
                    self.sounds[sound_name] = pygame.mixer.Sound(str(sound_path))
                except Exception as e:
                    print(f"Error loading sound {filename}: {e}")
            else:
                print(f"Sound file not found: {sound_path}")
    
    def play(self, sound_name: str) -> bool:
        """Play a sound by name"""
        if sound_name in self.sounds:
            try:
                self.sounds[sound_name].play()
                return True
            except Exception as e:
                print(f"Error playing sound {sound_name}: {e}")
        else:
            print(f"Sound '{sound_name}' not found")
        return False
    
    def get_available_sounds(self) -> list:
        """Get list of available sound names"""
        return list(self.sounds.keys())
    
    def is_sound_available(self, sound_name: str) -> bool:
        """Check if a sound is available"""
        return sound_name in self.sounds
    
    def reload_sounds(self) -> None:
        """Reload all sound files"""
        self.sounds.clear()
        self._load_sounds()
