"""Main application window."""

from __future__ import annotations

import datetime
import html
import threading
from typing import Optional

import numpy as np
import pyqtgraph as pg
from PyQt5 import QtCore, QtGui, uic
from PyQt5.QtCore import QTimer
from PyQt5.QtWidgets import QApplication, QMainWindow, QPushButton, QSizeGrip

from ..assistant import JarvisAssistant
from ._ui_dir import ui_dir
from .ai_settings import AISettingsDialog
from .bridge import QtBridge
from .news import NewsWindow
from .fonts import ensure_fonts_loaded
from .settings import SettingsWindow
from .contact import ContactsWindow
from .task_planner import TaskPlannerWindow


class JarvisMainWindow(QMainWindow):
    weather_ready = QtCore.pyqtSignal(object)

    def __init__(self, assistant: JarvisAssistant):
        super().__init__()
        self.assistant = assistant
        ensure_fonts_loaded()

        root = ui_dir()
        prev_cwd = QtCore.QDir.currentPath()
        try:
            QtCore.QDir.setCurrent(str(root))
            uic.loadUi(str(root / "main.ui"), self)
        finally:
            QtCore.QDir.setCurrent(prev_cwd)

        self.setWindowFlags(QtCore.Qt.FramelessWindowHint | QtCore.Qt.Window)

        icon_path = root / "img" / "logo.png"
        if icon_path.exists():
            self.setWindowIcon(QtGui.QIcon(str(icon_path)))

        self._drag_pos: Optional[QtCore.QPoint] = None
        self._settings_window: Optional[SettingsWindow] = None
        self._contacts_window: Optional[ContactsWindow] = None
        self._task_window: Optional[TaskPlannerWindow] = None

        self.chatbox.setReadOnly(True)
        self._add_ai_button()
        self.send.clicked.connect(self._send_typed_message)
        self.type_msg.returnPressed.connect(self._send_typed_message)

        self.news_window: Optional[NewsWindow] = None
        self._ai_window: Optional[AISettingsDialog] = None
        self.assistant.ui = QtBridge(self)

        self._wire_titlebar_buttons()
        self._wire_navigation_buttons()
        self._setup_gifs()
        self._setup_visualizer()

        self.weather_ready.connect(self._show_weather)
        self._setup_timers()
        self._safe_weather_update()
        self._safe_resource_update()
        self._update_listening_status()
        self._update_clock()

        if hasattr(self, "grip"):
            try:
                QSizeGrip(self.grip)
            except Exception:
                pass

    def _add_ai_button(self) -> None:
        button = QPushButton("AI", self)
        button.setToolTip("AI settings")
        button.setCursor(QtCore.Qt.PointingHandCursor)
        button.setStyleSheet("QPushButton{color:#00ddff;background:transparent;border:1px solid #00ddff;"
                             "border-radius:6px;padding:4px 10px;}")
        button.clicked.connect(self._open_ai_settings)
        self._ai_button = button

    def resizeEvent(self, event: QtGui.QResizeEvent) -> None:
        super().resizeEvent(event)
        if hasattr(self, "_ai_button"):
            self._ai_button.move(12, self.height() - self._ai_button.height() - 12)
            self._ai_button.raise_()

    def _wire_titlebar_buttons(self) -> None:
        if hasattr(self, "exit"):
            self.exit.clicked.connect(self.close)
        if hasattr(self, "minimise"):
            self.minimise.clicked.connect(self.showMinimized)
        if hasattr(self, "maximise"):
            self.maximise.clicked.connect(self._toggle_max_restore)

    def _toggle_max_restore(self) -> None:
        if self.isMaximized():
            self.showNormal()
        else:
            self.showMaximized()

    def _wire_navigation_buttons(self) -> None:
        if hasattr(self, "setting"):
            self.setting.clicked.connect(self._open_settings)
        if hasattr(self, "contacts"):
            self.contacts.clicked.connect(self._open_contacts)
        if hasattr(self, "task"):
            self.task.clicked.connect(self._open_tasks)

    def _setup_gifs(self) -> None:
        root = ui_dir()
        if hasattr(self, "ai"):
            gif = root / "img" / "ai.gif"
            if gif.exists():
                self._ai_movie = QtGui.QMovie(str(gif))
                self.ai.setMovie(self._ai_movie)
                self._ai_movie.start()

        if hasattr(self, "dots"):
            gif = root / "img" / "loader.gif"
            if gif.exists():
                self._dots_movie = QtGui.QMovie(str(gif))
                self.dots.setMovie(self._dots_movie)
                self._dots_movie.start()

    def _open_settings(self) -> None:
        if self._settings_window is None:
            self._settings_window = SettingsWindow(self.assistant, parent=self)
            self._settings_window.saved.connect(self._on_settings_saved)
        self._settings_window.show()
        self._settings_window.raise_()
        self._settings_window.activateWindow()

    def _on_settings_saved(self) -> None:
        self._restart_visualizer_stream()

    def _open_contacts(self) -> None:
        if self._contacts_window is None:
            self._contacts_window = ContactsWindow(self.assistant, parent=self)
        self._contacts_window.show()
        self._contacts_window.raise_()
        self._contacts_window.activateWindow()

    def _open_tasks(self) -> None:
        if self._task_window is None:
            self._task_window = TaskPlannerWindow(self.assistant, parent=self)
        self._task_window.show()
        self._task_window.raise_()
        self._task_window.activateWindow()

    def _setup_timers(self) -> None:
        self._ui_timer = QTimer(self)
        self._ui_timer.timeout.connect(self._update_listening_status)
        self._ui_timer.timeout.connect(self._safe_resource_update)
        self._ui_timer.timeout.connect(self._update_clock)
        self._ui_timer.start(1000)

        self._weather_timer = QTimer(self)
        self._weather_timer.timeout.connect(self._safe_weather_update)
        self._weather_timer.start(60 * 60 * 1000)

        if hasattr(self, "refresh"):
            self.refresh.clicked.connect(self._safe_weather_update)

    def append_message(self, role: str, text: str) -> None:
        label = "You" if role == "user" else "Jarvis"
        self.chatbox.append(
            f"<span style='color:#00ddff;'>{label}:</span> {html.escape(text)}")

    def _send_typed_message(self) -> None:
        text = self.type_msg.text().strip()
        if not text:
            return
        self.type_msg.clear()
        self.assistant.submit(text, typed=True)

    def open_window(self, name: str) -> None:
        {"settings": self._open_settings, "contacts": self._open_contacts,
         "tasks": self._open_tasks, "ai": self._open_ai_settings}[name]()

    def _open_ai_settings(self) -> None:
        if self._ai_window is None:
            self._ai_window = AISettingsDialog(self.assistant, parent=self)
        self._ai_window.show()
        self._ai_window.raise_()
        self._ai_window.activateWindow()

    def show_news(self, articles) -> None:
        self.news_window = NewsWindow(articles, parent=self)
        self.news_window.show()

    def _update_clock(self) -> None:
        now = datetime.datetime.now()
        if hasattr(self, "timeLabel"):
            self.timeLabel.setText(now.strftime("%I:%M %p"))
        if hasattr(self, "dateLabel"):
            self.dateLabel.setText(now.strftime("%A\n%d %b %Y"))

    def _update_listening_status(self) -> None:
        if hasattr(self, "lis_rec"):
            self.lis_rec.setText(self.assistant.get_listening_status())

    def _safe_resource_update(self) -> None:
        try:
            import psutil

            cpu_usage = psutil.cpu_percent()
            ram_usage = psutil.virtual_memory().percent
            if hasattr(self, "cpu_usage"):
                self.cpu_usage.setText(f"CPU: {cpu_usage}%")
            if hasattr(self, "cpu_pie"):
                self._set_ring(self.cpu_pie, cpu_usage, 130, "rgba(0, 255, 242, 255)", "rgba(0, 162, 177, 255)")
            if hasattr(self, "ram_pie"):
                self._set_ring(self.ram_pie, ram_usage, 85, "rgba(255, 255, 255, 255)", "rgba(0, 0, 0, 255)")
            if hasattr(self, "ram_usage"):
                self.ram_usage.setText(f"RAM: {ram_usage}%")
        except Exception:
            return

    @staticmethod
    def _set_ring(widget, value: float, radius: int, color: str, track: str) -> None:
        """Circular progress drawn with a conical gradient."""
        stop = max(0.001, min(1.0, (100 - value) / 100))
        widget.setStyleSheet(
            f"QFrame{{border-radius: {radius}px; background-color: qconicalgradient("
            f"cx:0.5, cy:0.5, angle:90, stop:{stop - 0.001:.3f} {track}, stop:{stop:.3f} {color});}}")

    def changeEvent(self, event: QtCore.QEvent) -> None:
        if event.type() == QtCore.QEvent.WindowStateChange and hasattr(self, "maximise"):
            icon = "restore.png" if self.isMaximized() else "maximize.png"
            self.maximise.setIcon(QtGui.QIcon(str(ui_dir() / "img" / icon)))
        super().changeEvent(event)

    def _safe_weather_update(self) -> None:
        def fetch():
            service = self.assistant.weather_service
            city = service.get_location()
            weather = service.get_weather(city) if city else None
            try:
                self.weather_ready.emit(weather)
            except RuntimeError:  # window already destroyed
                pass

        threading.Thread(target=fetch, daemon=True).start()

    def _show_weather(self, weather) -> None:
        img = ui_dir() / "img"
        if weather:
            icon = img / "weather" / f"{weather.icon}.png"
            text, temp = weather.description.title(), f"{weather.temp}°C"
        else:
            icon, text, temp = img / "noInternet.png", "Unavailable", ""
        if hasattr(self, "temp"):
            self.temp.setText(temp)
        if hasattr(self, "weatherdesc"):
            self.weatherdesc.setText(text)
        if hasattr(self, "weatherIcon"):
            self.weatherIcon.setPixmap(QtGui.QPixmap(str(icon)))
        if hasattr(self, "refresh"):
            self.refresh.setVisible(not weather)

    def _setup_visualizer(self) -> None:
        self._viz_enabled = False
        self._pyaudio = None
        self._audio_stream = None
        self._viz_timer = None

        if not hasattr(self, "graphicsView"):
            return

        try:
            self.traces = {}
            self.CHUNK = 1024 * 2
            self._x = np.arange(0, 2 * self.CHUNK, 2)

            self.graphicsView.setBackground(None)
            plot = self.graphicsView.getPlotItem()
            plot.hideAxis("bottom")
            plot.hideAxis("left")
            self.graphicsView.setMouseEnabled(x=False, y=False)
            self.graphicsView.setMenuEnabled(False)
            self.graphicsView.showGrid(x=False, y=False)

            pen = pg.mkPen(color=(0, 255, 242), width=2)
            self.traces["waveform"] = self.graphicsView.plot(pen=pen)
            self.graphicsView.setYRange(0, 255, padding=0)
            self.graphicsView.setXRange(0, 2 * self.CHUNK, padding=0.005)

            self._restart_visualizer_stream()

            self._viz_timer = QTimer(self)
            self._viz_timer.timeout.connect(self._visualizer_tick)
            self._viz_timer.start(50)
            self._viz_enabled = True
        except Exception:
            self._viz_enabled = False

    def _restart_visualizer_stream(self) -> None:
        try:
            if self._audio_stream is not None:
                self._audio_stream.stop_stream()
                self._audio_stream.close()
        except Exception:
            pass
        self._audio_stream = None

        try:
            if self._pyaudio is None:
                from pyaudio import PyAudio, paInt16

                self._paInt16 = paInt16
                self._pyaudio = PyAudio()
        except Exception:
            return

        try:
            mic_index = int(self.assistant.settings.mic_index)
        except Exception:
            mic_index = -1

        input_device_index = None
        if mic_index >= 0 and self._is_valid_input_device_index(mic_index):
            input_device_index = mic_index

        try:
            self._audio_stream = self._pyaudio.open(
                format=self._paInt16,
                channels=1,
                rate=44100,
                input=True,
                output=False,
                frames_per_buffer=self.CHUNK,
                input_device_index=input_device_index,
            )
        except Exception:
            try:
                self._audio_stream = self._pyaudio.open(
                    format=self._paInt16,
                    channels=1,
                    rate=44100,
                    input=True,
                    output=False,
                    frames_per_buffer=self.CHUNK,
                )
            except Exception:
                self._audio_stream = None

    def _is_valid_input_device_index(self, device_index: int) -> bool:
        try:
            if self._pyaudio is None:
                return False
            info = self._pyaudio.get_device_info_by_index(int(device_index))
            return int(info.get("maxInputChannels", 0)) > 0
        except Exception:
            return False

    def _visualizer_tick(self) -> None:
        if not self._viz_enabled or self._audio_stream is None:
            return

        try:
            data = self._audio_stream.read(self.CHUNK, exception_on_overflow=False)
            wf = np.frombuffer(data, dtype=np.int16)
            if wf.size == 0:
                return

            wf_f = wf.astype(np.float32)
            wf_255 = ((wf_f + 32768.0) / 65535.0) * 255.0
            wf_255 = np.clip(wf_255, 0.0, 255.0).astype(np.uint8)

            curve = self.traces.get("waveform")
            if curve is not None:
                curve.setData(self._x, wf_255)
        except Exception:
            return

    def mousePressEvent(self, event: QtGui.QMouseEvent) -> None:  # type: ignore[name-defined]
        if event.button() == QtCore.Qt.LeftButton:
            self._drag_pos = event.globalPos()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QtGui.QMouseEvent) -> None:  # type: ignore[name-defined]
        if self._drag_pos and event.buttons() & QtCore.Qt.LeftButton:
            if not self.isMaximized():
                self.move(self.pos() + event.globalPos() - self._drag_pos)
                self._drag_pos = event.globalPos()
                event.accept()
        super().mouseMoveEvent(event)

    def closeEvent(self, event: QtGui.QCloseEvent) -> None:  # type: ignore[name-defined]
        try:
            try:
                if self._viz_timer is not None:
                    self._viz_timer.stop()
            except Exception:
                pass
            try:
                if self._audio_stream is not None:
                    self._audio_stream.stop_stream()
                    self._audio_stream.close()
            except Exception:
                pass
            try:
                if self._pyaudio is not None:
                    self._pyaudio.terminate()
            except Exception:
                pass
            self.assistant.stop()
        finally:
            super().closeEvent(event)
            QApplication.quit()
