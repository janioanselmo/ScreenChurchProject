"""Songs: import, export, same title and backgrounds per slide."""

from __future__ import annotations

import json
import os
import sqlite3
from pathlib import Path

import pytest

import song_library

EXAMPLES = Path(__file__).resolve().parents[1] / "ScreenChurchData" / "examples"


def song(title, artist="", lyrics="linha 1\n\nlinha 2", **extra):
    return {"title": title, "artist": artist, "lyrics": lyrics, **extra}


def test_txt_with_empty_metadata(window):
    text = (EXAMPLES / "musica_texto_puro_exemplo.txt").read_text(encoding="utf-8")
    parsed = window.parse_song_txt(text, "x.txt")
    assert (parsed["title"], parsed["artist"], parsed["key"]) == ("Manhã de Exemplo", "Grupo Exemplo", "")
    assert parsed["lyrics"].startswith("A MANHÃ CHEGOU")
    assert len(parsed["sections"]) == 5


def test_txt_labels_and_default_title(window):
    parsed = window.parse_song_txt("\ufeff[Refrão]\nAleluia\n\nAmém", "C:/x/Minha música.txt")
    assert parsed["title"] == "Minha música"
    assert parsed["lyrics"] == "Aleluia\n\nAmém"


def test_txt_round_trip(window):
    original = window.normalize_song_data(song("Santo", "Ana", key="G"))
    again = window.parse_song_txt(window.song_to_txt(original), "x")
    assert again == original


def test_startup_with_songs_in_the_folder(make_window, tmp_path):
    folder = tmp_path / "data" / "songs"
    folder.mkdir(parents=True)
    (folder / "boa.txt").write_text("Título: Boa\n\nletra", encoding="utf-8")
    (folder / "ansi.txt").write_bytes("Título: Ação\n\nletra".encode("latin-1"))
    (folder / "ruim.json").write_text('{"title": "X", "style": {"font_size": "grande"}}', encoding="utf-8")
    window = make_window()
    assert [s["title"] for s in window.songs] == ["Ação", "Boa"]
    assert "ruim.json" in (tmp_path / "crash.log").read_text(encoding="utf-8")


def test_import_txt_and_json_menus(window, monkeypatch, tmp_path):
    txt = tmp_path / "a.txt"
    txt.write_text("Título: A\n\nletra", encoding="utf-8")
    monkeypatch.setattr(song_library.QFileDialog, "getOpenFileNames", staticmethod(lambda *a: ([str(txt)], "")))
    window.import_songs_txt()
    listed = tmp_path / "b.json"
    listed.write_text(json.dumps([song("B"), song("B", "outro")]), encoding="utf-8")
    monkeypatch.setattr(song_library.QFileDialog, "getOpenFileName", staticmethod(lambda *a: (str(listed), "")))
    window.import_songs_json()
    assert [(s["title"], s["artist"]) for s in window.songs] == [("A", ""), ("B", "")]


@pytest.mark.parametrize("accept", [False, True])
def test_same_title_asks_before_replacing(window, boxes, accept):
    window.save_song_data(song("Santo", "Ana"))
    assert not boxes
    boxes.answer = song_library.QMessageBox.Yes if accept else song_library.QMessageBox.No
    assert window.save_song_data(song("Santo", "Bia")) is accept
    assert boxes[0][0] == "question"
    assert [s["artist"] for s in window.songs] == ["Bia" if accept else "Ana"]


def test_editing_the_same_song_does_not_ask(window, boxes):
    window.save_song_data(song("Santo", "Ana"))
    assert window.save_song_data(song("Santo", "Ana Maria"), previous_title="Santo")
    assert not boxes
    window.save_song_data(song("Outra"))
    assert window.save_song_data(song("Santo"), previous_title="Outra") is False
    assert [s["title"] for s in window.songs] == ["Outra", "Santo"]


def test_import_keeps_existing_song_when_refused(window, boxes):
    window.save_song_data(song("Santo", "Ana"))
    assert window.upsert_imported_songs([song("Santo", "Bia"), song("Nova")])
    assert [(s["title"], s["artist"]) for s in window.songs] == [("Nova", ""), ("Santo", "Ana")]


def test_background_per_slide_is_saved(make_window):
    image = {"type": "image", "path": os.path.normpath("C:/fundos/a.png")}
    video = {"type": "video", "path": os.path.normpath("C:/fundos/b.mp4")}
    window = make_window()
    editor = song_library.SongEditorDialog(window, song("Santo", "Ana", "um\n\ncoro\n\ndois\n\ncoro"))
    editor._refresh_slides()
    editor.slide_backgrounds = [image, None, None, None, video]
    window.save_song_data(editor.song_data())
    editor.deleteLater()
    saved = make_window().songs[0]
    assert [s["background"] for s in saved["sections"]] == [image, None, None, None, video]


def test_backgrounds_follow_the_text(window):
    a, b = {"type": "image", "path": "a"}, {"type": "image", "path": "b"}
    data = song("S", lyrics="novo\n\ndois\n\num")
    data["sections"] = [{"name": "Slide 2", "text": "um", "background": a}, {"name": "Slide 3", "text": "dois", "background": b}]
    assert [s["background"] for s in window.normalize_song_data(data)["sections"]] == [None, None, b, a]


def test_unusable_rows_survive_a_save(make_window, tmp_path):
    first = make_window()
    db = first.database_path()
    with sqlite3.connect(db) as conn:
        conn.execute("INSERT INTO media_library(path) VALUES ('E:/pendrive/v.mp4')")
        conn.execute("INSERT INTO songs(title, data_json) VALUES ('Ruim', '{')")
        conn.execute("INSERT INTO bibles(name, path) VALUES ('NVI', 'bibles/fora.json')")
    second = make_window()
    second.save_song_data(song("Santo"))
    with sqlite3.connect(db) as conn:
        assert conn.execute("SELECT path FROM media_library").fetchall() == [("E:/pendrive/v.mp4",)]
        assert conn.execute("SELECT title FROM songs ORDER BY title").fetchall() == [("Ruim",), ("Santo",)]
        assert conn.execute("SELECT name FROM bibles").fetchall() == [("NVI",)]
