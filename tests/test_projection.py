"""Projection: blackout, reloads, video loop, layout, Bible range and service plan."""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest
from PyQt5.QtGui import QColor, QPixmap
from PyQt5.QtTest import QTest

import main_window
import media_widget
from bible_dialogs import BibleNavigatorDialog
from bible_library import BibleLibraryMixin

State = SimpleNamespace(Ended="ended", Paused="paused", Playing="playing", Stopped="stopped", Error="error")


class FakePlayer:
    """libVLC 3 behaviour: play()/set_time() do nothing after the end; pause() toggles."""

    def __init__(self, state="playing"):
        self.state = state
        self.calls = []

    def __getattr__(self, name):
        return lambda *a: self.calls.append(name) or 0

    def get_state(self):
        return self.state

    def is_playing(self):
        return self.state == "playing"

    def play(self):
        self.calls.append("play")
        if self.state != "ended":
            self.state = "playing"

    def stop(self):
        self.state = "stopped"

    def pause(self):
        self.state = {"playing": "paused", "paused": "playing"}.get(self.state, self.state)

    def set_pause(self, value):
        if self.state in ("playing", "paused"):
            self.state = "paused" if value else "playing"


def text(body, **options):
    return {"type": "text", "kind": "letra", "title": "t", "body": body, "footer": "", "options": options}


@pytest.fixture
def images(tmp_path, qapp):
    paths = []
    for name, color in (("a.png", "red"), ("b.png", "blue")):
        pixmap = QPixmap(20, 20)
        pixmap.fill(QColor(color))
        pixmap.save(str(tmp_path / name))
        paths.append(str(tmp_path / name))
    return paths


@pytest.fixture
def live(window):
    window.apply_panel_sizes([(200, 200), (200, 200)])
    window.toggle_fullscreen()
    assert window.is_projection_active()
    return window


def targets(window):
    return window.projection_window.media_widgets


# --- blackout and reloads -------------------------------------------------
def test_blackout_survives_changes_in_any_part(live, images):
    live.load_panel_media(0, images[0], announce=False)
    live.toggle_panel_blackout(0)
    live.playlists[1] = list(images)
    live.load_panel_media(1, images[0], announce=False)
    live.move_playlist(1, 1)
    live.load_panel_media(0, images[1], announce=False)
    live.send_panel_to_live(0)
    assert targets(live)[0].blackout_enabled
    assert targets(live)[0].stacked.currentWidget() is targets(live)[0].blackout_label
    assert targets(live)[0].current_path.endswith("b.png")
    assert not targets(live)[1].blackout_enabled
    live.toggle_panel_blackout(0)
    assert not targets(live)[0].blackout_enabled


def test_opening_the_projection_shows_the_content(window, images):
    window.apply_panel_sizes([(200, 200)])
    window.load_panel_media(0, images[0], announce=False)
    window.toggle_panel_blackout(0)
    window.toggle_fullscreen()
    assert not targets(window)[0].blackout_enabled


def count_loads(widget, monkeypatch):
    loads = []
    original = widget.load_from_descriptor
    monkeypatch.setattr(widget, "load_from_descriptor", lambda d: loads.append(d.get("body")) or original(d))
    return loads


def test_other_parts_are_not_reloaded(live, monkeypatch):
    live.load_descriptor_to_preview(text("um"), 0)
    loads = count_loads(targets(live)[0], monkeypatch)
    live.load_descriptor_to_preview(text("dois"), 1)
    assert loads == []


def test_arrow_loads_the_slide_once(live, monkeypatch, qapp):
    live.save_song_data({"title": "S", "lyrics": "um\n\ndois\n\ntres"})
    live.project_text_descriptor_live(live.build_song_section_descriptor(live.songs[0], 1), 0)
    QTest.qWait(250)
    loads = count_loads(targets(live)[0], monkeypatch)
    live.navigate_live_text_content(1)
    live.navigate_live_text_content(1)
    QTest.qWait(300)
    assert loads == ["dois", "tres"]
    assert targets(live)[0].current_text_body == "tres"
    assert "tres" in targets(live)[0].text_label.text()


def test_blackout_with_arrows_and_explicit_projection(live, qapp):
    live.save_song_data({"title": "S", "lyrics": "um\n\ndois"})
    descriptor = live.build_song_section_descriptor(live.songs[0], 1)
    live.project_text_descriptor_live(descriptor, 0)
    live.toggle_panel_blackout(0)
    live.navigate_live_text_content(1)
    QTest.qWait(250)
    assert targets(live)[0].blackout_enabled
    assert targets(live)[0].current_text_body == "dois"
    live.project_text_descriptor_live(descriptor, 0)
    assert not targets(live)[0].blackout_enabled


def dark(window):
    return [target.blackout_enabled for target in targets(window)]


def test_f8_darkens_again_after_a_slide_was_shown(live, qapp):
    live.save_song_data({"title": "S", "lyrics": "um\n\ndois"})
    descriptor = live.build_song_section_descriptor(live.songs[0], 1)
    live.toggle_blackout()
    assert dark(live) == [True, True] and "Mostrar" in live.blackout_button.text()
    live.project_text_descriptor_live(descriptor, 0)
    assert dark(live) == [False, True] and "Blackout" in live.blackout_button.text()
    live.toggle_blackout()
    assert dark(live) == [True, True] and "Mostrar" in live.blackout_button.text()
    live.toggle_blackout()
    assert dark(live) == [False, False] and "Blackout" in live.blackout_button.text()


def test_f8_with_a_single_part(window, qapp):
    window.apply_panel_sizes([(200, 200)])
    window.toggle_fullscreen()
    window.save_song_data({"title": "S", "lyrics": "um\n\ndois"})
    window.toggle_blackout()
    window.project_text_descriptor_live(window.build_song_section_descriptor(window.songs[0], 1), 0)
    window.toggle_blackout()
    assert dark(window) == [True]


def test_clearing_or_adding_a_part_keeps_the_blackout(live, images):
    live.toggle_blackout()
    live.clear_all_live()
    assert dark(live) == [True, True]
    live.load_panel_media(0, images[0], announce=False)
    live.send_panel_to_live(0)
    live.add_panel()
    assert dark(live) == [True, True, True]
    live.toggle_blackout()
    assert dark(live) == [False, False, False]


# --- VLC ------------------------------------------------------------------
@pytest.fixture
def vlc_widget(qapp, monkeypatch):
    widget = media_widget.MediaWidget(1)
    monkeypatch.setattr(media_widget, "vlc", SimpleNamespace(State=State))
    widget.status_timer.stop()
    widget.vlc_player = FakePlayer()
    widget.current_type = widget.current_backend = "video"
    widget.current_backend = "vlc"
    yield widget
    widget.cleanup()
    widget.deleteLater()


def test_video_loops_at_the_end(vlc_widget):
    vlc_widget.vlc_player.state = "ended"
    vlc_widget.set_loop_enabled(False)
    vlc_widget.poll_video_status()
    assert vlc_widget.vlc_player.state == "ended"
    vlc_widget.set_loop_enabled(True)
    vlc_widget.poll_video_status()
    assert vlc_widget.vlc_player.state == "playing"


def test_pause_twice_stays_paused(vlc_widget):
    vlc_widget.pause()
    vlc_widget.pause()
    assert vlc_widget.vlc_player.state == "paused"


def test_blackout_does_not_make_the_sync_seek(vlc_widget):
    source = SimpleNamespace(
        current_type="video", position_ms=lambda: 1000, is_playing=lambda: True, is_paused=lambda: False
    )
    vlc_widget.vlc_player.get_time = lambda: 1000
    vlc_widget.set_blackout(True)
    vlc_widget.vlc_player.calls.clear()
    vlc_widget.sync_video_from(source)
    assert "play" not in vlc_widget.vlc_player.calls
    assert "set_time" not in vlc_widget.vlc_player.calls
    assert vlc_widget.media_state_text() == "blackout"


# --- layout ---------------------------------------------------------------
def fake_monitors(monkeypatch, *sizes):
    screens = [
        SimpleNamespace(
            name=lambda n=n: f"M{n}",
            geometry=lambda w=w, h=h: SimpleNamespace(width=lambda: w, height=lambda: h, x=lambda: 0, y=lambda: 0),
        )
        for n, (w, h) in enumerate(sizes)
    ]
    monkeypatch.setattr(main_window.QApplication, "screens", staticmethod(lambda: screens))


SESSION = {"monitor_index": 1, "panel_sizes": [[960, 1080], [960, 1080]]}


def test_session_layout_uses_its_own_monitor(make_window, monkeypatch, boxes):
    fake_monitors(monkeypatch, (1366, 768), (1920, 1080))
    window = make_window()
    window.apply_session_data(SESSION)
    assert window.panel_sizes() == [(960, 1080), (960, 1080)]
    assert window.monitor_combo.currentIndex() == 1
    assert not boxes


def test_layout_is_kept_without_the_projector(make_window, monkeypatch, boxes):
    fake_monitors(monkeypatch, (1366, 768))
    window = make_window()
    window.apply_session_data(SESSION)
    stored = window.session_data()
    assert (stored["monitor_index"], stored["panel_sizes"]) == (1, [(960, 1080), (960, 1080)])
    assert not boxes
    window.toggle_fullscreen()
    assert not window.is_projection_active()
    assert "não está ligado" in boxes[0][1]


# --- Bible ----------------------------------------------------------------
def damarals(*abbrevs):
    return [{"abbrev": a, "chapters": [[f"v{n}" for n in range(1, 21)]]} for a in abbrevs]


def names(*abbrevs):
    return [b["name"] for b in BibleLibraryMixin().normalize_damarals_bible(damarals(*abbrevs), "x.json")["books"]]


def test_john_and_job():
    assert names("Gn", "Jo") == ["Gênesis", "João"]
    assert names("Et", "Jó", "Lc", "Jo") == ["Ester", "Jó", "Lucas", "João"]
    assert names("Et", "Jo", "Sl", "Lc", "Joa") == ["Ester", "Jó", "Salmos", "Lucas", "João"]


def test_verse_range_is_projected_and_navigated(live):
    version = live.normalize_damarals_bible(damarals("Lc", "Jo"), "NVI.json")
    live.bible_versions = [version]
    dialog = BibleNavigatorDialog(live)
    assert dialog.try_parse_reference("João 1:16-18")
    descriptor = dialog.selected_descriptor()
    assert descriptor["title"] == "João 1:16-18"
    assert descriptor["body"] == "16. v16\n17. v17\n18. v18"
    live.project_text_descriptor_live(descriptor, 0)
    live.navigate_live_text_content(1)
    assert live.live_descriptors[0]["title"] == "João 1:19"
    live.project_text_descriptor_live(descriptor, 0)
    live.navigate_live_text_content(-1)
    assert live.live_descriptors[0]["title"] == "João 1:15"
    assert dialog.try_parse_reference("João 1:3")
    assert dialog.selected_descriptor()["title"] == "João 1:3"
    dialog.deleteLater()


# --- service plan ---------------------------------------------------------
def test_new_service_asks_first(window, boxes):
    window.service_items = [{"label": "x", "descriptor": text("a")}]
    window.new_service_plan()
    assert len(window.service_items) == 1
    boxes.answer = main_window.QMessageBox.Yes
    window.new_service_plan()
    assert window.service_items == []
    boxes.clear()
    window.new_service_plan()
    assert not boxes


@pytest.mark.parametrize("content", ["{", "[]", '{"other": 1}'])
def test_invalid_service_keeps_the_current_one(window, boxes, monkeypatch, tmp_path, content):
    path = tmp_path / "culto.json"
    path.write_text(content, encoding="utf-8")
    monkeypatch.setattr(main_window.QFileDialog, "getOpenFileName", staticmethod(lambda *a: (str(path), "")))
    window.service_items = [{"label": "x", "descriptor": text("a")}]
    window.open_service_plan()
    assert len(window.service_items) == 1
    assert boxes[0][0] == "warning"


@pytest.mark.parametrize("content", ["{", "[]", '{"type": "screen_church_service", "items": []}'])
def test_invalid_session_keeps_the_current_one(window, boxes, monkeypatch, tmp_path, content):
    path = tmp_path / "sessao.json"
    monkeypatch.setattr(main_window.QFileDialog, "getOpenFileName", staticmethod(lambda *a: (str(path), "")))
    window.service_items = [{"label": "x", "descriptor": text("a")}]
    window.add_panel(panel_data={})
    panels = len(window.media_widgets)
    good = json.dumps({**window.session_data(), "panel_sizes": [[640, 480]]})

    path.write_text(content, encoding="utf-8")
    window.import_preset()
    assert (len(window.service_items), len(window.media_widgets)) == (1, panels)
    assert boxes[0][0] == "warning"

    path.write_text(good, encoding="utf-8")
    window.import_preset()
    assert len(window.media_widgets) == 1
    assert len(boxes) == 1


def test_failed_save_keeps_the_previous_file(window, monkeypatch, tmp_path, boxes):
    path = tmp_path / "culto.json"
    monkeypatch.setattr(main_window.QFileDialog, "getSaveFileName", staticmethod(lambda *a: (str(path), "")))
    window.service_items = [{"label": "x", "descriptor": text("a")}]
    window.save_service_plan()
    good = path.read_text(encoding="utf-8")
    assert json.loads(good)["items"][0]["label"] == "x"

    def disk_full(*_args, **_kwargs):
        raise OSError("disk full")

    monkeypatch.setattr(main_window.json, "dump", disk_full)
    window.save_service_plan()
    assert path.read_text(encoding="utf-8") == good
    assert "disk full" in boxes[0][1]
    assert [p.name for p in tmp_path.glob("culto*")] == ["culto.json"]
