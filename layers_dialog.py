"""Choice of the layers of one part: two videos and a text over them."""

from __future__ import annotations

import os

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QGridLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QSlider,
    QSpinBox,
    QVBoxLayout,
)

from constants import VIDEO_EXTENSIONS
from layers import MAX_VIDEO_LAYERS, clean_options, normalize_layers

VIDEO_FILTER = "Vídeos (" + " ".join(f"*{ext}" for ext in sorted(VIDEO_EXTENSIONS)) + ")"
DEFAULT_TOP_OPACITY = 0.5


class LayersDialog(QDialog):
    def __init__(self, videos=None, text=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Camadas da parte")
        self.setMinimumWidth(520)
        self._text = dict(text or {})
        videos = normalize_layers(videos)
        # Row 0 is the top one on screen; the list goes from bottom to top.
        self.paths = [""] * MAX_VIDEO_LAYERS
        self.path_labels, self.sliders = [], []

        layout = QVBoxLayout(self)
        hint = QLabel(
            "Os vídeos tocam juntos, sem som e em repetição (conforme a opção Loop). "
            "O texto fica por cima dos dois. Letras e versículos enviados para esta parte também."
        )
        hint.setWordWrap(True)
        layout.addWidget(hint)

        layout.addWidget(QLabel("Texto (opcional):"))
        self.text_edit = QPlainTextEdit(self._text.get("body", ""))
        self.text_edit.setMaximumHeight(110)
        layout.addWidget(self.text_edit)

        grid = QGridLayout()
        for row in range(MAX_VIDEO_LAYERS):
            layer = MAX_VIDEO_LAYERS - 1 - row
            grid.addWidget(QLabel("Vídeo de cima:" if layer else "Vídeo de baixo:"), row, 0)
            label = QLabel()
            choose = QPushButton("📂 Escolher")
            choose.clicked.connect(lambda _checked, index=layer: self.choose_video(index))
            remove = QPushButton("🗑")
            remove.setToolTip("Tirar este vídeo das camadas (o arquivo não é apagado)")
            remove.clicked.connect(lambda _checked, index=layer: self.set_video(index, ""))
            slider = QSlider(Qt.Horizontal)
            slider.setRange(0, 100)
            percent = QLabel()
            percent.setMinimumWidth(40)
            slider.valueChanged.connect(lambda value, target=percent: target.setText(f"{value}%"))
            for column, widget in enumerate((label, choose, remove, slider, percent), start=1):
                grid.addWidget(widget, row, column)
            self.path_labels.insert(0, label)
            self.sliders.insert(0, slider)
        grid.setColumnStretch(1, 1)
        grid.setColumnStretch(4, 1)
        layout.addLayout(grid)

        self.swap_button = QPushButton("⇅ Trocar a ordem dos vídeos")
        self.swap_button.clicked.connect(self.swap_videos)
        layout.addWidget(self.swap_button)

        size_row = QGridLayout()
        size_row.addWidget(QLabel("Tamanho do texto:"), 0, 0)
        self.font_size = QSpinBox()
        self.font_size.setRange(0, 40)
        self.font_size.setSpecialValueText("Automático")
        self.font_size.setSuffix(" % da altura")
        options = self._text.get("options") or {}
        self.font_size.setValue(round(float(options.get("size") or 0)))
        size_row.addWidget(self.font_size, 0, 1)
        size_row.setColumnStretch(2, 1)
        layout.addLayout(size_row)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.ok_button = buttons.button(QDialogButtonBox.Ok)
        self.ok_button.setText("Carregar na prévia")
        buttons.button(QDialogButtonBox.Cancel).setText("Cancelar")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        for index in range(MAX_VIDEO_LAYERS):
            video = videos[index] if index < len(videos) else {}
            opacity = video.get("opacity", DEFAULT_TOP_OPACITY if index else 1.0)
            self.sliders[index].setValue(round(opacity * 100))
            self.sliders[index].valueChanged.emit(self.sliders[index].value())
            self.set_video(index, video.get("path", ""))

    def set_video(self, index, path):
        self.paths[index] = path
        self.path_labels[index].setText(os.path.basename(path) or "(nenhum)")
        self.path_labels[index].setToolTip(path)
        self.ok_button.setEnabled(any(self.paths))

    def choose_video(self, index):
        path, _ = QFileDialog.getOpenFileName(self, "Escolher vídeo da camada", "", VIDEO_FILTER)
        if path:
            self.set_video(index, os.path.abspath(path))

    def swap_videos(self):
        """The opacity goes along with its video."""
        values = [slider.value() for slider in self.sliders]
        for index, (path, value) in enumerate(zip(reversed(self.paths[:]), reversed(values))):
            self.set_video(index, path)
            self.sliders[index].setValue(value)

    def videos(self):
        return [
            {"path": path, "opacity": slider.value() / 100}
            for path, slider in zip(self.paths, self.sliders)
            if path
        ]

    def text(self):
        body = self.text_edit.toPlainText().strip()
        if not body:
            return {}
        options = clean_options(self._text.get("options"))
        options["size"] = self.font_size.value()
        options.setdefault("theme", "")
        # The arrows go on from the slide or verse, unless it was typed over.
        if body != str(self._text.get("body", "")).strip() or not options.get("_navigation"):
            options.pop("_navigation", None)
        return {
            "kind": self._text.get("kind", "text"),
            "title": self._text.get("title", ""),
            "body": body,
            "footer": self._text.get("footer", ""),
            "options": options,
        }
