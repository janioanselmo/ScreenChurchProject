"""Start and end of the program."""

from __future__ import annotations

import app
import main_window
from PyQt5 import sip


def test_windows_are_destroyed_before_the_application(monkeypatch, qapp):
    """Left for later, they sometimes crashed the program when it was closed."""
    created = []

    class Application:
        def __init__(self, _argv):
            pass

        def setStyleSheet(self, _style):
            pass

        def exec_(self):
            created[0].close()
            return 0

    class Window(main_window.MainWindow):
        def __init__(self):
            super().__init__()
            created.append(self)

    monkeypatch.setattr(app, "QApplication", Application)
    monkeypatch.setattr(app, "MainWindow", Window)
    monkeypatch.setattr(app, "install_excepthook", lambda: None)
    assert app.main() == 0
    assert sip.isdeleted(created[0]) and sip.isdeleted(created[0].projection_window)
