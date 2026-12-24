"""News window: one headline and picture at a time."""

from PyQt5 import QtCore, QtGui, uic
from PyQt5.QtWidgets import QWidget

from ._ui_dir import ui_dir


class NewsWindow(QWidget):
    def __init__(self, articles, parent=None):
        super().__init__(parent)
        uic.loadUi(str(ui_dir() / "news.ui"), self)
        self.setWindowFlags(QtCore.Qt.Window)
        self.setWindowTitle("News")
        self.resize(600, 500)
        self.image.setMinimumSize(1, 1)
        self.articles = articles
        self._pixmap = QtGui.QPixmap()
        self.show_index(0)

    def show_index(self, index: int) -> None:
        if not 0 <= index < len(self.articles):
            return
        title, data = self.articles[index]
        pixmap = QtGui.QPixmap()
        if not (data and pixmap.loadFromData(data)):
            pixmap = QtGui.QPixmap(str(ui_dir() / "img" / "error.png"))
        self._pixmap = pixmap
        self.headline.setText(title)
        self._scale()

    def _scale(self) -> None:
        if not self._pixmap.isNull():
            self.image.setPixmap(self._pixmap.scaled(
                self.image.size(), QtCore.Qt.KeepAspectRatio, QtCore.Qt.SmoothTransformation))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._scale()
