"""
Shared path helpers.

The original monolith stored `config.json` and `data.db` at the project root.
During refactoring, some modules started defaulting to `database/` paths, which
breaks upgrades for existing users. These helpers keep backward compatibility
by preferring the legacy root files when they exist.
"""

from __future__ import annotations

from pathlib import Path
import tempfile
from typing import Optional


def project_root() -> Path:
    # src/config/paths.py -> src/config -> src -> repo root
    return Path(__file__).resolve().parents[2]


def resolve_config_path(preferred: Optional[str] = None) -> Path:
    root = project_root()

    if preferred:
        preferred_path = Path(preferred)
        if preferred_path.is_absolute():
            return preferred_path
        return root / preferred_path

    # Store in the project root (next to main.py), not inside `database/`.
    return root / "config.json"


def resolve_db_path(preferred: Optional[str] = None) -> Path:
    root = project_root()

    if preferred:
        preferred_path = Path(preferred)
        if preferred_path.is_absolute():
            return preferred_path
        return root / preferred_path

    # Store in the project root (next to main.py), not inside `database/`.
    return root / "data.db"


def resolve_windows_store_apps_dir() -> Path:
    # Store generated Windows Store `.lnk` shortcuts in the user's temp folder
    # (not inside the repo), so the workspace stays clean.
    return Path(tempfile.gettempdir()) / "jarvis-windows-store-apps"
