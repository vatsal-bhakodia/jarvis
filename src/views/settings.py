"""Settings window."""

from __future__ import annotations

from typing import Optional

from PyQt5 import QtCore, QtGui, uic
from PyQt5.QtWidgets import QWidget, QMessageBox

from ..assistant import JarvisAssistant
from ._ui_dir import ui_dir
from .fonts import ensure_fonts_loaded


class SettingsWindow(QWidget):
    saved = QtCore.pyqtSignal()

    def __init__(
        self,
        assistant: JarvisAssistant,
        parent: Optional[QWidget] = None,
        *,
        require_completion: bool = False,
    ):
        super().__init__(parent)
        self.assistant = assistant
        self.require_completion = require_completion
        self._allow_close = False
        ensure_fonts_loaded()

        root = ui_dir()
        prev_cwd = QtCore.QDir.currentPath()
        try:
            QtCore.QDir.setCurrent(str(root))
            uic.loadUi(str(root / "settings.ui"), self)
        finally:
            QtCore.QDir.setCurrent(prev_cwd)

        self.setWindowFlags(QtCore.Qt.FramelessWindowHint | QtCore.Qt.Window)
        self.setAttribute(QtCore.Qt.WA_TranslucentBackground, True)

        icon_path = root / "img" / "logo.png"
        if icon_path.exists():
            self.setWindowIcon(QtGui.QIcon(str(icon_path)))

        if hasattr(self, "age_edit"):
            self.age_edit.setValidator(QtGui.QIntValidator(1, 120, self))
        self._voice_names = self.assistant.speech_engine.get_voice_list()
        self._init_controls()
        self._load_from_settings()
        self._wire()

        if self.require_completion:
            self.setWindowModality(QtCore.Qt.ApplicationModal)
            if hasattr(self, "heading"):
                self.heading.setText("Fill out data to continue")

    def _init_controls(self) -> None:
        if hasattr(self, "speed_slider"):
            self.speed_slider.setMinimum(150)
            self.speed_slider.setMaximum(300)

        if hasattr(self, "voice_list"):
            self.voice_list.clear()
            self.voice_list.addItems(self._voice_names)
            if not self._voice_names:
                self.voice_list.setEnabled(False)

        self._mic_device_indices = []
        if hasattr(self, "mic_list"):
            self.mic_list.clear()
            self.mic_list.addItem("Default Microphone")
            self._mic_device_indices.append(None)
            try:
                from pyaudio import PyAudio

                p = PyAudio()
                try:
                    numdevices = int(p.get_device_count())
                    for device_index in range(numdevices):
                        dev = p.get_device_info_by_index(device_index)
                        if int(dev.get("maxInputChannels", 0)) <= 0:
                            continue

                        name = str(dev.get("name", f"Mic {device_index}"))
                        host_api_index = int(dev.get("hostApi", -1))
                        host_api_name = ""
                        try:
                            if host_api_index >= 0:
                                host_api = p.get_host_api_info_by_index(host_api_index)
                                host_api_name = str(host_api.get("name", ""))
                        except Exception:
                            host_api_name = ""

                        label = name if not host_api_name else f"{name} ({host_api_name})"
                        self.mic_list.addItem(label)

                        # IMPORTANT: store the *global* PortAudio device index.
                        self._mic_device_indices.append(int(dev.get("index", device_index)))
                finally:
                    try:
                        p.terminate()
                    except Exception:
                        pass
            except Exception:
                pass

    def _wire(self) -> None:
        if hasattr(self, "quit"):
            if self.require_completion:
                self.quit.clicked.connect(QtCore.QCoreApplication.quit)
            else:
                self.quit.clicked.connect(self.close)
        if hasattr(self, "save_bt"):
            self.save_bt.clicked.connect(self._save)
        if hasattr(self, "links"):
            self.links.clicked.connect(self._toggle_social)
        if hasattr(self, "check_male") and hasattr(self, "check_female"):
            self.check_male.stateChanged.connect(self._sync_gender_checks)
            self.check_female.stateChanged.connect(self._sync_gender_checks)

        self._links_shown = False
        root = ui_dir()
        self._link_icon = QtGui.QIcon(str(root / "img" / "link.png"))
        self._back_icon = QtGui.QIcon(str(root / "img" / "back.png"))
        if hasattr(self, "links") and not self._link_icon.isNull():
            self.links.setIcon(self._link_icon)

    def _sync_gender_checks(self) -> None:
        if not (hasattr(self, "check_male") and hasattr(self, "check_female")):
            return
        if self.check_male.isChecked():
            self.check_female.setChecked(False)
        elif self.check_female.isChecked():
            self.check_male.setChecked(False)

    def _toggle_social(self) -> None:
        if not hasattr(self, "stackedWidget"):
            return
        self._links_shown = not self._links_shown
        self.stackedWidget.setCurrentIndex(1 if self._links_shown else 0)
        if hasattr(self, "heading"):
            self.heading.setText("Social Handles" if self._links_shown else "SETTINGS")
        if hasattr(self, "links"):
            self.links.setIcon(self._back_icon if self._links_shown else self._link_icon)

    def _load_from_settings(self) -> None:
        s = self.assistant.settings

        if hasattr(self, "name_edit"):
            self.name_edit.setText(s.username)
        if hasattr(self, "age_edit"):
            self.age_edit.setText(str(s.age))

        if hasattr(self, "check_male") and hasattr(self, "check_female"):
            if s.gender.lower() == "female":
                self.check_female.setChecked(True)
            elif s.gender.lower() == "male":
                self.check_male.setChecked(True)

        if hasattr(self, "speed_slider"):
            try:
                self.speed_slider.setValue(int(s.speed))
            except Exception:
                pass

        if hasattr(self, "mic_list"):
            try:
                stored = int(s.mic_index)
            except Exception:
                stored = -1

            idx = 0
            if self._mic_device_indices:
                for i, dev_idx in enumerate(self._mic_device_indices):
                    if dev_idx is None and stored < 0:
                        idx = i
                        break
                    if dev_idx == stored:
                        idx = i
                        break
            self.mic_list.setCurrentIndex(idx)

        if hasattr(self, "voice_list") and self._voice_names:
            try:
                voice_id = int(s.voice_id)
                if 0 <= voice_id < len(self._voice_names):
                    self.voice_list.setCurrentIndex(voice_id)
            except Exception:
                pass

        handles = s.social_handles or {}
        if hasattr(self, "youtube_handle"):
            self.youtube_handle.setText(handles.get("youtube", ""))
        if hasattr(self, "instagram_handle"):
            self.instagram_handle.setText(handles.get("instagram", ""))
        if hasattr(self, "twitter_handle"):
            self.twitter_handle.setText(handles.get("twitter", ""))

    def _save(self) -> None:
        name = self.name_edit.text().strip() if hasattr(self, "name_edit") else ""
        age = self.age_edit.text().strip() if hasattr(self, "age_edit") else ""

        gender = ""
        if hasattr(self, "check_male") and self.check_male.isChecked():
            gender = "male"
        if hasattr(self, "check_female") and self.check_female.isChecked():
            gender = "female"

        if not (name and age and gender):
            self.assistant.sound_manager.play("error")
            QMessageBox.warning(self, "Incomplete", "Please fill in name, age and gender.")
            return

        mic_index = int(self.assistant.settings.mic_index)
        if hasattr(self, "mic_list"):
            sel = int(self.mic_list.currentIndex())
            dev_idx = None
            if self._mic_device_indices and sel < len(self._mic_device_indices):
                dev_idx = self._mic_device_indices[sel]
            mic_index = int(dev_idx) if dev_idx is not None else -1

        voice_id = int(self.assistant.settings.voice_id)
        if hasattr(self, "voice_list") and self._voice_names and self.voice_list.isEnabled():
            voice_id = int(self.voice_list.currentIndex())

        speed = int(self.assistant.settings.speed)
        if hasattr(self, "speed_slider"):
            speed = int(self.speed_slider.value())

        social = {
            "youtube": self.youtube_handle.text().strip() if hasattr(self, "youtube_handle") else "",
            "instagram": self.instagram_handle.text().strip() if hasattr(self, "instagram_handle") else "",
            "twitter": self.twitter_handle.text().strip() if hasattr(self, "twitter_handle") else "",
        }

        self.assistant.settings.update(
            {
                "name": name,
                "age": age,
                "gender": gender,
                "mic": mic_index,
                "voice_id": voice_id,
                "speed": speed,
                "social_handle": social,
            }
        )
        self.assistant.update_settings()

        try:
            self.assistant.sound_manager.play("success")
        except Exception:
            pass

        self._allow_close = True
        self.saved.emit()
        self.close()

    def showEvent(self, event: QtGui.QShowEvent) -> None:  # type: ignore[name-defined]
        self._load_from_settings()  # discard edits abandoned last time
        super().showEvent(event)

    def closeEvent(self, event: QtGui.QCloseEvent) -> None:  # type: ignore[name-defined]
        if self.require_completion and not self._allow_close and not self.assistant.settings.is_configured():
            try:
                self.assistant.speech_engine.speak("Please complete the settings form to proceed.")
            except Exception:
                pass
            event.ignore()
            return
        super().closeEvent(event)
