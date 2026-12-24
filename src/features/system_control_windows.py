"""Windows implementation of system control."""

import os
from pathlib import Path
from typing import List, Optional, Tuple

from ..config.paths import resolve_windows_store_apps_dir
from ..config.settings import Settings
from .system_control_base import BaseSystemControl


class SystemControl(BaseSystemControl):
    def __init__(self, settings: Settings):
        super().__init__(settings)
        self.store_apps = resolve_windows_store_apps_dir()

    def _shortcuts(self) -> List[Tuple[str, str]]:
        folders = [
            Path(os.environ.get("ProgramData", r"C:\ProgramData")) / "Microsoft/Windows/Start Menu/Programs",
            Path(os.environ.get("APPDATA", "")) / "Microsoft/Windows/Start Menu/Programs",
            self.store_apps,
        ]
        found = []
        for folder in folders:
            for root, _, files in os.walk(folder):
                found += [(f[:-4].lower(), os.path.join(root, f)) for f in files if f.endswith(".lnk")]
        return found

    def _find(self, name: str) -> Optional[str]:
        matches = [(n, p) for n, p in self._shortcuts()
                   if name in n and "uninstall" not in n and "help" not in n]
        return min(matches, key=lambda m: len(m[0]))[1] if matches else None

    def open_installed_app(self, name: str) -> bool:
        try:
            from .get_apps import update_app_shortcuts

            self.store_apps.mkdir(parents=True, exist_ok=True)
            update_app_shortcuts(str(self.store_apps))
        except Exception as e:
            print(f"Could not index Store apps: {e}")
        path = self._find(name)
        if not path:
            return False
        os.startfile(path)
        return True

    def process_names(self, name: str) -> set:
        names = super().process_names(name)
        try:
            import win32com.client

            path = self._find(name)
            if path:
                target = win32com.client.Dispatch("WScript.Shell").CreateShortcut(path).Targetpath
                if target:
                    names.add(Path(target).stem.lower())
        except Exception as e:
            print(f"Could not resolve shortcut: {e}")
        return names

    def control_volume(self, action: str, value: Optional[int] = None) -> bool:
        try:
            from ctypes import POINTER, cast
            from comtypes import CLSCTX_ALL, CoInitialize
            from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume

            CoInitialize()  # called from a worker thread
            device = AudioUtilities.GetSpeakers()
            interface = device.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
            volume = cast(interface, POINTER(IAudioEndpointVolume))
            if action in ("mute", "unmute"):
                volume.SetMute(action == "mute", None)
                return True
            level = volume.GetMasterVolumeLevelScalar() * 100
            step = value or 10
            targets = {"increase": level + step, "decrease": level - step, "set": value, "max": 100}
            target = targets.get(action)
            if target is None:
                return False
            volume.SetMasterVolumeLevelScalar(max(0, min(100, target)) / 100, None)
            return True
        except Exception as e:
            print(f"Error controlling volume: {e}")
            return False

    def power_command(self, action: str) -> bool:
        flag = {"shutdown": "/s", "restart": "/r"}[action]
        return os.system(f"shutdown {flag} /t 0") == 0

    def open_file(self, path: Path) -> bool:
        os.startfile(str(path))
        return True
