#!/usr/bin/env python3
"""Jarvis Desktop Assistant entry point."""

import signal
import sys
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent

from dotenv import load_dotenv
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QIcon
from PyQt5.QtWidgets import QApplication

from src.assistant import JarvisAssistant
from src.views.fonts import ensure_fonts_loaded
from src.views.main import JarvisMainWindow
from src.views.settings import SettingsWindow
from src.views.splash_screen import SplashScreenWindow


class JarvisApp:
    """Owns the Qt application and keeps the windows alive."""

    def __init__(self):
        QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
        QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
        self.app = QApplication(sys.argv)
        self.app.setApplicationName("Jarvis Assistant")
        ensure_fonts_loaded()
        icon = ROOT / "src" / "ui" / "img" / "logo.png"
        self.app.setWindowIcon(QIcon(str(icon)))
        self.assistant = None
        self.window = None
        self.settings_window = None

    def run(self) -> int:
        splash = SplashScreenWindow()
        splash.show()
        splash.set_progress(20)
        self.app.processEvents()

        self.assistant = JarvisAssistant()
        self.app.aboutToQuit.connect(self.assistant.stop)
        self.assistant.sound_manager.play("start_up")
        splash.set_progress(70)
        self.app.processEvents()

        if self.assistant.settings.is_configured():
            self.show_main()
        else:
            self.show_onboarding()
        splash.set_progress(100)
        splash.close()

        # Let Python handle Ctrl+C while Qt's event loop runs.
        signal.signal(signal.SIGINT, lambda *_: self.app.quit())
        heartbeat = QTimer()
        heartbeat.timeout.connect(lambda: None)
        heartbeat.start(200)
        return self.app.exec_()

    def show_main(self) -> None:
        self.window = JarvisMainWindow(self.assistant)
        self.window.showMaximized()
        self.assistant.start()

    def show_onboarding(self) -> None:
        self.settings_window = SettingsWindow(self.assistant, require_completion=True)
        self.settings_window.saved.connect(lambda: QTimer.singleShot(0, self.show_main))
        self.settings_window.show()
        threading.Thread(
            target=self.assistant.speech_engine.speak,
            args=("Please complete the settings form to proceed.",), daemon=True,
        ).start()


def main() -> None:
    load_dotenv(ROOT / ".env")
    sys.exit(JarvisApp().run())


if __name__ == "__main__":
    main()
