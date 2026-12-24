from __future__ import annotations

from PyQt5.QtGui import QFontDatabase

from ._ui_dir import ui_dir

_LOADED = False


def ensure_fonts_loaded() -> None:
    """Register bundled fonts with Qt (safe to call multiple times)."""
    global _LOADED
    if _LOADED:
        return

    fonts = [
        "Rajdhani-Bold.ttf",
        "Rajdhani-Light.ttf",
        "Rajdhani-Medium.ttf",
        "Rajdhani-Regular.ttf",
        "Rajdhani-SemiBold.ttf",
    ]

    folder = ui_dir() / "font"
    font_db = QFontDatabase()
    for font in fonts:
        path = folder / font
        if path.exists():
            font_db.addApplicationFont(str(path))

    _LOADED = True

