"""Output size, monitor detection, preview kept apart from the output, sound."""

from __future__ import annotations

import http.server
import json
import threading
import time

import pytest
from PyQt5.QtCore import QRect, QTimer
from PyQt5.QtGui import QColor, QPixmap
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QProgressDialog, QWidget

import main_window
from background_tasks import fetch_url_in_background
from output_layout import fit_sizes, sizes_with_new_part
from projection_settings_dialog import ProjectionSettingsDialog


class Screen:
    def __init__(self, x, width, height):
        self.rect = QRect(x, 0, width, height)

    def geometry(self):
        return self.rect

    def name(self):
        return f"M{self.rect.x()}"


@pytest.fixture
def screens(monkeypatch):
    found = [Screen(0, 1366, 768), Screen(1366, 1280, 800)]
    monkeypatch.setattr(main_window.QApplication, "screens", staticmethod(lambda: found))
    return found


@pytest.fixture
def image(tmp_path, qapp):
    def build(name):
        pixmap = QPixmap(20, 20)
        pixmap.fill(QColor("red"))
        pixmap.save(str(tmp_path / name))
        return str(tmp_path / name)

    return build


def output(window):
    return window.projection_window.width(), window.projection_window.height()


# --- sizes ----------------------------------------------------------------
@pytest.mark.parametrize("width", [1920, 1366, 1280, 1024, 1919])
@pytest.mark.parametrize("parts", [1, 2, 3, 7, 12])
def test_parts_always_fill_the_output(width, parts):
    sizes = fit_sizes([(640, 1080)] * parts, width, 768)
    assert sum(w for w, _ in sizes) == width
    assert max(w for w, _ in sizes) - min(w for w, _ in sizes) <= 1
    assert {h for _, h in sizes} == {768}


def test_proportions_are_kept():
    assert fit_sizes([(320, 1080), (1280, 540), (320, 1080)], 960, 600) == [(160, 600), (640, 300), (160, 600)]


def test_new_part_with_fixed_sizes():
    assert sizes_with_new_part([(1000, 500)], 1920, 160, False) == [(1000, 500), (920, 500)]
    assert sizes_with_new_part([(1920, 500)], 1920, 160, False) == [(960, 500), (960, 500)]
    assert sizes_with_new_part([(1700, 500), (220, 500)], 1920, 160, False) is None


def test_first_run_uses_the_whole_projector(screens, make_window, boxes):
    window = make_window()
    assert window.monitor_combo.currentIndex() == 1
    assert window.panel_sizes() == [(1280, 800)]
    window.add_part()
    window.add_part()
    assert sum(w for w, _ in window.panel_sizes()) == 1280
    window.remove_part()
    assert window.panel_sizes() == [(640, 800), (640, 800)]
    window.toggle_fullscreen()
    assert window.is_projection_active() and output(window) == (1280, 800)
    assert not boxes


def test_ready_layouts_fit_a_smaller_projector(screens, make_window, boxes):
    window = make_window()
    for row in range(window.layout_preset_combo.count()):
        window.layout_preset_combo.setCurrentIndex(row)
        window.apply_selected_layout_preset()
        assert len(window.panel_sizes()) == len(window.selected_layout_preset()["panels"])
        assert sum(w for w, _ in window.panel_sizes()) == 1280
    assert not boxes


def test_projector_plugged_in_changed_and_unplugged(screens, make_window):
    projector = screens.pop()
    window = make_window()
    assert window.monitor_combo.count() == 1
    screens.append(projector)
    window.detect_output()
    assert window.panel_sizes() == [(1280, 800)]
    window.toggle_fullscreen()
    projector.rect = QRect(1366, 0, 1024, 768)
    window.refresh_monitors()
    assert window.panel_sizes() == [(1024, 768)] and output(window) == (1024, 768)
    assert window.is_projection_active()

    screens.pop()
    window.refresh_monitors()
    assert not window.is_projection_active()
    window.toggle_fullscreen()
    assert not window.is_projection_active()  # never opens over the operator's screen
    screens.append(projector)
    window.refresh_monitors()
    assert window.monitor_combo.currentIndex() == 1
    window.toggle_fullscreen()
    assert window.is_projection_active()


def test_detect_without_projector_explains(screens, make_window, boxes):
    screens.pop()
    make_window().detect_output()
    assert "Windows+P" in boxes[0][1]


def test_fixed_sizes_are_respected(screens, make_window):
    window = make_window()
    window.auto_fit = False
    window.apply_panel_sizes([(500, 300)])
    window.toggle_fullscreen()
    assert window.panel_sizes() == [(500, 300)]
    assert output(window) == (1280, 800)  # black around the part, never the desktop
    data = json.loads(json.dumps(window.session_data()))
    other = make_window()
    other.apply_session_data(data)
    assert not other.auto_fit and other.panel_sizes() == [(500, 300)]


def test_test_pattern_opens_and_closes(screens, make_window, monkeypatch):
    monkeypatch.setattr(main_window, "OUTPUT_TEST_MS", 100)
    window = make_window()
    window.test_output()
    assert window.projection_window.isVisible() and not window.is_projection_active()
    assert window.projection_window.test_pattern.isVisible()
    QTest.qWait(250)
    assert not window.projection_window.isVisible()
    window.toggle_fullscreen()
    assert window.is_projection_active() and not window.projection_window.test_pattern.isVisible()


def test_settings_dialog_in_percent(qapp):
    dialog = ProjectionSettingsDialog([(960, 1080), (960, 1080)], output_size=(1920, 1080), auto_fit=True)
    dialog.size_inputs[0][0].setValue(25)
    dialog.size_inputs[1][0].setValue(75)
    assert dialog.panel_sizes() == [(480, 1080), (1440, 1080)]
    dialog.fit_checkbox.setChecked(False)
    assert not dialog.auto_fit() and dialog.panel_sizes() == [(480, 1080), (1440, 1080)]
    dialog.size_inputs[0][0].setValue(1000)
    assert not dialog.buttons.button(dialog.buttons.Ok).isEnabled()


# --- preview and output ----------------------------------------------------
def test_preview_only_reaches_the_audience_when_sent(window, image):
    first, second = image("a.png"), image("b.png")
    window.load_panel_media(0, first, announce=False)
    assert not window.send_panel_to_live(0)  # output closed
    window.toggle_fullscreen()
    target = window.projection_window.media_widgets[0]
    assert target.current_path.endswith("a.png")
    window.load_panel_media(0, second, announce=False)
    window.load_text_to_panel(0, "t", "corpo")
    window.clear_panel(0)
    window.load_panel_media(0, second, announce=False)
    assert target.current_path.endswith("a.png")
    assert window.send_live_buttons[0].text() == main_window.SEND_TEXT
    window.send_selected_to_live()
    assert target.current_path.endswith("b.png")
    assert "No telão" in window.send_live_buttons[0].text()


def test_list_on_the_output_keeps_advancing(window, image):
    window.playlists[0] = [image("a.png"), image("b.png")]
    window.load_panel_media(0, window.playlists[0][0], announce=False)
    window.toggle_fullscreen()
    window.advance_image_playlists()
    assert window.projection_window.media_widgets[0].current_path.endswith("b.png")
    window.load_panel_media(0, window.playlists[0][0], announce=False)  # only prepared
    window.advance_image_playlists()
    assert window.projection_window.media_widgets[0].current_path.endswith("b.png")


def test_arrows_leave_a_prepared_preview_alone(window, image):
    window.songs = [{"title": "S", "sections": [{"name": "1", "text": "um"}, {"name": "2", "text": "dois"}]}]
    window.project_text_descriptor_live(window.build_song_section_descriptor(window.songs[0], 0), 0)
    window.load_panel_media(0, image("a.png"), announce=False)
    assert window.navigate_live_text_content(1)
    assert "dois" in window.projection_window.media_widgets[0].current_text_body
    assert window.media_widgets[0].current_path.endswith("a.png")
    window.send_panel_to_live(0)
    assert not window.navigate_live_text_content(1)  # the song is no longer on the output


def test_only_the_output_is_heard(window):
    window.toggle_fullscreen()
    preview, target = window.media_widgets[0], window.projection_window.media_widgets[0]
    assert (preview._muted, target._muted) == (False, True)
    window.prepare_preview_change(0)
    assert (preview._muted, target._muted) == (True, False)
    window.send_panel_to_live(0)
    assert (preview._muted, target._muted) == (False, True)
    window.prepare_preview_change(0)
    window.toggle_fullscreen()  # output closed
    assert (preview._muted, target._muted) == (False, True)


def test_output_video_is_not_paused_by_an_old_snapshot(window, monkeypatch, tmp_path):
    video = tmp_path / "v.mp4"
    video.write_bytes(b"")
    target = window.projection_window.media_widgets[0]
    calls = []
    monkeypatch.setattr(target, "pause", lambda: calls.append("pause"))
    window.load_panel_media(0, str(video), announce=False)
    monkeypatch.setattr(window.media_widgets[0], "is_playing", lambda: False)  # still opening
    monkeypatch.setattr(window.media_widgets[0], "is_paused", lambda: False)
    window.toggle_fullscreen()
    window.prepare_preview_change(0)
    QTest.qWait(500)
    assert target.current_type == "video" and not calls


def test_empty_part_shows_nothing_to_the_audience(window):
    assert "Sem conteúdo" in window.media_widgets[0].label_image.text()
    assert window.projection_window.media_widgets[0].label_image.text() == ""


def test_preview_text_is_scaled(screens, make_window):
    window = make_window()
    window.load_text_to_panel(0, "t", "corpo")
    preview = window.media_widgets[0]
    assert preview.content_scale == pytest.approx(340 / 1280, rel=0.02)
    assert preview.text_label.key[1:] == (preview.panel_width, preview.panel_height, preview.output_size), "composed as in the output"
    window.toggle_fullscreen()
    output = window.projection_window.media_widgets[0]
    assert output.text_label.text() == preview.text_label.text() and output.text_label.image.width() == output.panel_width


# --- Bible and online search -------------------------------------------------
def test_reimported_bible_is_not_duplicated(make_window, monkeypatch, tmp_path):
    from pathlib import Path

    def write(folder, text):
        (tmp_path / folder).mkdir()
        path = tmp_path / folder / f"{folder}.json"
        book = {"name": "Gênesis", "chapters": [{"number": 1, "verses": [{"number": 1, "text": text}]}]}
        path.write_text(json.dumps({"version": "Minha", "books": [book]}), encoding="utf-8")
        return str(path)

    window = make_window()
    for name, text in (("um", "velho"), ("dois", "novo")):
        chosen = write(name, text)
        monkeypatch.setattr("bible_library.QFileDialog.getOpenFileName", lambda *a, c=chosen: (c, ""))
        window.import_bible_json()
    assert len(list(Path(window.data_path("bibles")).glob("*.json"))) == 1
    versions = make_window().bible_versions
    assert len(versions) == 1
    assert "novo" in json.dumps(versions[0], ensure_ascii=False)


@pytest.fixture
def server():
    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path == "/slow":
                time.sleep(3)
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=latin-1")
            self.end_headers()
            try:
                if self.path == "/big":
                    for _ in range(12):
                        self.wfile.write(b"x" * 1024 * 1024)
                else:
                    self.wfile.write(b"ok")
            except OSError:
                pass

        def log_message(self, *_args):
            pass

    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    httpd.daemon_threads = True
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_port}"
    httpd.shutdown()


def test_fetch_and_its_limits(qapp, server, tmp_path):
    parent = QWidget()
    assert fetch_url_in_background(parent, server + "/page") == (b"ok", "latin-1")
    assert fetch_url_in_background(parent, server + "/big") == (None, None)
    secret = tmp_path / "x.txt"
    secret.write_text("x")
    assert fetch_url_in_background(parent, secret.as_uri()) == (None, None)


def test_cancelled_fetch_returns_at_once(qapp, server):
    parent = QWidget()
    QTimer.singleShot(400, lambda: parent.findChild(QProgressDialog).canceled.emit())
    start = time.monotonic()
    assert fetch_url_in_background(parent, server + "/slow") == (None, None)
    assert time.monotonic() - start < 1.5
