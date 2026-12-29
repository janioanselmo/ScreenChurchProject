"""Themes of the lyrics and of the Bible: library, editor and use by the program."""

from __future__ import annotations

import os

from PyQt5.QtCore import QSize, Qt, QTimer
from PyQt5.QtGui import QColor, QFont, QIcon, QImage, QPainter, QPixmap
from PyQt5.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QFileDialog,
    QFontComboBox,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)

import layers
import pictures
import text_style
from constants import IMAGE_EXTENSIONS, VIDEO_EXTENSIONS

SONGS, BIBLE = "songs", "bible"
SAMPLE = "Aqui aparece a letra\nda sua música\ncom este tema"
SAMPLE_OUTPUT = (1920, 1080)


def backdrop(size, picture=None):
    """What stays behind the text in the small previews."""
    if picture is not None and not picture.isNull():
        return pictures.covering(QPixmap.fromImage(picture), size)
    image = QImage(size, QImage.Format_RGB32)
    image.fill(QColor("#27566b"))
    painter = QPainter(image)
    painter.fillRect(0, round(size.height() * 0.62), size.width(), size.height(), QColor("#c58a4a"))
    painter.end()
    # Enlarging one pixel per colour gives a soft sky, light enough to show the frame.
    return image.scaled(1, 6, Qt.IgnoreAspectRatio, Qt.SmoothTransformation).scaled(
        size, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)


def sample(size, body, options, picture=None, kind="letra", title="", footer=""):
    """A slide as the audience will see it, in the size of a preview."""
    image = backdrop(size, picture)
    painter = QPainter(image)
    painter.drawImage(0, 0, text_style.render_text(text_style.text_spec(kind, title, body, footer, options), size, SAMPLE_OUTPUT))
    painter.end()
    return QPixmap.fromImage(image)


class ThemeLibrary:
    """Themes that come with the program and those of the user, in one file."""

    def __init__(self, window):
        self.window = window
        saved = window.load_json_file(self.path, default={})
        saved = saved if isinstance(saved, dict) else {}
        own = saved.get("themes") if isinstance(saved.get("themes"), dict) else {}
        self.own = {str(name): text_style.clean_theme(theme) for name, theme in own.items() if str(name).strip()}
        chosen = saved.get("defaults") if isinstance(saved.get("defaults"), dict) else {}
        self.defaults = {use: str(chosen.get(use) or text_style.DEFAULT_THEME) for use in (SONGS, BIBLE)}

    @property
    def path(self):
        return self.window.data_path("themes", "themes.json")

    def save(self):
        self.window.save_json_file(self.path, {"schema_version": 1, "defaults": self.defaults, "themes": self.own})

    def names(self):
        return list(text_style.BUILT_IN) + sorted((n for n in self.own if n not in text_style.BUILT_IN), key=str.lower)

    def theme(self, name, use=SONGS):
        """The theme called ``name``; without it, the one of the songs or Bible."""
        for candidate in (name, self.defaults[use], text_style.DEFAULT_THEME):
            if candidate in self.own:
                theme = dict(self.own[candidate])
                break
            if candidate in text_style.BUILT_IN:
                theme = text_style.clean_theme(text_style.BUILT_IN[candidate])
                break
        if theme["background"]:
            theme["background"] = self.window.absolute_from_data_root(theme["background"])
        return theme

    def store(self, name, theme):
        theme = text_style.clean_theme(theme)
        if theme["background"]:
            theme["background"] = self.window.relative_to_data_root(theme["background"])
        if theme == text_style.clean_theme(text_style.BUILT_IN.get(name)) and name in text_style.BUILT_IN:
            self.own.pop(name, None)
        else:
            self.own[name] = theme

    def add_from_holyrics(self, items):
        """Themes sent by Holyrics; the ones already brought are kept as they are."""
        imported = 0
        for item in items:
            name = str(item.get("name") or "").strip() if isinstance(item, dict) else ""
            if name in text_style.BUILT_IN:
                name = f"{name} (Holyrics)"
            if name and name not in self.own:
                self.store(name, text_style.theme_from_holyrics(item))
                imported += 1
        return imported

    def remove(self, name):
        """A theme of the program goes back to what it was."""
        self.own.pop(name, None)
        if name not in text_style.BUILT_IN:
            self.defaults = {use: text_style.DEFAULT_THEME if chosen == name else chosen for use, chosen in self.defaults.items()}


def fill_theme_combo(combo, library, current, use=SONGS):
    combo.blockSignals(True)
    combo.clear()
    combo.addItem(f"Tema padrão ({library.defaults[use]})", "")
    for name in library.names():
        combo.addItem(name, name)
    combo.setCurrentIndex(max(0, combo.findData(current)))
    combo.blockSignals(False)


class ThemesMixin:
    """Use of the themes by the main window."""

    @property
    def themes(self):
        if getattr(self, "_themes", None) is None:
            self._themes = ThemeLibrary(self)
        return self._themes

    def open_themes(self, name=""):
        dialog = ThemesDialog(self, name if isinstance(name, str) else "")
        dialog.exec_()
        dialog.deleteLater()
        return dialog.current

    def apply_themes(self):
        """The texts already on the preview and on the output follow the change."""
        def updated(text):
            use = {"letra": SONGS, "bíblia": BIBLE}.get(text.get("kind"))
            if use is None:
                return None
            options = dict(text.get("options") or {})
            options["theme_data"] = self.themes.theme(options.get("theme", ""), use)
            return options

        for widget in list(self.media_widgets) + list(self.projection_window.media_widgets):
            options = updated(layers.text_of(widget.media_descriptor()))
            if options is not None:
                widget.update_text_options(options)
        for descriptor in self.live_descriptors:
            options = updated(layers.text_of(descriptor))
            if options is not None:
                layers.set_text_options(descriptor, options)
        self.request_save_session()


class ThemesDialog(QDialog):
    PREVIEW = QSize(640, 360)
    SMALL = QSize(160, 90)

    def __init__(self, window, name=""):
        super().__init__(window)
        self.window_ = window
        self.library = window.themes
        self.current = ""
        self.values = {}
        self.inputs = {}
        self.setWindowTitle("Temas das letras e da Bíblia")
        self.resize(1180, 720)
        self._loading = True
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(60)
        self._timer.timeout.connect(self._draw_preview)
        self._build()
        self._fill_list(name or self.library.defaults[SONGS])

    # --- screen -------------------------------------------------------------
    def _build(self):
        root = QHBoxLayout(self)
        left = QVBoxLayout()
        self.list = QListWidget()
        self.list.setIconSize(self.SMALL)
        self.list.setMinimumWidth(330)
        self.list.currentItemChanged.connect(self._choose)
        left.addWidget(self.list, 1)
        row = QHBoxLayout()
        for text, tip, action in (
            ("➕ Novo", "Criar um tema a partir do escolhido", self._new),
            ("🗑 Excluir", "Excluir o tema; os que vêm com o programa voltam ao original", self._remove),
            ("📥 Holyrics", "Trazer os temas do Holyrics", self._import),
        ):
            button = QPushButton(text)
            button.setToolTip(tip)
            button.setAutoDefault(False)
            button.clicked.connect(action)
            row.addWidget(button)
        left.addLayout(row)
        root.addLayout(left)

        right = QVBoxLayout()
        self.preview = QLabel()
        self.preview.setFixedSize(self.PREVIEW)
        right.addWidget(self.preview, 0, Qt.AlignHCenter)

        groups = QGridLayout()
        letter, form = self._group("Letra")
        self.font_box = QFontComboBox()
        self.font_box.currentFontChanged.connect(lambda font: self._set("font", font.family()))
        form.addRow("Fonte:", self.font_box)
        self._number(form, "size", "Tamanho:", " % da altura", "Tamanho máximo. A letra diminui sozinha quando não cabe.")
        self._color(form, "color", "Cor:")
        row = QHBoxLayout()
        for key, text in (("bold", "Negrito"), ("italic", "Itálico"), ("uppercase", "Maiúsculas")):
            box = QCheckBox(text)
            box.toggled.connect(lambda checked, name=key: self._set(name, checked))
            self.inputs[key] = box
            row.addWidget(box)
        form.addRow(row)
        groups.addWidget(letter, 0, 0)

        effect, form = self._group("Contorno e sombra")
        self._number(form, "outline", "Contorno:", " %", "0 = sem contorno", 0.1)
        self._color(form, "outline_color", "Cor do contorno:")
        self._number(form, "shadow", "Sombra:", " %", "0 = sem sombra", 0.1)
        self._color(form, "shadow_color", "Cor da sombra:")
        self._color(form, "reference_color", "Cor da referência bíblica:")
        groups.addWidget(effect, 0, 1)

        frame, form = self._group("Moldura")
        self._choice(form, "frame", "Tipo:", text_style.FRAMES)
        self._color(form, "fill_color", "Cor de dentro:")
        self._number(form, "fill", "Opacidade:", " %", "0 = só a borda")
        self._color(form, "border_color", "Cor da borda:")
        self._number(form, "border", "Borda:", " %", "0 = sem borda", 0.1)
        self._number(form, "corner", "Cantos redondos:", " %", "0 = cantos retos", 0.5)
        self._number(form, "padding", "Folga até a letra:", " %", "", 0.5)
        groups.addWidget(frame, 0, 2)

        place, form = self._group("Posição e fundo")
        self._choice(form, "align", "Alinhamento:", text_style.ALIGNMENTS)
        self._choice(form, "position", "Altura:", text_style.POSITIONS)
        self._number(form, "margin", "Margem:", " %", "Espaço livre em cada lado")
        self._number(form, "spacing", "Entre linhas:", " %", "", 5)
        self._number(form, "dim", "Escurecer o fundo:", " %", "Ajuda a ler sobre fundos claros")
        row = QHBoxLayout()
        self.background_button = QPushButton()
        self.background_button.setAutoDefault(False)
        self.background_button.setToolTip("Imagem ou vídeo para as músicas sem fundo próprio")
        self.background_button.clicked.connect(self._choose_background)
        clear = QPushButton("🚫")
        clear.setAutoDefault(False)
        clear.setToolTip("Tirar o fundo do tema")
        clear.clicked.connect(lambda: self._set("background", ""))
        row.addWidget(self.background_button, 1)
        row.addWidget(clear)
        form.addRow("Fundo:", row)
        groups.addWidget(place, 0, 3)
        right.addLayout(groups, 1)

        bottom = QHBoxLayout()
        self.default_buttons = {}
        for use, text in ((SONGS, "♪ Usar em todas as músicas"), (BIBLE, "📖 Usar na Bíblia")):
            button = QPushButton(text)
            button.setAutoDefault(False)
            button.clicked.connect(lambda _checked, name=use: self._make_default(name))
            self.default_buttons[use] = button
            bottom.addWidget(button)
        bottom.addStretch(1)
        close = QPushButton("Fechar")
        close.clicked.connect(self.accept)
        bottom.addWidget(close)
        right.addLayout(bottom)
        root.addLayout(right, 1)

    @staticmethod
    def _group(title):
        box = QGroupBox(title)
        return box, QFormLayout(box)

    def _number(self, form, key, label, suffix, tip, step=1.0):
        spin = QDoubleSpinBox()
        low, high = text_style._LIMITS[key]
        spin.setRange(low, high)
        spin.setDecimals(1 if step < 1 else 0)
        spin.setSingleStep(step)
        spin.setSuffix(suffix)
        spin.setToolTip(tip)
        spin.valueChanged.connect(lambda value: self._set(key, value))
        self.inputs[key] = spin
        form.addRow(label, spin)

    def _choice(self, form, key, label, names):
        combo = QComboBox()
        for value, text in names.items():
            combo.addItem(text, value)
        combo.currentIndexChanged.connect(lambda _index: self._set(key, combo.currentData()))
        self.inputs[key] = combo
        form.addRow(label, combo)

    def _color(self, form, key, label):
        button = QPushButton()
        button.setAutoDefault(False)
        button.clicked.connect(lambda: self._choose_color(key))
        self.inputs[key] = button
        form.addRow(label, button)

    # --- values -------------------------------------------------------------
    def _fill_list(self, name):
        self._loading = True
        self.list.clear()
        for theme in self.library.names():
            item = QListWidgetItem(theme)
            item.setData(Qt.UserRole, theme)
            self.list.addItem(item)
            self._refresh_item(item)
        names = self.library.names()
        self._loading = False
        self.list.setCurrentRow(names.index(name) if name in names else 0)

    def _refresh_item(self, item):
        name = item.data(Qt.UserRole)
        theme = self.library.theme(name)
        item.setIcon(QIcon(sample(self.SMALL, SAMPLE, {"theme_data": theme}, self._picture(theme, self.SMALL))))
        uses = [text for use, text in ((SONGS, "músicas"), (BIBLE, "Bíblia")) if self.library.defaults[use] == name]
        item.setText(name + (f"\n✔ {' e '.join(uses)}" if uses else ""))

    @staticmethod
    def _picture(theme, _size):
        path = theme["background"]
        return QImage(path) if os.path.splitext(path)[1].lower() in IMAGE_EXTENSIONS else None

    def _choose(self, item, _previous=None):
        if self._loading or item is None:
            return
        self.current = item.data(Qt.UserRole)
        self.values = self.library.theme(self.current)
        self._show_values()

    def _show_values(self):
        self._loading = True
        self.font_box.setCurrentFont(QFont(self.values["font"]))
        for key, control in self.inputs.items():
            value = self.values[key]
            if isinstance(control, QDoubleSpinBox):
                control.setValue(value)
            elif isinstance(control, QComboBox):
                control.setCurrentIndex(control.findData(value))
            elif isinstance(control, QCheckBox):
                control.setChecked(value)
            else:
                control.setStyleSheet(f"background-color: {value}; min-height: 20px; border: 1px solid #888;")
        self.background_button.setText(os.path.basename(self.values["background"]) or "Escolher…")
        self._loading = False
        self._timer.start()

    def _set(self, key, value):
        if self._loading or not self.current:
            return
        self.values[key] = value
        self.library.store(self.current, self.values)
        if key == "frame" and value != "none" and not self.values["fill"] and not self.values["border"]:
            # A frame that shows nothing would look like a defect.
            self.values["fill"] = 60
            self.library.store(self.current, self.values)
            self._show_values()
        if key.endswith("color") or key == "background":
            self._show_values()
        self._timer.start()

    def _choose_color(self, key):
        color = QColorDialog.getColor(QColor(self.values[key]), self, "Escolher a cor")
        if color.isValid():
            self._set(key, color.name())

    def _choose_background(self):
        patterns = " ".join(f"*{extension}" for extension in sorted(IMAGE_EXTENSIONS | VIDEO_EXTENSIONS))
        path, _ = QFileDialog.getOpenFileName(self, "Fundo do tema", "", f"Imagens e vídeos ({patterns})")
        if path:
            video = os.path.splitext(path)[1].lower() in VIDEO_EXTENSIONS
            self._set("background", self.window_.import_background_file(path, "video" if video else "image"))

    def _draw_preview(self):
        if not self.values:
            return
        self.preview.setPixmap(sample(self.PREVIEW, SAMPLE, {"theme_data": self.values}, self._picture(self.values, self.PREVIEW)))
        if self.list.currentItem() is not None:
            self._refresh_item(self.list.currentItem())

    # --- actions ------------------------------------------------------------
    def _new(self):
        name, accepted = QInputDialog.getText(self, "Novo tema", "Nome do tema:")
        name = name.strip()
        if not accepted or not name:
            return
        if name in self.library.names():
            QMessageBox.information(self, "Novo tema", "Já existe um tema com esse nome.")
            return
        self.library.own[name] = text_style.clean_theme(self.values)
        self.library.store(name, self.values)
        self._fill_list(name)

    def _remove(self):
        if self.current not in self.library.own:
            QMessageBox.information(self, "Temas", "Este tema vem com o programa e já está como o original.")
            return
        restored = self.current in text_style.BUILT_IN
        question = f'Voltar "{self.current}" ao original?' if restored else f'Excluir o tema "{self.current}"?'
        if QMessageBox.question(self, "Temas", question, QMessageBox.Yes | QMessageBox.No) != QMessageBox.Yes:
            return
        self.library.remove(self.current)
        self._fill_list(self.current)

    def _make_default(self, use):
        self.library.defaults[use] = self.current
        for row in range(self.list.count()):
            self._refresh_item(self.list.item(row))

    def _import(self):
        import holyrics_import

        items = holyrics_import.ask_holyrics(self, "GetThemes", {}, "os temas")
        if items is None:
            return
        imported = self.library.add_from_holyrics(items)
        self._fill_list(self.current)
        QMessageBox.information(self, "Holyrics", f"Temas importados: {imported}.")

    def done(self, result):
        self.library.save()
        self.window_.apply_themes()
        super().done(result)
