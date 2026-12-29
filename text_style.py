"""How lyrics, verses and texts look: themes, frames and the single painter.

Preview, output, layers and theme editor all call ``render_text``, so the
operator always sees what the audience will see. Sizes are percentages of the
height of the part: the same theme works on any projector.
"""

from __future__ import annotations

import json
import re
import threading
from collections import OrderedDict

from PyQt5.QtCore import QPointF, QRectF, QSize, Qt
from PyQt5.QtGui import QColor, QFont, QFontMetricsF, QImage, QPainter, QPainterPath, QPen, QTextLayout, QTextOption, QTransform

FRAMES = {"none": "Sem moldura", "box": "Caixa em volta do texto", "lines": "Faixa em cada linha", "full": "Faixa de lado a lado"}
ALIGNMENTS = {"left": "Esquerda", "center": "Centro", "right": "Direita", "justify": "Justificado"}
POSITIONS = {"top": "Em cima", "middle": "No meio", "bottom": "Embaixo"}

BASE = {
    "font": "Segoe UI",
    "bold": True,
    "italic": False,
    "size": 11.0,  # % of the height; it shrinks when the text does not fit
    "color": "#ffffff",
    "align": "center",
    "position": "middle",
    "margin": 6.0,  # % of the width and height left free on each side
    "spacing": 110,  # % of the line height
    "outline_color": "#000000",
    "outline": 0.5,  # % of the height
    "shadow_color": "#000000",
    "shadow": 0.6,
    "dim": 25,  # % of black over the background
    "frame": "none",
    "fill_color": "#000000",
    "fill": 0,  # % of opacity
    "border_color": "#ffffff",
    "border": 0.0,
    "corner": 0.0,
    "padding": 3.0,
    "reference_color": "#ffd98a",  # reference of a Bible verse
    "uppercase": False,
    "background": "",  # picture or video for the texts that have none
}

BUILT_IN = {
    "Padrão": {},
    "Moldura escura": {"frame": "box", "fill": 60, "corner": 3.0, "dim": 0, "outline": 0.0},
    "Moldura clara": {"frame": "box", "fill_color": "#ffffff", "fill": 85, "corner": 3.0, "dim": 0, "color": "#1b1b1b",
                      "outline": 0.0, "shadow": 0.0, "reference_color": "#00655d"},
    "Moldura com borda": {"frame": "box", "fill": 35, "border": 0.4, "corner": 4.0, "padding": 4.5, "dim": 10},
    "Moldura dourada": {"frame": "box", "fill": 50, "border": 0.5, "border_color": "#e2b84a", "corner": 1.0, "padding": 4.5,
                        "font": "Georgia", "dim": 0},
    "Faixa por linha": {"frame": "lines", "fill": 75, "corner": 1.0, "padding": 1.6, "dim": 0, "outline": 0.0, "shadow": 0.0,
                        "spacing": 135},
    "Rodapé": {"frame": "full", "fill": 65, "position": "bottom", "size": 7.0, "margin": 5.0, "padding": 2.5, "dim": 0, "outline": 0.0},
    "Maiúsculas fortes": {"font": "Arial Black", "uppercase": True, "size": 12.0, "bold": False, "outline": 0.7},
}
DEFAULT_THEME = "Padrão"
MIN_SIZE = 2.0  # % of the height: the text never gets smaller
READABLE_SIZE = 6.5  # a verse that would need less is split in parts
LAYOUT_SIZE = 100  # pixels of the font used to break the lines
GAP = 0.35  # between the text and its reference, in letters
CACHE_BYTES = 64 * 1024 * 1024

_cache = OrderedDict()  # images already painted; the layers paint in their own thread
_cache_lock = threading.Lock()

_LIMITS = {
    "size": (3, 40), "margin": (0, 40), "spacing": (80, 250), "outline": (0, 4), "shadow": (0, 5), "dim": (0, 100),
    "fill": (0, 100), "border": (0, 4), "corner": (0, 20), "padding": (0, 20),
}
_CHOICES = {"align": ALIGNMENTS, "position": POSITIONS, "frame": FRAMES}


def clean_theme(theme):
    """A complete and valid theme, whatever comes from a file."""
    clean = dict(BASE)
    for key, value in (theme if isinstance(theme, dict) else {}).items():
        if key in _LIMITS:
            try:
                low, high = _LIMITS[key]
                clean[key] = min(high, max(low, float(value)))
            except (TypeError, ValueError):
                pass
        elif key in _CHOICES:
            if value in _CHOICES[key]:
                clean[key] = value
        elif key.endswith("color"):
            if key in BASE and QColor(str(value)).isValid():
                clean[key] = QColor(str(value)).name()
        elif key in ("bold", "italic", "uppercase"):
            clean[key] = bool(value)
        elif key == "background":
            clean[key] = str(value or "")
        elif key == "font" and str(value or "").strip():
            clean[key] = str(value).strip()
    return clean


# Adjustments of one song or of the Bible over its theme. Empty: as in the theme.
NO_ADJUSTMENTS = {
    "theme": "", "text_case": "normal", "alignment": "", "size": 0,
    "text_color": "", "text_box_enabled": False, "text_box_color": "#000000",
}


def clean_adjustments(style):
    """Style of a song. The looks saved before the themes were nobody's choice:
    every song had 28 pixels and a black box, so only what differs is kept."""
    style = dict(style) if isinstance(style, dict) else {}
    if "theme" not in style:
        if style.get("alignment") == "center":
            style["alignment"] = ""
        if str(style.get("text_color") or "").lower() == "#ffffff":
            style["text_color"] = ""
        if str(style.get("text_box_color") or "#000000").lower() == "#000000":
            style["text_box_enabled"] = False
    return {
        "theme": str(style.get("theme") or ""),
        "text_case": str(style.get("text_case") or "normal"),
        "alignment": str(style.get("alignment") or ""),
        "size": min(40.0, _number(style.get("size"))),
        "text_color": str(style.get("text_color") or ""),
        "text_box_enabled": bool(style.get("text_box_enabled", False)),
        "text_box_color": str(style.get("text_box_color") or "#000000"),
    }


def look_of(options):
    """Theme of a text with the adjustments made on the song or the Bible."""
    options = options or {}
    look = clean_theme(options.get("theme_data"))
    changes = clean_adjustments(options)
    if changes["size"]:
        look["size"] = max(3.0, changes["size"])
    if QColor(changes["text_color"]).isValid():
        look["color"] = changes["text_color"]
    if changes["text_box_enabled"]:
        if look["frame"] == "none":
            look.update(frame="box", corner=2.0)
        look.update(fill_color=changes["text_box_color"], fill=max(look["fill"], 75))
    if changes["alignment"] in ALIGNMENTS:
        look["align"] = changes["alignment"]
    mode = changes["text_case"]
    look["case"] = mode if mode in ("upper", "lower") else "upper" if look["uppercase"] else "normal"
    return look


def _number(value):
    try:
        return max(0.0, float(value or 0))
    except (TypeError, ValueError):
        return 0.0


def apply_case(text, mode):
    text = str(text or "")
    return text.upper() if mode == "upper" else text.lower() if mode == "lower" else text


def text_spec(kind, title, body, footer, options):
    """Everything needed to paint a text, as a string: the layers use it as key.

    The title of a song ("Song · Slide 3") is for the operator only. The one of
    a verse is its reference and goes under the text.
    """
    look = look_of(options)
    head = reference = ""
    if kind == "bíblia":
        reference = " · ".join(part for part in (str(title or ""), str(footer or "")) if part)
        footer = ""
    elif kind != "letra":
        head = title
    return json.dumps(
        {
            "head": apply_case(head, look["case"]),
            "body": apply_case(body, look["case"]),
            "footer": apply_case(footer, look["case"]),
            "reference": reference,
            "look": look,
        },
        ensure_ascii=False,
        sort_keys=True,
    )


class _Block:
    """Wrapped lines of a text in one size and colour."""

    def __init__(self, text, font, color, width, align, spacing, balance=False):
        self.font, self.color, self.lines = font, QColor(color), []
        metrics = QFontMetricsF(font)
        self.ascent, self.line_height = metrics.ascent(), metrics.height() * spacing / 100
        self.glyphs = metrics.height()
        self.broken = False  # a word wider than the area: the font is too big
        self.wrapped = False
        for paragraph in str(text).split("\n"):
            pieces = self._wrap(paragraph, font, width)
            if len(pieces) > 1:
                self.wrapped = True
                if self._cuts_a_word(pieces):
                    self.broken = True
                elif balance and align != "justify":
                    pieces = self._balanced(paragraph, font, width, pieces)
            for index, piece in enumerate(pieces):
                piece = piece.strip()
                spread = align == "justify" and index < len(pieces) - 1
                self.lines.append((piece, metrics.horizontalAdvance(piece), spread))
        self.height = self.line_height * len(self.lines)

    @staticmethod
    def _wrap(paragraph, font, width):
        layout = QTextLayout(paragraph or " ", font)
        option = QTextOption()
        option.setWrapMode(QTextOption.WrapAtWordBoundaryOrAnywhere)
        layout.setTextOption(option)
        # Qt counts in UTF-16 units: an emoji takes two.
        units = paragraph.encode("utf-16-le")
        pieces = []
        layout.beginLayout()
        while True:
            line = layout.createLine()
            if not line.isValid():
                break
            line.setLineWidth(width)
            start = line.textStart() * 2
            pieces.append(units[start:start + line.textLength() * 2].decode("utf-16-le", "ignore"))
        layout.endLayout()
        return pieces

    @staticmethod
    def _cuts_a_word(pieces):
        return any(piece and not piece[-1].isspace() and piece[-1] not in "-–—/" for piece in pieces[:-1])

    def _balanced(self, paragraph, font, width, pieces):
        """Lines of similar length, instead of one word alone in the last one."""
        low, high = width / 3, width
        for _ in range(6):
            middle = (low + high) / 2
            narrower = self._wrap(paragraph, font, middle)
            if len(narrower) == len(pieces) and not self._cuts_a_word(narrower):
                pieces, high = narrower, middle
            else:
                low = middle
        return pieces


def _font(look, factor=1.0):
    font = QFont(look["font"])
    font.setStyleStrategy(QFont.PreferAntialias)
    font.setHintingPreference(QFont.PreferNoHinting)  # the same proportions in any size
    font.setBold(look["bold"])
    font.setItalic(look["italic"])
    font.setPixelSize(round(LAYOUT_SIZE * factor))
    return font


def _measure(spec, look, pixels, area, balance=False):
    """Blocks, their height and whether they fit with letters of ``pixels``.

    The lines are always broken with a font of LAYOUT_SIZE and the area is what
    changes: loading a font in each size tried would take most of a second.
    """
    parts = (
        ("head", 0.62, "reference_color"), ("body", 1.0, "color"), ("reference", 0.6, "reference_color"), ("footer", 0.5, "color"),
    )
    scale = LAYOUT_SIZE / pixels
    blocks = [
        _Block(spec[name], _font(look, factor), look[color], area.width() * scale, look["align"], look["spacing"], balance)
        for name, factor, color in parts if spec[name].strip()
    ]
    total = sum(block.height for block in blocks) + LAYOUT_SIZE * GAP * max(0, len(blocks) - 1)
    return blocks, total / scale, total <= area.height() * scale and not any(block.broken for block in blocks)


def _biggest(low, high, good):
    """Biggest size between the two for which ``good`` holds."""
    if good(high):
        return high
    while high - low >= 1:
        middle = (low + high) / 2
        if good(middle):
            low = middle
        else:
            high = middle
    return low


def _fit(spec, look, height, area):
    """The biggest font, up to the one asked for, in which everything fits."""
    wanted = max(1.0, look["size"] * height / 100)
    low = min(wanted, max(1.0, MIN_SIZE * height / 100))
    pixels = _biggest(low, wanted, lambda size: _measure(spec, look, size, area)[2])
    if "\n" in spec["body"]:
        # The lines of a song are those of the author: a little smaller is
        # better than one word falling to the next line.
        def whole(size):
            return not any(block.wrapped for block in _measure(spec, look, size, area)[0])

        smallest = pixels * 0.72
        if whole(smallest):
            pixels = _biggest(smallest, pixels, whole)
    blocks, total, _ = _measure(spec, look, pixels, area, balance=True)
    return blocks, total, pixels


def _text_area(look, width, height):
    padding = look["padding"] * height / 100 if look["frame"] != "none" else 0.0
    border = look["border"] * height / 100 if look["frame"] != "none" else 0.0
    side_x = look["margin"] * width / 100 + padding + border
    side_y = look["margin"] * height / 100 + padding * 0.7 + border
    area = QRectF(side_x, side_y, max(1.0, width - 2 * side_x), max(1.0, height - 2 * side_y))
    return area, padding, border


def split_body(title, body, footer, options, size, kind="bíblia"):
    """Parts in which a long text is shown, each one in a readable size."""
    words = re.findall(r"\S+\s*", str(body or ""))
    width, height = size

    def fits(text):
        spec = json.loads(text_spec(kind, f"{title} (1/2)", text, footer, options))
        look = spec["look"]
        pixels = min(look["size"], READABLE_SIZE) * height / 100
        return _measure(spec, look, pixels, _text_area(look, width, height)[0])[2]

    if len(words) < 12 or fits(body):
        return [body]
    lengths = [0]
    for word in words:
        lengths.append(lengths[-1] + len(word))
    # Where a pause already exists: end of a verse, of a sentence, a comma.
    pauses = [0.0] + [
        0.0 if "\n" in word else 0.05 if word.rstrip()[-1] in ".!?" else 0.09 if word.rstrip()[-1] in ";:" else
        0.14 if word.rstrip()[-1] == "," else 0.4
        for word in words
    ]
    parts = [body]
    for count in range(2, len(words) // 6 + 2):
        cuts, share = [0], lengths[-1] / count
        for number in range(1, count):
            options_here = range(cuts[-1] + 1, len(words) - (count - number) + 1)
            cuts.append(min(options_here, key=lambda cut: abs(lengths[cut] - share * number) / share + pauses[cut]))
        cuts.append(len(words))
        parts = ["".join(words[a:b]).strip() for a, b in zip(cuts, cuts[1:])]
        if all(fits(part) for part in parts):
            break
    return parts


def render_text(spec, size, reference=None):
    """Transparent image with the veil, the frame and the text.

    ``reference``: real size of the part. A smaller ``size`` paints the same
    composition reduced, line by line equal to the output.
    """
    key = (spec, size.width(), size.height(), *(tuple(reference) if reference else ()))
    with _cache_lock:
        if key in _cache:
            _cache.move_to_end(key)
            return _cache[key]
    image = _render(spec, size, QSize(*reference) if reference else size)
    with _cache_lock:
        _cache[key] = image
        while len(_cache) > 1 and sum(item.sizeInBytes() for item in _cache.values()) > CACHE_BYTES:
            _cache.popitem(last=False)
    return image


def _render(spec, size, full):
    image = QImage(size, QImage.Format_ARGB32_Premultiplied)
    image.fill(Qt.transparent)
    spec = json.loads(spec) if spec else {}
    if size.isEmpty() or full.isEmpty() or not any(str(spec.get(k, "")).strip() for k in ("head", "body", "reference", "footer")):
        return image
    look = spec["look"]
    width, height = full.width(), full.height()
    if look["dim"]:
        image.fill(QColor(0, 0, 0, round(look["dim"] * 2.55)))

    def share(key):
        return look[key] * height / 100

    area, padding, border = _text_area(look, width, height)
    blocks, total, pixels = _fit(spec, look, height, area)
    top = {"top": area.top(), "bottom": area.bottom() - total}.get(look["position"], area.center().y() - total / 2)
    y = max(area.top(), top)

    placed, scale = [], pixels / LAYOUT_SIZE
    for block in blocks:
        for text, advance, spread in block.lines:
            advance *= scale
            left = {"left": area.left(), "justify": area.left(), "right": area.right() - advance}.get(
                look["align"], area.center().x() - advance / 2)
            line = QRectF(left, y + (block.line_height - block.glyphs) * scale / 2, area.width() if spread else advance,
                          block.glyphs * scale)
            placed.append((block, text, line, spread))
            y += block.line_height * scale
        y += pixels * GAP
    letters = [(block.color, _letters(block, text, line, spread, scale)) for block, text, line, spread in placed if text]

    outline, shadow = share("outline"), share("shadow")
    painter = QPainter(image)
    painter.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
    painter.save()
    painter.scale(size.width() / width, size.height() / height)
    _draw_frame(painter, look, share, placed, QSize(width, height), padding, border)
    painter.restore()
    if shadow:
        # Painted small and enlarged: it comes out blurred, and much faster.
        small = QImage(max(1, size.width() // 6), max(1, size.height() // 6), QImage.Format_ARGB32_Premultiplied)
        small.fill(Qt.transparent)
        brush = QPainter(small)
        brush.setRenderHint(QPainter.Antialiasing)
        brush.scale(small.width() / width, small.height() / height)
        brush.translate(shadow * 0.7, shadow * 0.9)
        color = QColor(look["shadow_color"])
        color.setAlpha(190)
        pen = _pen(color, outline * 2 + shadow)
        for _, path in letters:
            brush.strokePath(path, pen)
            brush.fillPath(path, color)
        brush.end()
        painter.drawImage(QRectF(0, 0, size.width(), size.height()), small)
    painter.scale(size.width() / width, size.height() / height)
    if outline:
        pen = _pen(QColor(look["outline_color"]), outline * 2)
        for _, path in letters:
            painter.strokePath(path, pen)
    for color, path in letters:
        painter.fillPath(path, color)
    painter.end()
    return image


def _pen(color, width):
    return QPen(color, width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)


def _letters(block, text, line, spread, scale):
    path = QPainterPath()
    words = text.split()
    if spread and len(words) > 1:
        metrics = QFontMetricsF(block.font)
        widths = [metrics.horizontalAdvance(word) for word in words]
        gap = (line.width() / scale - sum(widths)) / (len(words) - 1)
        x = 0.0
        for word, width in zip(words, widths):
            path.addText(QPointF(x, block.ascent), block.font, word)
            x += width + gap
    else:
        path.addText(QPointF(0, block.ascent), block.font, text)
    path = QTransform(scale, 0, 0, scale, line.left(), line.top()).map(path)
    path.setFillRule(Qt.WindingFill)
    return path


def _draw_frame(painter, look, share, placed, size, padding, border):
    if look["frame"] == "none" or not placed:
        return
    fill = QColor(look["fill_color"])
    fill.setAlpha(round(look["fill"] * 2.55))
    corner = share("corner")
    lines = [line for _, text, line, _ in placed if text]
    if not lines:
        return
    if look["frame"] == "lines":
        rects = [line.adjusted(-padding, -padding * 0.25, padding, padding * 0.25) for line in lines]
    else:
        around = QRectF(lines[0])
        for line in lines[1:]:
            around = around.united(line)
        rects = [around.adjusted(-padding, -padding * 0.7, padding, padding * 0.7)]
        if look["frame"] == "full":
            rects = [QRectF(-border, rects[0].top(), size.width() + 2 * border, rects[0].height())]
            corner = 0
    path = QPainterPath()
    path.setFillRule(Qt.WindingFill)
    for rect in rects:
        one = QPainterPath()
        one.addRoundedRect(rect, corner, corner)
        path = path.united(one)  # bands that touch must not get darker
    painter.fillPath(path, fill)
    if border:
        painter.strokePath(path, _pen(QColor(look["border_color"]), border))


def _holyrics_color(value, default):
    value = re.sub(r"[^0-9a-fA-F]", "", str(value or ""))
    return "#" + value[:6].lower() if len(value) >= 6 else default


def theme_from_holyrics(item):
    """Our theme for one of the GetThemes answer: font, alignment and frame."""
    def part(name):
        return item.get(name) if isinstance(item.get(name), dict) else {}

    font, align, effect, fill, line = (part(n) for n in ("font", "align", "effect", "shape_fill", "shape_outline"))
    background = part("background")
    margin = align.get("margin") if isinstance(align.get("margin"), dict) else {}
    theme = {
        "font": font.get("name"), "bold": font.get("bold", True), "italic": font.get("italic", False),
        "size": font.get("size", BASE["size"]), "color": _holyrics_color(font.get("color"), BASE["color"]),
        "spacing": 100 + 100 * _signed(font.get("line_spacing")),
        "align": align.get("horizontal"), "position": align.get("vertical"),
        "margin": max([_number(value) for value in margin.values()] or [BASE["margin"]]),
        # Their weights go from 0 to 100 relative to the font.
        "outline": min(1.2, _number(effect.get("outline_weight")) / 20),
        "outline_color": _holyrics_color(effect.get("outline_color"), "#000000"),
        "shadow": min(1.5, max(abs(_signed(effect.get("shadow_x_weight"))), abs(_signed(effect.get("shadow_y_weight")))) / 15),
        "shadow_color": _holyrics_color(effect.get("shadow_color"), "#000000"),
        "dim": 100 - _number(background.get("opacity", 100)), "uppercase": part("settings").get("uppercase", False),
    }
    shape = fill if fill.get("enabled") else line if line.get("enabled") else None
    if shape:
        theme["frame"] = {"line": "lines", "line_fill": "full", "theme_margin": "full"}.get(shape.get("type"), "box")
        pads = shape.get("margin") if isinstance(shape.get("margin"), dict) else {}
        theme["padding"] = min(8, max([_number(value) for value in pads.values()] or [30]) / 10)
        theme["corner"] = _number(shape.get("corner")) / 12
    if fill.get("enabled"):
        theme["fill_color"] = _holyrics_color(fill.get("color"), "#000000")
        alpha = re.sub(r"[^0-9a-fA-F]", "", str(fill.get("color") or ""))[6:8]
        theme["fill"] = int(alpha, 16) / 2.55 if len(alpha) == 2 else 100
    if line.get("enabled"):
        theme["border_color"] = _holyrics_color(line.get("color"), "#ffffff")
        theme["border"] = min(2.0, _number(line.get("outline_thickness")) / 20)
    return clean_theme({key: value for key, value in theme.items() if value is not None})


def _signed(value):
    try:
        return float(value or 0)
    except (TypeError, ValueError):
        return 0.0
