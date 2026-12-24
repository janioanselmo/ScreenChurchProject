"""Isolated main window: no display, no VLC, no Registry, no user data."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PyQt5.QtCore import QEvent  # noqa: E402
from PyQt5.QtTest import QTest  # noqa: E402
from PyQt5.QtWidgets import QApplication  # noqa: E402

import error_handler  # noqa: E402
import main_window  # noqa: E402
import media_widget  # noqa: E402


class FakeSettings:
    def __init__(self, *_args):
        self.values = {}

    def value(self, key, default=None):
        return self.values.get(key, default)

    def setValue(self, key, value):
        self.values[key] = value


class Boxes(list):
    """Records message boxes; `answer` is returned by QMessageBox.question."""

    answer = main_window.QMessageBox.No


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance() or QApplication([])
    yield app


@pytest.fixture(autouse=True)
def isolated(monkeypatch, tmp_path, qapp):
    monkeypatch.setenv("SCREENCHURCH_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setattr(error_handler, "_resolve_logs_dir", lambda: str(tmp_path))
    monkeypatch.setattr(main_window, "QSettings", FakeSettings)
    monkeypatch.setattr(media_widget, "vlc", None)


@pytest.fixture(autouse=True)
def boxes(monkeypatch):
    shown = Boxes()
    for kind in ("warning", "information", "critical"):
        monkeypatch.setattr(
            main_window.QMessageBox, kind, staticmethod(lambda *a, k=kind: shown.append((k, a[2])))
        )

    def question(*args):
        shown.append(("question", args[2]))
        return shown.answer

    monkeypatch.setattr(main_window.QMessageBox, "question", staticmethod(question))
    return shown


@pytest.fixture
def make_window(qapp):
    windows = []

    def build():
        window = main_window.MainWindow()
        window.image_timer.stop()
        windows.append(window)
        return window

    yield build
    for window in windows:
        qapp.removeEventFilter(window)
        window.close()
    if windows:
        QTest.qWait(600)  # let the single-shot timers (up to 500 ms) fire first
    for window in windows:
        window.projection_window.deleteLater()
        window.deleteLater()
    # Without a running event loop, deleteLater() needs this to take effect.
    qapp.sendPostedEvents(None, QEvent.DeferredDelete)


@pytest.fixture
def window(make_window):
    return make_window()
