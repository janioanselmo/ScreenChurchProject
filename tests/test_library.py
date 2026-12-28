"""The library is an index: taking an item out never touches the user's file."""

from __future__ import annotations

import main_window
import pytest


@pytest.fixture
def files(tmp_path):
    """Files inside the data folder and outside it (USB drive, Desktop...)."""
    contents = {
        "data/media/videos/culto.mp4": b"video",
        "data/media/images/foto.png": b"imagem",
        "data/media/backgrounds/images/fundo.png": b"fundo",
        "data/songs/boa.txt": "Título: Boa\n\nletra".encode("utf-8"),
        "pendrive/louvor.mp4": b"outro video",
    }
    paths = {}
    for name, content in contents.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        paths[path] = content
    return paths


def intact(files):
    return all(path.is_file() and path.read_bytes() == content for path, content in files.items())


def test_removing_each_media_keeps_the_files(make_window, files, tmp_path):
    window = make_window()
    window.register_media_reference(str(tmp_path / "pendrive" / "louvor.mp4"))
    window.refresh_media_list()
    assert window.media_list.count() == 4
    while window.media_list.count():
        window.media_list.setCurrentRow(0)
        window.remove_selected_media_from_library()
    assert window.media_library == []
    assert intact(files)


def test_clearing_the_media_library_keeps_the_files(make_window, files, boxes):
    window = make_window()
    boxes.answer = main_window.QMessageBox.Yes
    window.clear_media_library()
    assert window.media_library == []
    assert intact(files)


def test_removing_a_song_keeps_the_file(make_window, files, boxes):
    window = make_window()
    boxes.answer = main_window.QMessageBox.Yes
    window.refresh_song_list()
    window.song_list.setCurrentRow(0)
    window.delete_current_song()
    assert window.songs == []
    assert intact(files)
