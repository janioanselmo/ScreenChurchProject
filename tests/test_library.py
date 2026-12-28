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


# --- a removed item stays out of the list after reopening -------------------
def names(window):
    return sorted(path.replace("\\", "/").rsplit("/", 1)[-1] for path in window.media_library)


def remove_media(window, name):
    window.refresh_media_list()
    for row in range(window.media_list.count()):
        if window.media_list.item(row).text() == name:
            window.media_list.setCurrentRow(row)
            window.remove_selected_media_from_library()
            return
    raise AssertionError(name)


def test_removed_media_stays_hidden(make_window, files):
    remove_media(make_window(), "culto.mp4")
    window = make_window()
    assert names(window) == ["foto.png", "fundo.png"]
    window.reload_local_libraries()
    assert names(window) == ["foto.png", "fundo.png"]
    assert names(make_window()) == ["foto.png", "fundo.png"]
    assert intact(files)


def test_cleared_library_stays_empty_and_accepts_new_files(make_window, files, boxes, tmp_path):
    window = make_window()
    boxes.answer = main_window.QMessageBox.Yes
    window.clear_media_library()
    (tmp_path / "data/media/images/nova.png").write_bytes(b"nova")
    assert names(make_window()) == ["nova.png"]
    assert intact(files)


@pytest.mark.parametrize("add", ["add_to_media_library", "register_media_reference"])
def test_adding_again_brings_the_media_back(make_window, files, tmp_path, add):
    window = make_window()
    remove_media(window, "culto.mp4")
    getattr(window, add)(str(tmp_path / "data/media/videos/culto.mp4"))
    window.save_local_libraries()
    assert "culto.mp4" in names(window) and "culto.mp4" in names(make_window())


def test_adding_the_original_again_does_not_duplicate_the_copy(make_window, tmp_path):
    original = tmp_path / "pendrive.mp4"
    original.write_bytes(b"video")
    window = make_window()
    window.add_to_media_library(str(original))
    remove_media(window, "pendrive.mp4")
    window.add_to_media_library(str(original))
    assert names(window) == ["pendrive.mp4"]
    remove_media(window, "pendrive.mp4")
    original.write_bytes(b"outro")  # same name and size, another content
    window.add_to_media_library(str(original))
    assert names(window) == ["pendrive_2.mp4"]
    assert (tmp_path / "data/media/videos/pendrive.mp4").read_bytes() == b"video"


def test_new_file_with_the_name_of_a_deleted_one_appears(make_window, files, tmp_path):
    video = tmp_path / "data/media/videos/culto.mp4"
    remove_media(make_window(), "culto.mp4")
    video.unlink()
    make_window()
    video.write_bytes(b"novo")
    assert "culto.mp4" in names(make_window())


def titles(window):
    return [song["title"] for song in window.songs]


def remove_song(window, boxes):
    boxes.answer = main_window.QMessageBox.Yes
    window.refresh_song_list()
    window.song_list.setCurrentRow(0)
    window.delete_current_song()


def test_removed_song_stays_hidden_until_added_again(make_window, files, boxes, tmp_path):
    remove_song(make_window(), boxes)
    window = make_window()
    assert titles(window) == []
    window.upsert_imported_songs([{"title": "Boa", "lyrics": "letra"}])
    assert titles(make_window()) == ["Boa"]
    assert intact(files)


def test_renamed_song_does_not_come_back_with_the_old_title(make_window, files):
    window = make_window()
    window.save_song_data({"title": "Ótima", "lyrics": "letra"}, previous_title="Boa")
    assert titles(make_window()) == ["Ótima"]
    assert intact(files)
