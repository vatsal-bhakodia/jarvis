"""Choose AI provider, model, API key and listening mode."""

import os
import threading

from dotenv import set_key
from PyQt5 import QtCore
from PyQt5.QtWidgets import (QComboBox, QDialog, QDialogButtonBox, QFormLayout, QLabel, QLineEdit,
                             QPushButton)

from ..ai import AIError
from ..config.paths import project_root
from ..core.addressing import OPEN, WAKE


class AISettingsDialog(QDialog):
    models_ready = QtCore.pyqtSignal(str, object, str)  # provider, models, error

    def __init__(self, assistant, parent=None, env_path=None):
        super().__init__(parent)
        self.assistant = assistant
        self.env_path = env_path or project_root() / ".env"
        self.setWindowTitle("AI settings")
        self.setMinimumWidth(460)

        self.provider = QComboBox()
        for name, provider in assistant.ai.providers.items():
            self.provider.addItem(provider.label, name)
        self.api_key = QLineEdit()
        self.api_key.setEchoMode(QLineEdit.Password)
        self.model = QComboBox()
        self.model.setEditable(True)
        refresh = QPushButton("Load models")
        self.mode = QComboBox()
        self.mode.addItem("Only when I say Jarvis", WAKE)
        self.mode.addItem("Everything it hears", OPEN)
        self.speech = QComboBox()
        self.speech.addItem("On this computer (private)", "local")
        self.speech.addItem("Google (audio is sent online)", "google")
        self.whisper = QComboBox()
        for label, name in (("base: fastest", "base"), ("small: balanced", "small"),
                            ("medium: most accurate, slower", "medium")):
            self.whisper.addItem(label, name)
        self.status = QLabel()
        self.status.setWordWrap(True)
        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)

        layout = QFormLayout(self)
        layout.addRow("Provider", self.provider)
        layout.addRow("API key", self.api_key)
        layout.addRow("Model", self.model)
        layout.addRow("", refresh)
        layout.addRow("Respond", self.mode)
        layout.addRow("Speech recognition", self.speech)
        layout.addRow("Local speech model", self.whisper)
        layout.addRow(self.status)
        layout.addRow(buttons)

        self.provider.currentIndexChanged.connect(self._provider_changed)
        refresh.clicked.connect(self._load_models)
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        self.models_ready.connect(self._show_models)

    def showEvent(self, event):
        self.provider.setCurrentIndex(self.provider.findData(self.assistant.ai.provider.name))
        self.mode.setCurrentIndex(self.mode.findData(self.assistant.listen_mode))
        settings = self.assistant.settings
        self.speech.setCurrentIndex(max(0, self.speech.findData(settings.get("speech_engine"))))
        self.whisper.setCurrentIndex(max(0, self.whisper.findData(settings.get("whisper_model") or "small")))
        self._provider_changed()
        super().showEvent(event)

    def _current(self):
        return self.assistant.ai.providers[self.provider.currentData()]

    def _provider_changed(self):
        provider = self._current()
        self.api_key.clear()
        self.api_key.setEnabled(bool(provider.key_env))
        self.api_key.setPlaceholderText(
            "not needed" if not provider.key_env
            else "saved; leave blank to keep" if provider.api_key else "paste key")
        self.model.clear()
        self.model.setCurrentText(self.assistant.ai.model_for(provider))
        self.status.clear()

    def _apply_key(self):
        provider, key = self._current(), self.api_key.text().strip()
        if not (provider.key_env and key):
            return
        self.env_path.touch(mode=0o600, exist_ok=True)
        set_key(str(self.env_path), provider.key_env, key)
        os.environ[provider.key_env] = key

    def _load_models(self):
        self._apply_key()
        name = self.provider.currentData()
        self.status.setText("Loading models...")

        def fetch():
            try:
                models, error = self.assistant.ai.list_models(name), ""
            except AIError as e:
                models, error = [], str(e)
            try:
                self.models_ready.emit(name, models, error)
            except RuntimeError:  # dialog destroyed
                pass

        threading.Thread(target=fetch, daemon=True).start()

    def _show_models(self, name, models, error):
        if name != self.provider.currentData():
            return
        current = self.model.currentText()
        self.model.clear()
        self.model.addItems(models)
        self.model.setCurrentText(current or (models[0] if models else ""))
        self.status.setText(error or f"{len(models)} models available.")

    def _save(self):
        self._apply_key()
        self.assistant.ai.select(self.provider.currentData(), self.model.currentText().strip())
        self.assistant.settings.set("listen_mode", self.mode.currentData())
        self.assistant.settings.update(
            {"speech_engine": self.speech.currentData(), "whisper_model": self.whisper.currentData()})
        self.accept()
