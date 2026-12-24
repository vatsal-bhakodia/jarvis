"""
Settings management for Jarvis Assistant
"""

import json
from typing import Dict, Any

from .paths import resolve_config_path


class Settings:
    """Manages user settings and configuration for Jarvis Assistant"""
    
    def __init__(self, config_path: str = ""):
        # Store config in the project root (next to main.py), never in `database/`.
        self.config_path = resolve_config_path(config_path if config_path else None)
        self._config = self._load_config()

    def _load_config(self) -> Dict[str, Any]:
        """Load configuration from JSON file"""
        default_config = {
            "name": "",
            "age": "",
            "gender": "",
            "mic": 0,
            "voice_id": 0,
            "speed": 150,
            "listen_mode": "wake",
            "speech_engine": "local",
            "whisper_model": "small",
            "ai": {"provider": "ollama", "models": {}},
            "social_handle": {
                "youtube": "",
                "instagram": "",
                "twitter": ""
            }
        }
        
        if not self.config_path.exists():
            self._save_config(default_config)
            return default_config
            
        try:
            with open(self.config_path, 'r', encoding='utf-8') as f:
                loaded = json.load(f)
            # Fill in keys missing from older config files.
            return {**default_config, **loaded}
        except (json.JSONDecodeError, IOError) as e:
            print(f"Error loading config: {e}")
            return default_config
    
    def _save_config(self, config: Dict[str, Any]) -> None:
        """Save configuration to JSON file"""
        try:
            self.config_path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.config_path, 'w', encoding='utf-8') as f:
                json.dump(config, f, indent=4, ensure_ascii=False)
        except IOError as e:
            print(f"Error saving config: {e}")
    
    def get(self, key: str, default: Any = None) -> Any:
        """Get a configuration value"""
        return self._config.get(key, default)
    
    def set(self, key: str, value: Any) -> None:
        """Set a configuration value"""
        self._config[key] = value
        self._save_config(self._config)
    
    def update(self, updates: Dict[str, Any]) -> None:
        """Update multiple configuration values"""
        self._config.update(updates)
        self._save_config(self._config)
    
    @property
    def username(self) -> str:
        """Get the username"""
        return self.get('name', '')
    
    @property
    def age(self) -> str:
        """Get the user age"""
        return self.get('age', '')
    
    @property
    def gender(self) -> str:
        """Get the user gender"""
        return self.get('gender', '')
    
    @property
    def salutation(self) -> str:
        """Get the appropriate salutation based on gender"""
        gender = self.gender.lower()
        if gender == 'male':
            return 'Sir'
        elif gender == 'female':
            return 'Mam'
        return 'Sir'  # Default (matches the original app)
    
    @property
    def mic_index(self) -> int:
        """Get the microphone index"""
        return self.get('mic', 0)
    
    @property
    def voice_id(self) -> int:
        """Get the voice ID"""
        return self.get('voice_id', 0)
    
    @property
    def speed(self) -> int:
        """Get the speech speed"""
        return self.get('speed', 150)
    
    @property
    def social_handles(self) -> Dict[str, str]:
        """Get social media handles"""
        return self.get('social_handle', {})
    
    def get_social_handle(self, platform: str) -> str:
        """Get a specific social media handle"""
        return self.social_handles.get(platform, '')
    
    def is_configured(self) -> bool:
        """Check if basic configuration is complete"""
        return bool(self.username and self.age and self.gender)
