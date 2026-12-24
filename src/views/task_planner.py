"""Task planner window."""

from __future__ import annotations

from typing import Optional

from PyQt5 import QtCore, uic
from PyQt5.QtWidgets import QWidget, QListWidgetItem

from ..assistant import JarvisAssistant
from ._ui_dir import ui_dir
from .fonts import ensure_fonts_loaded


class TaskPlannerWindow(QWidget):
    def __init__(self, assistant: JarvisAssistant, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.assistant = assistant
        ensure_fonts_loaded()

        root = ui_dir()
        prev_cwd = QtCore.QDir.currentPath()
        try:
            QtCore.QDir.setCurrent(str(root))
            uic.loadUi(str(root / "task.ui"), self)
        finally:
            QtCore.QDir.setCurrent(prev_cwd)

        self.setWindowFlags(QtCore.Qt.Window)
        self._wire()
        self._reload()

    def _wire(self) -> None:
        if hasattr(self, "addButton"):
            self.addButton.clicked.connect(self._add_task)
        if hasattr(self, "taskLineEdit"):
            self.taskLineEdit.returnPressed.connect(self._add_task)
        if hasattr(self, "delete_2"):
            self.delete_2.clicked.connect(self._delete_selected)
        if hasattr(self, "saveButton"):
            self.saveButton.clicked.connect(self._save_all)
        if hasattr(self, "calendarWidget"):
            self.calendarWidget.selectionChanged.connect(self._reload)
        if hasattr(self, "tasksListWidget"):
            self.tasksListWidget.itemDoubleClicked.connect(self._toggle_completed)

    def _selected_date(self) -> str:
        if hasattr(self, "calendarWidget"):
            qdate = self.calendarWidget.selectedDate()
            return qdate.toString("yyyy-MM-dd")
        return QtCore.QDate.currentDate().toString("yyyy-MM-dd")

    def _reload(self) -> None:
        if not hasattr(self, "tasksListWidget"):
            return
        date = self._selected_date()
        rows = self.assistant.database.execute_query(
            "SELECT task, completed FROM tasks WHERE date = ? ORDER BY rowid DESC",
            (date,),
        )

        self.tasksListWidget.clear()
        for task, completed in rows:
            item = QListWidgetItem(str(task))
            item.setFlags(item.flags() | QtCore.Qt.ItemIsUserCheckable)
            item.setData(QtCore.Qt.UserRole, (str(task), date))
            is_done = str(completed).upper() == "YES"
            item.setCheckState(QtCore.Qt.Checked if is_done else QtCore.Qt.Unchecked)
            if is_done:
                font = item.font()
                font.setStrikeOut(True)
                item.setFont(font)
            self.tasksListWidget.addItem(item)

    def _add_task(self) -> None:
        if not hasattr(self, "taskLineEdit"):
            return
        task = self.taskLineEdit.text().strip()
        if not task:
            return
        date = self._selected_date()
        self.assistant.database.insert_task(task, date, completed="NO")
        self.taskLineEdit.setText("")
        try:
            self.assistant.sound_manager.play("success")
        except Exception:
            pass
        self._reload()

    def _current_item(self) -> Optional[QListWidgetItem]:
        if not hasattr(self, "tasksListWidget"):
            return None
        return self.tasksListWidget.currentItem()

    def _delete_selected(self) -> None:
        item = self._current_item()
        if not item:
            return
        task, date = item.data(QtCore.Qt.UserRole)
        self.assistant.database.delete_task(task, date)
        try:
            self.assistant.sound_manager.play("close")
        except Exception:
            pass
        self._reload()

    def _save_all(self) -> None:
        """Persist every checkbox."""
        for row in range(self.tasksListWidget.count()):
            item = self.tasksListWidget.item(row)
            task, date = item.data(QtCore.Qt.UserRole)
            state = "YES" if item.checkState() == QtCore.Qt.Checked else "NO"
            self.assistant.database.update_task_status(task, date, state)
        self.assistant.sound_manager.play("success")
        self._reload()

    def _toggle_completed(self, item: QListWidgetItem) -> None:
        done = item.checkState() == QtCore.Qt.Checked
        item.setCheckState(QtCore.Qt.Unchecked if done else QtCore.Qt.Checked)
        self._save_all()
