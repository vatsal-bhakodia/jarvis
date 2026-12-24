"""Qt implementation of the UI bridge: marshals worker-thread calls to the GUI thread."""

import threading
from pathlib import Path
from typing import Callable, Optional

from PyQt5 import QtCore
from PyQt5.QtWidgets import QApplication, QFileDialog

from ..ui_bridge import NullUI


class QtBridge(QtCore.QObject, NullUI):
    _invoke = QtCore.pyqtSignal(object)

    def __init__(self, window):
        super().__init__(window)
        self.window = window
        self._invoke.connect(lambda action: action())  # queued when emitted off-thread

    def _post(self, action: Callable[[], None]) -> None:
        self._invoke.emit(action)

    def _call(self, action: Callable):
        """Run on the GUI thread and wait for the result."""
        if QtCore.QThread.currentThread() is self.thread():
            return action()
        done, result = threading.Event(), []

        def run():
            try:
                result.append(action())
            finally:
                done.set()

        self._post(run)
        done.wait()
        return result[0] if result else None

    def message(self, role, text):
        self._post(lambda: self.window.append_message(role, text))

    def clear_chat(self):
        self._post(self.window.chatbox.clear)

    def show_window(self, name):
        self._post(lambda: self.window.open_window(name))

    def show_news(self, articles):
        self._post(lambda: self.window.show_news(articles))

    def show_headline(self, index):
        self._post(lambda: self.window.news_window and self.window.news_window.show_index(index))

    def close_news(self):
        self._post(lambda: self.window.news_window and self.window.news_window.close())

    def choose_file(self, title, file_filter) -> Optional[Path]:
        path = self._call(lambda: QFileDialog.getOpenFileName(self.window, title, "", file_filter)[0])
        return Path(path) if path else None

    def choose_directory(self, title) -> Optional[Path]:
        path = self._call(lambda: QFileDialog.getExistingDirectory(self.window, title))
        return Path(path) if path else None

    def quit(self):
        self._post(QApplication.quit)
