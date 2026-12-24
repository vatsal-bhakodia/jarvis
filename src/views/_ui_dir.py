from __future__ import annotations

from pathlib import Path


def ui_dir() -> Path:
    # src/views/_ui_dir.py -> src/views -> src -> ui
    return Path(__file__).resolve().parents[1] / "ui"

