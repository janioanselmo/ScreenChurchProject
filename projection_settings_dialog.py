from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from constants import (
    DEFAULT_PANEL_HEIGHT,
    DEFAULT_PANEL_WIDTH,
    MAX_PANEL_COUNT,
    MAX_PANEL_HEIGHT,
    MAX_PANEL_WIDTH,
    MIN_PANEL_HEIGHT,
    MIN_PANEL_WIDTH,
)
from output_layout import fit_sizes


class ProjectionSettingsDialog(QDialog):
    """Part sizes: percentages of the output (auto fit) or fixed pixels.

    ``auto_fit=None`` edits a saved layout, always in pixels.
    """

    def __init__(self, panel_sizes, output_size=None, auto_fit=None, parent=None):
        super().__init__(parent)

        self.setWindowTitle("Tamanho das partes")
        self.output_width, self.output_height = output_size or (0, 0)
        self.size_inputs = []
        can_fit = auto_fit is not None and bool(self.output_width and self.output_height)
        self.percent = can_fit and bool(auto_fit)
        self.panel_container = QWidget(self)
        self.panel_layout = QVBoxLayout(self.panel_container)
        self.panel_layout.setContentsMargins(0, 0, 0, 0)
        self.panel_layout.setSpacing(8)

        layout = QVBoxLayout(self)
        layout.addWidget(self.build_output_label())

        self.fit_checkbox = QCheckBox("Ocupar o telão inteiro em qualquer projetor (recomendado)")
        self.fit_checkbox.setToolTip("Desmarque para usar tamanhos fixos em pixels, por exemplo em painel de LED")
        self.fit_checkbox.setChecked(self.percent)
        self.fit_checkbox.setVisible(can_fit)
        self.fit_checkbox.toggled.connect(self.set_percent)
        layout.addWidget(self.fit_checkbox)

        actions_layout = QHBoxLayout()
        self.add_button = QPushButton("+ Parte")
        self.remove_button = QPushButton("- Remover última")
        self.add_button.clicked.connect(self.add_panel)
        self.remove_button.clicked.connect(self.remove_last_panel)
        actions_layout.addWidget(self.add_button)
        actions_layout.addWidget(self.remove_button)
        actions_layout.addStretch(1)
        layout.addLayout(actions_layout)

        scroll_area = QScrollArea(self)
        scroll_area.setWidgetResizable(True)
        scroll_area.setWidget(self.panel_container)
        layout.addWidget(scroll_area, 1)

        self.validation_label = QLabel(self)
        self.validation_label.setWordWrap(True)
        self.validation_label.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        layout.addWidget(self.validation_label)

        self.buttons = QDialogButtonBox(
            QDialogButtonBox.Ok | QDialogButtonBox.Cancel,
            parent=self,
        )
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        layout.addWidget(self.buttons)

        for panel_size in panel_sizes:
            self.add_panel(panel_size=panel_size)

        if not self.size_inputs:
            self.add_panel()

        self.validate_sizes()

    def build_output_label(self):
        if self.output_width and self.output_height:
            text = f"Resolução do telão: {self.output_width}×{self.output_height} px."
        else:
            text = (
                "Defina a largura e a altura de cada parte em pixels. "
                "Nenhum telão foi detectado para conferir."
            )
        return QLabel(text)

    def add_panel(self, _checked=False, panel_size=None):
        if len(self.size_inputs) >= MAX_PANEL_COUNT:
            return

        if panel_size is None and self.percent and self.size_inputs:
            sizes = self.panel_sizes()
            panel_size = (sum(w for w, _ in sizes) // len(sizes), max(h for _, h in sizes))
        width, height = panel_size or (DEFAULT_PANEL_WIDTH, DEFAULT_PANEL_HEIGHT)
        index = len(self.size_inputs)
        group, width_input, height_input = self.build_panel_group(
            index,
            (width, height),
        )
        self.size_inputs.append((width_input, height_input, group))
        self.panel_layout.addWidget(group)
        self.renumber_groups()
        self.validate_sizes()

    def remove_last_panel(self):
        if len(self.size_inputs) <= 1:
            return

        _width_input, _height_input, group = self.size_inputs.pop()
        self.panel_layout.removeWidget(group)
        group.setParent(None)
        group.deleteLater()
        self.renumber_groups()
        self.validate_sizes()

    def renumber_groups(self):
        for index, (_width_input, _height_input, group) in enumerate(
            self.size_inputs
        ):
            group.setTitle(f"Parte {index + 1}")

        self.add_button.setEnabled(len(self.size_inputs) < MAX_PANEL_COUNT)
        self.remove_button.setEnabled(len(self.size_inputs) > 1)

    def build_panel_group(self, index, panel_size):
        width, height = panel_size
        width_input = self.build_dimension_input(
            width,
            MIN_PANEL_WIDTH,
            MAX_PANEL_WIDTH,
            self.output_width,
        )
        height_input = self.build_dimension_input(
            height,
            MIN_PANEL_HEIGHT,
            MAX_PANEL_HEIGHT,
            self.output_height,
        )
        width_input.valueChanged.connect(self.validate_sizes)
        height_input.valueChanged.connect(self.validate_sizes)

        form_layout = QFormLayout()
        form_layout.addRow("Largura", width_input)
        form_layout.addRow("Altura", height_input)

        dimensions_layout = QHBoxLayout()
        dimensions_layout.addLayout(form_layout)
        dimensions_layout.addStretch(1)

        group = QGroupBox(f"Parte {index + 1}")
        group.setLayout(dimensions_layout)
        return group, width_input, height_input

    def build_dimension_input(self, value, minimum, maximum, output):
        spin_box = QDoubleSpinBox()
        if self.percent:
            spin_box.setDecimals(1)
            spin_box.setRange(1, 100)
            spin_box.setSingleStep(5)
            spin_box.setSuffix(" %")
            spin_box.setValue(value * 100 / output)
        else:
            spin_box.setDecimals(0)
            spin_box.setRange(minimum, maximum)
            spin_box.setSingleStep(10)
            spin_box.setSuffix(" px")
            spin_box.setValue(int(value))
        return spin_box

    def auto_fit(self):
        return self.percent

    def set_percent(self, percent):
        """Change the unit and rebuild the inputs with the same sizes."""
        sizes = self.panel_sizes()
        for _width, _height, group in self.size_inputs:
            self.panel_layout.removeWidget(group)
            group.setParent(None)
            group.deleteLater()
        self.size_inputs = []
        self.percent = bool(percent)
        for size in sizes:
            self.add_panel(panel_size=size)

    def validate_sizes(self):
        if self.percent:
            fitted = " + ".join(str(width) for width, _height in self.panel_sizes())
            self.validation_label.setStyleSheet("color: #6ee7a8;")
            self.validation_label.setText(f"Larguras no telão: {fitted} = {self.output_width} px.")
            self.buttons.button(QDialogButtonBox.Ok).setEnabled(True)
            return
        total_width = sum(
            int(width_input.value())
            for width_input, _height_input, _group in self.size_inputs
        )
        max_height = max(
            [
                int(height_input.value())
                for _width_input, height_input, _group in self.size_inputs
            ]
            or [0]
        )

        messages = [
            f"Partes: {len(self.size_inputs)} | "
            f"largura usada: {total_width}px | "
            f"altura máxima usada: {max_height}px"
        ]
        is_valid = True

        if self.output_width and total_width > self.output_width:
            is_valid = False
            messages.append(
                f"Erro: a soma das larguras ({total_width}px) ultrapassa "
                f"a largura do telão ({self.output_width}px)."
            )

        if self.output_height and max_height > self.output_height:
            is_valid = False
            messages.append(
                f"Erro: uma ou mais alturas ultrapassam a altura do telão "
                f"({self.output_height}px)."
            )

        if is_valid:
            self.validation_label.setStyleSheet("color: #6ee7a8;")
            if self.output_width and self.output_height:
                free_width = self.output_width - total_width
                messages.append(f"OK: largura livre no telão: {free_width}px.")
            else:
                messages.append("OK: tamanhos válidos.")
        else:
            self.validation_label.setStyleSheet("color: #ff8a80; font-weight: 600;")

        self.validation_label.setText("\n".join(messages))
        self.buttons.button(QDialogButtonBox.Ok).setEnabled(is_valid)

    def panel_sizes(self):
        values = [(w.value(), h.value()) for w, h, _group in self.size_inputs]
        if not self.percent:
            return [(int(width), int(height)) for width, height in values]
        # The percentages are proportions: they do not have to add up to 100.
        return fit_sizes(values, self.output_width, self.output_height)
