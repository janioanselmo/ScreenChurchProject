from PyQt5.QtCore import QRect, QTimer, Qt, pyqtSignal
from PyQt5.QtGui import QColor, QFont, QPainter, QPen
from PyQt5.QtWidgets import QHBoxLayout, QWidget

from media_widget import MediaWidget


class OutputTestPattern(QWidget):
    """Border, number and size of every part, painted over the projection."""

    COLORS = ("#00695c", "#283593", "#6a1b9a", "#ad1457", "#4e342e", "#37474f")

    def __init__(self, parent):
        super().__init__(parent)
        # VLC draws on native child windows; only a native widget stays above.
        self.setAttribute(Qt.WA_NativeWindow, True)
        self.parts = []
        self.hide()

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), Qt.black)
        left = 0
        for index, (width, height) in enumerate(self.parts):
            area = QRect(left, 0, width, height)
            left += width
            painter.fillRect(area, QColor(self.COLORS[index % len(self.COLORS)]))
            painter.setPen(QPen(Qt.white, 1))
            painter.drawLine(area.topLeft(), area.bottomRight())
            painter.drawLine(area.topRight(), area.bottomLeft())
            painter.setPen(QPen(Qt.white, 6))
            painter.drawRect(area.adjusted(3, 3, -3, -3))
            font = QFont("Arial")
            font.setBold(True)
            font.setPixelSize(max(12, min(width // 9, height // 6)))
            painter.setFont(font)
            painter.drawText(area, Qt.AlignCenter, f"Parte {index + 1}\n{width} × {height}")
        painter.end()


class ProjectionWindow(QWidget):
    projectionHidden = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(
            parent,
            Qt.Window
            | Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint,
        )

        self.output_screen = None
        self.media_widgets = []

        self.setWindowTitle("ScreenChurchProject - Projecao")
        self.setStyleSheet("background-color: #000;")

        self.layout = QHBoxLayout(self)
        self.layout.setContentsMargins(0, 0, 0, 0)
        self.layout.setSpacing(0)
        self.layout.setAlignment(Qt.AlignLeft | Qt.AlignTop)

        self.setFocusPolicy(Qt.StrongFocus)
        self.test_pattern = OutputTestPattern(self)
        self._test_timer = QTimer(self)
        self._test_timer.setSingleShot(True)
        self._test_timer.timeout.connect(self.test_pattern.hide)
        self.set_panel_count(1)

    def set_panel_count(self, panel_count):
        current_count = len(self.media_widgets)
        if panel_count == current_count:
            return

        if panel_count > current_count:
            for index in range(current_count, panel_count):
                media_widget = MediaWidget(index + 1, self, show_overlay=False)
                media_widget.set_muted(True)
                self.media_widgets.append(media_widget)
                self.layout.addWidget(
                    media_widget,
                    0,
                    Qt.AlignLeft | Qt.AlignTop,
                )
        else:
            for media_widget in self.media_widgets[panel_count:]:
                self.layout.removeWidget(media_widget)
                media_widget.setParent(None)
                media_widget.cleanup()
                media_widget.deleteLater()
            self.media_widgets = self.media_widgets[:panel_count]

        self.renumber_panels()
        self.update_projection_size()

    def renumber_panels(self):
        for index, media_widget in enumerate(self.media_widgets):
            media_widget.panel_number = index + 1
            media_widget.update_overlay_text()

    def set_output_screen(self, screen):
        self.output_screen = screen
        self.update_output_geometry()

    def set_panel_sizes(self, panel_sizes):
        self.set_panel_count(len(panel_sizes))
        for media_widget, (width, height) in zip(self.media_widgets, panel_sizes):
            # Resizing reloads the panel content and restarts video backgrounds.
            if (media_widget.panel_width, media_widget.panel_height) != (int(width), int(height)):
                media_widget.set_panel_size(width, height)

        self.update_projection_size()

    def update_projection_size(self):
        if not self.media_widgets:
            return

        geometry = self.output_geometry()
        if geometry is not None:
            # Always the whole monitor: smaller parts leave black around them,
            # never the desktop.
            self.setFixedSize(geometry.width(), geometry.height())
        else:
            self.setFixedSize(
                sum(widget.panel_width for widget in self.media_widgets),
                max(widget.panel_height for widget in self.media_widgets),
            )
        self.update_output_geometry()

    def output_geometry(self):
        if self.output_screen is None:
            return None
        try:
            return self.output_screen.geometry()
        except RuntimeError:  # the monitor was unplugged and Qt deleted it
            self.output_screen = None
            return None

    def update_output_geometry(self):
        geometry = self.output_geometry()
        if geometry is None:
            return
        if (self.width(), self.height()) != (geometry.width(), geometry.height()):
            self.setFixedSize(geometry.width(), geometry.height())
        self.setGeometry(geometry.x(), geometry.y(), self.width(), self.height())
        self.test_pattern.setGeometry(0, 0, self.width(), self.height())

    def show_test_pattern(self, duration_ms):
        self.test_pattern.parts = [(w.panel_width, w.panel_height) for w in self.media_widgets]
        self.test_pattern.setGeometry(0, 0, self.width(), self.height())
        self.test_pattern.show()
        self.test_pattern.raise_()
        self.test_pattern.update()
        self._test_timer.start(duration_ms)

    def show_projection(self):
        """Show the projection surface without starting any player.

        Video playback is owned by the operator preview. Projection panels are
        only rendering surfaces in mirror mode, so this method must not call
        play(), pause() or mute().
        """
        self.update_output_geometry()
        self.show()
        self.raise_()

    def hide_projection(self):
        """Hide the projection surface without touching preview playback."""
        self.hide()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.hide_projection()
            return

        super().keyPressEvent(event)

    def hideEvent(self, event):
        super().hideEvent(event)
        self.projectionHidden.emit()
