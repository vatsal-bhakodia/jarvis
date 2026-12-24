"""Linux implementation of system control (best effort)."""

from __future__ import annotations

import os
import shlex
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from ..config.settings import Settings
from .system_control_base import BaseSystemControl


_DESKTOP_DIRS = (
    Path.home() / ".local/share/applications",
    Path("/usr/local/share/applications"),
    Path("/usr/share/applications"),
    Path("/var/lib/flatpak/exports/share/applications"),
)


class SystemControl(BaseSystemControl):
    """Launches apps from .desktop entries / PATH and uses PipeWire or ALSA for volume."""

    def __init__(self, settings: Settings):
        super().__init__(settings)
        self._desktop_entries = self._index_desktop_entries()

    def _find_argv(self, name: str) -> Optional[List[str]]:
        if name in self._desktop_entries:
            return self._desktop_entries[name]
        if len(name) < 3:
            return None
        keys = [k for k in self._desktop_entries if name in k]
        return self._desktop_entries[min(keys, key=len)] if keys else None

    def open_installed_app(self, name: str) -> bool:
        argv = self._find_argv(name)
        if argv:
            return self._spawn(argv)
        executable = name.replace(" ", "-")
        return bool(shutil.which(executable)) and self._spawn([executable])

    def process_names(self, name: str) -> set:
        names = super().process_names(name)
        argv = self._find_argv(name)
        if argv:
            exe = Path(argv[0]).name.lower()
            if exe not in ("env", "flatpak", "sh", "bash", "python", "python3"):
                names.add(exe)
        return names

    def control_volume(self, action: str, value: Optional[int] = None) -> bool:
        if shutil.which("pactl"):
            return self._control_volume_pactl(action, value)
        if shutil.which("amixer"):
            return self._control_volume_amixer(action, value)
        print("Error controlling volume: neither `pactl` nor `amixer` found")
        return False

    def grab_screen(self):
        # pyautogui can't capture Wayland sessions; KDE's Spectacle can.
        if os.getenv("XDG_SESSION_TYPE") == "wayland" and shutil.which("spectacle"):
            from PIL import Image

            with tempfile.TemporaryDirectory() as folder:
                shot = Path(folder) / "shot.png"
                subprocess.run(["spectacle", "-b", "-n", "-f", "-o", str(shot)], check=True, timeout=15)
                image = Image.open(shot)
                image.load()
                return image
        return super().grab_screen()

    def power_command(self, action: str) -> bool:
        verb = {"shutdown": "poweroff", "restart": "reboot"}[action]
        return subprocess.run(["systemctl", verb], check=False).returncode == 0

    def open_file(self, path: Path) -> bool:
        if shutil.which("xdg-open"):
            return self._spawn(["xdg-open", str(path)])
        return super().open_file(path)

    def _index_desktop_entries(self) -> Dict[str, List[str]]:
        """
        Returns a mapping of lowercase tokens -> Exec argv (as a list).

        Keys include:
        - desktop file stem (e.g. "firefox")
        - Name= field (e.g. "mozilla firefox")
        """
        entries: Dict[str, List[str]] = {}

        for directory in _DESKTOP_DIRS:
            if not directory.exists():
                continue
            for desktop_file in directory.glob("*.desktop"):
                parsed = self._parse_desktop_file(desktop_file)
                if not parsed:
                    continue
                name, argv = parsed
                if not argv:
                    continue

                stem = desktop_file.stem.strip().lower()
                if stem:
                    entries.setdefault(stem, argv)

                name_key = (name or "").strip().lower()
                if name_key:
                    entries.setdefault(name_key, argv)

        return entries

    def _parse_desktop_file(self, path: Path) -> Optional[Tuple[str, List[str]]]:
        try:
            name = ""
            exec_line = ""
            in_desktop_entry = False

            for raw in path.read_text(errors="ignore").splitlines():
                line = raw.strip()
                if line == "[Desktop Entry]":
                    in_desktop_entry = True
                    continue
                if in_desktop_entry and line.startswith("[") and line.endswith("]"):
                    break
                if not in_desktop_entry:
                    continue
                if line.startswith("NoDisplay=") and line.split("=", 1)[1].strip().lower() == "true":
                    return None
                if line.startswith("Name=") and not name:
                    name = line.split("=", 1)[1].strip()
                if line.startswith("Exec=") and not exec_line:
                    exec_line = line.split("=", 1)[1].strip()

            if not exec_line:
                return None

            argv = self._desktop_exec_to_argv(exec_line)
            if not argv:
                return None

            return name, argv
        except Exception:
            return None

    def _desktop_exec_to_argv(self, exec_line: str) -> List[str]:
        # Strip desktop placeholders (%U, %u, %F, etc.)
        raw_argv = shlex.split(exec_line, posix=True)
        argv = [t for t in raw_argv if not (t.startswith("%") and len(t) <= 3)]
        return argv

    def _control_volume_pactl(self, action: str, value: Optional[int]) -> bool:
        try:
            if action == "mute":
                return subprocess.run(
                    ["pactl", "set-sink-mute", "@DEFAULT_SINK@", "1"], check=False
                ).returncode == 0
            if action == "unmute":
                return subprocess.run(
                    ["pactl", "set-sink-mute", "@DEFAULT_SINK@", "0"], check=False
                ).returncode == 0
            if action == "max":
                return subprocess.run(
                    ["pactl", "set-sink-volume", "@DEFAULT_SINK@", "100%"], check=False
                ).returncode == 0
            if action == "set":
                if value is None:
                    return False
                value = max(0, min(100, int(value)))
                return subprocess.run(
                    ["pactl", "set-sink-volume", "@DEFAULT_SINK@", f"{value}%"],
                    check=False,
                ).returncode == 0
            if action == "increase":
                step = max(1, min(50, int(value or 5)))
                return subprocess.run(
                    ["pactl", "set-sink-volume", "@DEFAULT_SINK@", f"+{step}%"],
                    check=False,
                ).returncode == 0
            if action == "decrease":
                step = max(1, min(50, int(value or 5)))
                return subprocess.run(
                    ["pactl", "set-sink-volume", "@DEFAULT_SINK@", f"-{step}%"],
                    check=False,
                ).returncode == 0
            return False
        except Exception as e:
            print(f"Error controlling volume (pactl): {e}")
            return False

    def _control_volume_amixer(self, action: str, value: Optional[int]) -> bool:
        try:
            if action == "mute":
                return subprocess.run(["amixer", "sset", "Master", "mute"], check=False).returncode == 0
            if action == "unmute":
                return subprocess.run(["amixer", "sset", "Master", "unmute"], check=False).returncode == 0
            if action == "max":
                return subprocess.run(["amixer", "sset", "Master", "100%"], check=False).returncode == 0
            if action == "set":
                if value is None:
                    return False
                value = max(0, min(100, int(value)))
                return subprocess.run(["amixer", "sset", "Master", f"{value}%"], check=False).returncode == 0
            if action == "increase":
                step = max(1, min(50, int(value or 5)))
                return subprocess.run(["amixer", "sset", "Master", f"{step}%+"], check=False).returncode == 0
            if action == "decrease":
                step = max(1, min(50, int(value or 5)))
                return subprocess.run(["amixer", "sset", "Master", f"{step}%-"], check=False).returncode == 0
            return False
        except Exception as e:
            print(f"Error controlling volume (amixer): {e}")
            return False

    def _spawn(self, argv: List[str]) -> bool:
        try:
            subprocess.Popen(argv, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True
        except Exception:
            return False
