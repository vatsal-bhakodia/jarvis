"""Behaviour shared by the Windows and Linux system controllers."""

import datetime as dt
import os
import webbrowser
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Optional

import psutil

from ..config.paths import project_root
from ..config.settings import Settings

SOCIAL_URLS = {
    "youtube": "https://www.youtube.com/channel/",
    "instagram": "https://www.instagram.com/",
    "twitter": "https://twitter.com/",
}


class BaseSystemControl(ABC):
    """Template for platform specific system operations."""

    def __init__(self, settings: Settings):
        self.settings = settings

    # --- platform specific -------------------------------------------------
    @abstractmethod
    def open_installed_app(self, name: str) -> bool: ...

    @abstractmethod
    def control_volume(self, action: str, value: Optional[int] = None) -> bool: ...

    @abstractmethod
    def power_command(self, action: str) -> bool:
        """Immediately run 'shutdown' or 'restart'."""

    # --- shared ------------------------------------------------------------
    def process_names(self, name: str) -> set:
        """Candidate process names for a spoken application name."""
        compact = name.lower().replace(" ", "")
        return {name.lower(), compact, name.lower().replace(" ", "-")}

    def close_app(self, name: str) -> bool:
        """Terminate processes whose *name* matches exactly (never a fuzzy match)."""
        wanted = self.process_names(name)
        closed = False
        for process in psutil.process_iter(["pid", "name"]):
            found = (process.info["name"] or "").lower().removesuffix(".exe")
            if found in wanted and process.info["pid"] != os.getpid():
                try:
                    process.terminate()
                    closed = True
                except (psutil.NoSuchProcess, psutil.AccessDenied) as e:
                    print(f"Could not close {found}: {e}")
        return closed

    def hotkey(self, *keys: str) -> bool:
        try:
            import pyautogui

            pyautogui.hotkey(*keys)
            return True
        except Exception as e:
            print(f"Keyboard automation failed: {e}")
            return False

    def close_current_window(self) -> bool:
        return self.hotkey("alt", "f4")

    def close_browser_tab(self) -> bool:
        return self.hotkey("ctrl", "w")

    def window_automation(self, action: str) -> bool:
        keys = {"maximize": ("win", "up"), "minimize": ("win", "down"), "switch": ("alt", "tab")}
        return action in keys and self.hotkey(*keys[action])

    def open_social(self, platform: str) -> bool:
        handle = self.settings.get_social_handle(platform)
        if platform not in SOCIAL_URLS or not handle:
            return False
        return webbrowser.open(SOCIAL_URLS[platform] + handle)

    def take_screenshot(self, filename: Optional[str] = None, image=None) -> Optional[Path]:
        try:
            image = image or self.grab_screen()
            folder = project_root() / "screenshots"
            folder.mkdir(exist_ok=True)
            stem = filename or f"screenshot_{dt.datetime.now():%Y%m%d_%H%M%S}"
            path = folder / f"{stem}.png"
            counter = 1
            while path.exists():
                path = folder / f"{stem}_{counter}.png"
                counter += 1
            image.save(path)
            return path
        except Exception as e:
            print(f"Error taking screenshot: {e}")
            return None

    def grab_screen(self):
        import pyautogui

        return pyautogui.screenshot()

    def open_file(self, path: Path) -> bool:
        return webbrowser.open(Path(path).resolve().as_uri())
