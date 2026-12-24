"""Splash screen window."""

from __future__ import annotations

from typing import Optional

from PyQt5 import QtCore, QtGui, uic
from PyQt5.QtWidgets import QMainWindow

from ._ui_dir import ui_dir
from .fonts import ensure_fonts_loaded


class SplashScreenWindow(QMainWindow):
    """Splash screen wrapper around `splash_screen.ui`."""

    def __init__(self, parent: Optional[QMainWindow] = None):
        super().__init__(parent)
        ensure_fonts_loaded()

        root = ui_dir()
        prev_cwd = QtCore.QDir.currentPath()
        try:
            QtCore.QDir.setCurrent(str(root))
            uic.loadUi(str(root / "splash_screen.ui"), self)
        finally:
            QtCore.QDir.setCurrent(prev_cwd)

        self.setWindowFlags(QtCore.Qt.FramelessWindowHint | QtCore.Qt.Window)
        self.setAttribute(QtCore.Qt.WA_TranslucentBackground, True)

        icon_path = root / "img" / "logo.png"
        if icon_path.exists():
            self.setWindowIcon(QtGui.QIcon(str(icon_path)))

        if hasattr(self, "progressBar"):
            self.progressBar.setRange(0, 100)
            self.progressBar.setValue(0)

    def set_progress(self, value: int) -> None:
        if hasattr(self, "progressBar"):
            self.progressBar.setValue(max(0, min(100, int(value))))
