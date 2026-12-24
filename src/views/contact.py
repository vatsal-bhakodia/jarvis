"""Contacts window."""

from __future__ import annotations

from typing import Optional, Tuple

from PyQt5 import QtCore, QtGui, uic
from PyQt5.QtWidgets import QWidget, QTableWidgetItem, QPushButton, QMessageBox, QTableWidget

from ..assistant import JarvisAssistant
from ._ui_dir import ui_dir
from .fonts import ensure_fonts_loaded


class ContactsWindow(QWidget):
    def __init__(self, assistant: JarvisAssistant, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.assistant = assistant
        ensure_fonts_loaded()

        root = ui_dir()
        prev_cwd = QtCore.QDir.currentPath()
        try:
            QtCore.QDir.setCurrent(str(root))
            uic.loadUi(str(root / "contacts.ui"), self)
        finally:
            QtCore.QDir.setCurrent(prev_cwd)

        self.setWindowFlags(QtCore.Qt.FramelessWindowHint | QtCore.Qt.Window)
        self.setAttribute(QtCore.Qt.WA_TranslucentBackground, True)

        icon_path = root / "img" / "logo.png"
        if icon_path.exists():
            self.setWindowIcon(QtGui.QIcon(str(icon_path)))

        self._install_close_button()
        if hasattr(self, "table"):
            self.table.setEditTriggers(QTableWidget.NoEditTriggers)

        self._table_name = "contacts"
        self._wire()
        self._apply_table_mode()
        self._show_list_page()
        self._reload_table()

    def _install_close_button(self) -> None:
        parent = self.Main if hasattr(self, "Main") else self
        self._close_btn = QPushButton(parent)
        self._close_btn.setObjectName("contacts_close")
        self._close_btn.setFixedSize(40, 40)
        self._close_btn.setCursor(QtCore.Qt.PointingHandCursor)

        icon_path = ui_dir() / "img" / "cross.png"
        if icon_path.exists():
            self._close_btn.setIcon(QtGui.QIcon(str(icon_path)))
            self._close_btn.setIconSize(QtCore.QSize(22, 22))
        self._close_btn.setToolTip("Close")
        self._close_btn.setStyleSheet(
            "QPushButton{border:none;border-radius:20px;background-color:rgba(255,255,255,10);}"
            "QPushButton:hover{background-color:rgba(255,59,48,60);}"
            "QPushButton:pressed{background-color:rgba(255,59,48,85);}"
        )
        self._close_btn.clicked.connect(self.close)
        self._position_close_button()
        self._close_btn.raise_()

    def _position_close_button(self) -> None:
        parent = self._close_btn.parentWidget()
        if parent is None:
            return
        margin = 14
        x = parent.width() - self._close_btn.width() - margin
        y = margin
        self._close_btn.move(max(margin, x), max(margin, y))

    def resizeEvent(self, event: QtGui.QResizeEvent) -> None:  # type: ignore[name-defined]
        super().resizeEvent(event)
        try:
            self._position_close_button()
        except Exception:
            pass

    def _wire(self) -> None:
        if hasattr(self, "add_menu"):
            self.add_menu.clicked.connect(self._show_add_page)
        if hasattr(self, "back"):
            self.back.clicked.connect(self._show_list_page)
        if hasattr(self, "back_2"):
            self.back_2.clicked.connect(self._show_list_page)
        if hasattr(self, "edit"):
            self.edit.clicked.connect(self._show_edit_page_for_selected)
        if hasattr(self, "add_new"):
            self.add_new.clicked.connect(self._add_new)
        if hasattr(self, "save"):
            self.save.clicked.connect(self._save_edit)
        if hasattr(self, "delete_2"):
            self.delete_2.clicked.connect(self._delete_selected)
        if hasattr(self, "tableChange"):
            self.tableChange.clicked.connect(self._toggle_table)
        if hasattr(self, "searchType"):
            self.searchType.textChanged.connect(self._apply_filter)

    def _show_list_page(self) -> None:
        if hasattr(self, "stackedWidget"):
            self.stackedWidget.setCurrentIndex(0)
        self._reload_table()

    def _show_add_page(self) -> None:
        if hasattr(self, "stackedWidget"):
            self.stackedWidget.setCurrentIndex(1)
        if hasattr(self, "name"):
            self.name.setText("")
        if hasattr(self, "phone_no"):
            self.phone_no.setText("")

    def _show_edit_page(self, name: str, value: str) -> None:
        if hasattr(self, "stackedWidget"):
            self.stackedWidget.setCurrentIndex(2)
        if hasattr(self, "name_2"):
            self.name_2.setText(name)
        if hasattr(self, "phone_no_2"):
            self.phone_no_2.setText(value)

    def _toggle_table(self) -> None:
        self._table_name = "groups" if self._table_name == "contacts" else "contacts"
        self._apply_table_mode()
        self._show_list_page()

    def _apply_table_mode(self) -> None:
        groups = self._table_name == "groups"
        if hasattr(self, "table"):
            self.table.setColumnCount(1)  # numbers are only shown on the edit page
            self.table.setHorizontalHeaderLabels(["Group Names" if groups else "Contact Names"])
            self.table.horizontalHeader().setStretchLastSection(True)
        if hasattr(self, "tableChange"):
            icon = "group.png" if groups else "person.png"
            self.tableChange.setIcon(QtGui.QIcon(str(ui_dir() / "img" / icon)))
        for name in ("phone_no", "phone_no_2"):
            field = getattr(self, name, None)
            if field is None:
                continue
            field.setPlaceholderText("Group ID" if groups else "Phone Number")
            field.setMaxLength(22 if groups else 15)
            # QIntValidator would reject most 10 digit numbers (32-bit limit).
            digits = QtGui.QRegularExpressionValidator(QtCore.QRegularExpression(r"\+?\d*"), field)
            field.setValidator(None if groups else digits)

    def _reload_table(self) -> None:
        if not hasattr(self, "table"):
            return

        rows = self.assistant.database.get_contacts(table=self._table_name)

        self.table.clearContents()
        if self.table.columnCount() < 1:
            self.table.setColumnCount(1)
        self.table.setRowCount(len(rows))

        for r, (name, value) in enumerate(rows):
            item = QTableWidgetItem(str(name))
            item.setData(QtCore.Qt.UserRole, str(value))
            self.table.setItem(r, 0, item)

        self._apply_filter()

    def _apply_filter(self) -> None:
        if not (hasattr(self, "table") and hasattr(self, "searchType")):
            return
        needle = self.searchType.text().strip().lower()
        for r in range(self.table.rowCount()):
            item = self.table.item(r, 0)
            text = (item.text() if item else "").lower()
            self.table.setRowHidden(r, bool(needle) and needle not in text)

    def _get_selected(self) -> Optional[Tuple[str, str]]:
        if not hasattr(self, "table"):
            return None
        sel = self.table.currentRow()
        if sel < 0:
            return None
        item = self.table.item(sel, 0)
        if not item:
            return None
        name = item.text()
        value = item.data(QtCore.Qt.UserRole) or ""
        return str(name), str(value)

    def _show_edit_page_for_selected(self) -> None:
        selected = self._get_selected()
        if not selected:
            return
        name, value = selected
        self._editing_old_name = name
        self._show_edit_page(name, value)

    def _add_new(self) -> None:
        name = self.name.text().strip() if hasattr(self, "name") else ""
        value = self.phone_no.text().strip() if hasattr(self, "phone_no") else ""
        if not (name and value):
            return
        if self.assistant.database.contact_exists(name, table=self._table_name):
            QMessageBox.warning(self, "Warning", f"{name} is already saved.")
            return
        self.assistant.database.insert_contact(name, value, table=self._table_name)
        try:
            self.assistant.sound_manager.play("success")
        except Exception:
            pass
        self._show_list_page()

    def _save_edit(self) -> None:
        if not hasattr(self, "_editing_old_name"):
            return
        old_name = getattr(self, "_editing_old_name")
        name = self.name_2.text().strip() if hasattr(self, "name_2") else ""
        value = self.phone_no_2.text().strip() if hasattr(self, "phone_no_2") else ""
        if not (name and value):
            return
        if name.lower() != old_name.lower() and \
                self.assistant.database.contact_exists(name, table=self._table_name):
            QMessageBox.warning(self, "Warning", f"{name} is already saved.")
            return
        self.assistant.database.update_contact(name, value, old_name, table=self._table_name)
        try:
            self.assistant.sound_manager.play("success")
        except Exception:
            pass
        self._show_list_page()

    def _delete_selected(self) -> None:
        if self.stackedWidget.currentIndex() == 2:
            name = self._editing_old_name
        elif selected := self._get_selected():
            name = selected[0]
        else:
            return
        self.assistant.database.delete_contact(name, table=self._table_name)
        try:
            self.assistant.sound_manager.play("close")
        except Exception:
            pass
        self._show_list_page()
