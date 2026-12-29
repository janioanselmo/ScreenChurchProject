"""Size, frames and parts of the texts, and the themes kept by the program."""

from __future__ import annotations

import json

import bible_dialogs
import pictures
import pytest
import text_style
import themes
from PyQt5.QtCore import QSize, Qt
from PyQt5.QtGui import QColor, QImage, QPixmap

FULL = QSize(1280, 720)
VERSE = "16. " + "Uma frase inventada para o teste, com vírgulas; e com pausas. " * 14


def spec(body="Uma linha\noutra linha", kind="letra", title="Música · Slide 3", footer="", **options):
    return text_style.text_spec(kind, title, body, footer, options)


def fitted(text, size=FULL):
    data = json.loads(text)
    area = text_style._text_area(data["look"], size.width(), size.height())[0]
    return text_style._fit(data, data["look"], size.height(), area), area


def test_the_audience_does_not_see_title_and_slide_number(qapp):
    assert "Slide 3" not in spec()
    assert json.loads(spec(kind="text", title="Avisos"))["head"] == "Avisos"
    assert json.loads(spec(kind="bíblia", title="João 3:16", footer="TB"))["reference"] == "João 3:16 · TB"


def test_letters_are_big_and_shrink_until_they_fit(qapp):
    (_, _, short), _ = fitted(spec())
    assert short == pytest.approx(0.11 * 720)
    (blocks, total, long), area = fitted(spec("palavra " * 200))
    assert long < short and total <= area.height() + 1 and not any(block.broken for block in blocks)


def test_frame_covers_what_the_theme_says(qapp):
    theme = {"frame": "full", "fill": 100, "fill_color": "#ff0000", "dim": 0, "outline": 0, "shadow": 0}
    image = text_style.render_text(spec(theme_data=theme), FULL)
    assert image.pixelColor(3, 360) == QColor("#ff0000") and image.pixelColor(3, 5).alpha() == 0
    boxed = text_style.render_text(spec(theme_data=dict(theme, frame="box", margin=20)), FULL)
    assert boxed.pixelColor(3, 360).alpha() == 0
    plain = text_style.render_text(spec(theme_data=dict(theme, frame="none")), FULL)
    assert plain.pixelColor(3, 360).alpha() == 0


def test_text_with_accents_emoji_and_odd_options_does_not_break(qapp):
    for body in ("ção 🙏 amém\n\n  fim", "", " ", "x" * 400):
        assert text_style.render_text(spec(body, size="?", text_color="nada", theme_data={"size": "x", "frame": 3}), FULL).size() == FULL


def test_looks_saved_before_the_themes_are_not_adjustments():
    old = {"font_size": 28, "text_color": "#ffffff", "text_box_enabled": True, "text_box_color": "#000000", "alignment": "center"}
    assert text_style.clean_adjustments(old) == text_style.NO_ADJUSTMENTS
    chosen = text_style.clean_adjustments(dict(old, text_color="#ffcc00", text_box_color="#112233"))
    assert chosen["text_color"] == "#ffcc00" and chosen["text_box_enabled"]


def test_long_verse_is_split_without_losing_a_word(qapp):
    parts = text_style.split_body("João 3:16", VERSE, "TB", {}, (1280, 720))
    assert len(parts) > 1 and " ".join(parts).split() == VERSE.split()
    assert max(map(len, parts)) < 2 * min(map(len, parts))
    assert text_style.split_body("João 3:16", "16. curto", "TB", {}, (1280, 720)) == ["16. curto"]


def bible(window, *texts):
    verses = [{"number": number, "text": text} for number, text in enumerate(texts, start=1)]
    version = {"name": "Teste", "books": [{"name": "João", "chapters": [{"number": 3, "verses": verses}]}]}
    window.bible_versions = [version]
    return version


def test_arrows_go_through_the_parts_before_the_next_verse(qapp, window):
    version = bible(window, "primeiro", VERSE, "terceiro")
    position = {"book_index": 0, "chapter_index": 0, "verse_index": 0}
    window.project_text_descriptor_live(window.build_bible_verse_descriptor(version, position), 0)

    def shown():
        return window.live_descriptor_for_panel(0)["title"]

    titles = [shown()]
    for _ in range(12):
        window.navigate_live_text_content(1)
        titles.append(shown())
        if titles[-1] == "João 3:3":
            break
    count = len(titles) - 2
    assert titles == ["João 3:1"] + [f"João 3:2 ({n}/{count})" for n in range(1, count + 1)] + ["João 3:3"] and count > 1
    window.navigate_live_text_content(-1)
    assert shown() == f"João 3:2 ({count}/{count})"


# --- themes ---------------------------------------------------------------
def add_song(window):
    window.upsert_imported_songs([{"title": "Teste", "lyrics": "um\n\ndois"}])
    song = next(s for s in window.songs if s["title"] == "Teste")
    window.project_text_descriptor_live(window.build_song_section_descriptor(song, 1), 0)
    return song


def test_theme_reaches_the_output_and_is_kept(window, make_window):
    song = add_song(window)
    assert song["style"]["theme"] == ""
    dialog = themes.ThemesDialog(window, "Moldura com borda")
    dialog.inputs["border_color"].click  # exists
    dialog._set("border_color", "#ff00ff")
    dialog._make_default(themes.SONGS)
    dialog.accept()
    assert "#ff00ff" in window.projection_window.media_widgets[0].text_label.text()
    assert "#ff00ff" in window.media_widgets[0].text_label.text()
    again = make_window()
    assert again.themes.defaults["songs"] == "Moldura com borda"
    assert again.themes.theme("")["border_color"] == "#ff00ff"
    again.themes.remove("Moldura com borda")
    assert again.themes.theme("Moldura com borda")["border_color"] == "#ffffff"


def test_own_theme_deleted_leaves_the_default(window, monkeypatch, boxes):
    monkeypatch.setattr(themes.QInputDialog, "getText", staticmethod(lambda *a: ("Meu", True)))
    dialog = themes.ThemesDialog(window)
    dialog._new()
    dialog._make_default(themes.BIBLE)
    assert dialog.current == "Meu" and window.themes.defaults["bible"] == "Meu"
    boxes.answer = themes.QMessageBox.Yes
    dialog._remove()
    assert "Meu" not in window.themes.names() and window.themes.defaults["bible"] == text_style.DEFAULT_THEME


def test_bible_theme_undoes_the_adjustments(qapp, window):
    window.open_bible_window()
    dialog = window.bible_dialog
    dialog.change_bible_font_size(1)
    assert dialog.bible_text_options()["size"] == 12
    dialog.theme_combo.setCurrentIndex(dialog.theme_combo.findData("Rodapé"))
    options = dialog.bible_text_options()
    assert options["size"] == 0 and options["theme_data"]["frame"] == "full"
    assert isinstance(dialog, bible_dialogs.BibleNavigatorDialog)


def test_theme_from_holyrics():
    theme = text_style.theme_from_holyrics({
        "name": "X",
        "font": {"name": "Verdana", "bold": False, "size": 9.5, "color": "F5F5F5"},
        "align": {"horizontal": "right", "vertical": "bottom", "margin": {"top": 3, "right": 4}},
        "effect": {"outline_color": "0000FF", "outline_weight": 8.0},
        "shape_fill": {"type": "line_fill", "enabled": True, "color": "00FF0080", "corner": 60},
        "shape_outline": {"enabled": False},
    })
    assert (theme["font"], theme["size"], theme["color"], theme["align"], theme["position"]) == ("Verdana", 9.5, "#f5f5f5", "right", "bottom")
    assert theme["frame"] == "full" and theme["fill_color"] == "#00ff00" and theme["fill"] == pytest.approx(50.2, abs=0.1)
    assert text_style.theme_from_holyrics({})["frame"] == "none"


# --- pictures ---------------------------------------------------------------
def test_picture_has_no_black_bars(qapp):
    tall = QPixmap(90, 160)
    tall.fill(Qt.white)
    image = pictures.without_bars(tall, QSize(320, 180)).toImage()
    assert image.size() == QSize(320, 180)
    assert image.pixelColor(160, 90) == QColor("white") and image.pixelColor(5, 90).lightness() > 60


def test_thumbnails_are_kept_on_disk(qapp, tmp_path):
    source = tmp_path / "foto.png"
    picture = QImage(400, 300, QImage.Format_RGB32)
    picture.fill(QColor("#ff8800"))
    picture.save(str(source))
    maker = pictures.Thumbnails(str(tmp_path / "thumbs"))
    first = maker._make(str(source), None)
    assert first.size() == pictures.THUMBNAIL and len(list((tmp_path / "thumbs").iterdir())) == 1
    assert maker._make(str(source), None).size() == pictures.THUMBNAIL
    received = []
    maker.ready.connect(lambda path, image: received.append(path))
    maker.ask([str(tmp_path / "nao-existe.png"), str(source)])
    for _ in range(200):
        qapp.processEvents()
        if len(received) == 2:
            break
        import time
        time.sleep(0.01)
    maker.close()
    assert received[-1] == str(source)
