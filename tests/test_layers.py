"""Layers: order, opacity, one composition for preview and output, no side effects."""

from __future__ import annotations

import threading

import layers
import layers_dialog
import media_widget
import pytest
from PyQt5.QtCore import QEvent, QPoint, QSize, Qt
from PyQt5.QtGui import QColor, QImage, QKeyEvent

SIZE = QSize(64, 36)


@pytest.fixture
def fake_vlc(monkeypatch):
    """The composition exists, but nothing is decoded."""
    monkeypatch.setattr(layers, "available", lambda: True)
    monkeypatch.setattr(layers.Compositor, "_run", lambda self: None)
    monkeypatch.setattr(layers.Compositor, "_shared", {})


@pytest.fixture
def clips(tmp_path):
    folder = tmp_path / "data" / "media" / "videos"
    folder.mkdir(parents=True, exist_ok=True)
    paths = [folder / "baixo.mp4", folder / "cima.mp4"]
    for path in paths:
        path.write_bytes(b"x")
    return [str(path) for path in paths]


def descriptor(clips, **extra):
    videos = [{"path": clips[0], "opacity": 1.0}, {"path": clips[1], "opacity": 0.5}]
    return dict(layers.new_layers_descriptor(videos, {"body": "Santo", "options": {}}), **extra)


def layer(color, opacity, size=SIZE):
    image = QImage(size, QImage.Format_RGB32)
    image.fill(QColor(color))
    video = layers.VideoLayer.__new__(layers.VideoLayer)
    video._lock, video._images, video._latest, video._reading = threading.Lock(), [image], 0, -1
    video.opacity, video.frames, video.covers = opacity, 1, size == SIZE
    video.position = QPoint((SIZE.width() - size.width()) // 2, (SIZE.height() - size.height()) // 2)
    return video


def compose(*video_layers, html=""):
    compositor = layers.Compositor([], SIZE, True)
    compositor._layers = list(video_layers)
    compositor.set_text("telão", html)
    compositor._rings = {html: compositor._new_ring(html)}
    for image in compositor._rings[html][0]:
        image.fill(QColor("magenta"))
    compositor.compose()
    return compositor.images[html]


def near(color, expected):
    return all(abs(a - b) <= 2 for a, b in zip(color.getRgb()[:3], expected))


# --- composition ----------------------------------------------------------
def test_opacity_and_order(qapp):
    assert near(compose(layer("red", 1), layer("blue", 0.5)).pixelColor(5, 5), (128, 0, 128))
    assert near(compose(layer("red", 1), layer("blue", 0.25)).pixelColor(5, 5), (191, 0, 64))
    assert near(compose(layer("blue", 1), layer("red", 0.25)).pixelColor(5, 5), (64, 0, 191))
    assert near(compose(layer("red", 1), layer("blue", 1)).pixelColor(5, 5), (0, 0, 255))


def test_nothing_from_the_previous_frame_remains(qapp):
    assert near(compose(layer("red", 0.5)).pixelColor(5, 5), (128, 0, 0))
    narrow = compose(layer("red", 1, QSize(20, 36)))
    assert near(narrow.pixelColor(2, 5), (0, 0, 0)) and near(narrow.pixelColor(32, 5), (255, 0, 0))


def test_text_goes_over_the_videos(qapp, monkeypatch):
    monkeypatch.setattr(layers, "TEXT_PADDING", 0)
    # A table and not letters: the offline Qt platform may have no fonts.
    image = compose(layer("red", 1), html="<table bgcolor='#ffffff' cellpadding='9'><tr><td></td></tr></table>")
    veil = 255 - layers.TEXT_VEIL.alpha()
    assert near(image.pixelColor(62, 1), (veil, 0, 0))
    assert near(image.pixelColor(8, 8), (255, 255, 255))


def test_layers_are_cleaned():
    cleaned = layers.normalize_layers([{"path": "a", "opacity": 7}, {}, None, {"path": "b", "opacity": "x"}, {"path": "c"}])
    assert cleaned == [{"path": "a", "opacity": 1.0}, {"path": "b", "opacity": 1.0}]


# --- parts ----------------------------------------------------------------
def test_part_without_layers_does_not_load_anything(window):
    widget = window.media_widgets[0]
    widget.load_text("t", "corpo")
    widget.clear_media()
    assert widget.layers_view is None and widget.compositor is None


def test_preview_and_output_show_the_same_composition(window, clips, fake_vlc):
    window.toggle_fullscreen()
    window.load_layers_to_panel(0, descriptor(clips))
    preview, output = window.media_widgets[0], window.projection_window.media_widgets[0]
    assert output.compositor is None, "the audience only sees what was sent"
    window.send_panel_to_live(0)
    assert output.compositor is preview.compositor
    assert preview.compositor.users == 2
    size = preview.compositor.size
    assert (size.width(), size.height()) == window.panel_sizes()[0]


def test_changing_the_preview_keeps_the_output(window, clips, fake_vlc):
    window.toggle_fullscreen()
    window.load_layers_to_panel(0, descriptor(clips))
    window.send_panel_to_live(0)
    output = window.projection_window.media_widgets[0]
    live = output.compositor
    window.load_layers_to_panel(0, descriptor(clips[::-1]))
    assert output.compositor is live and live.users == 1
    assert window.media_widgets[0].compositor is not live
    window.clear_all_live()
    assert output.compositor is None and live.users == 0 and live._stop.is_set()


def test_blackout_hides_and_brings_the_layers_back(window, clips, fake_vlc):
    window.toggle_fullscreen()
    window.load_layers_to_panel(0, descriptor(clips))
    window.send_panel_to_live(0)
    output = window.projection_window.media_widgets[0]
    output.set_blackout(True)
    assert output.stacked.currentWidget() is output.blackout_label
    output.set_blackout(False)
    assert output.stacked.currentWidget() is output.layers_view


def test_pause_and_loop(window, clips, fake_vlc):
    window.load_layers_to_panel(0, descriptor(clips))
    widget = window.media_widgets[0]
    window.pause_video(0)
    assert widget.is_paused() and not widget.compositor.playing
    window.play_video(0)
    assert widget.is_playing()
    window.set_loop_enabled(False)
    assert widget.compositor.loop is False
    assert not window.video_control_sets[0]["play"].isHidden()
    assert window.video_control_sets[0]["slider"].isHidden()


def test_new_output_size_composes_again(window, clips, fake_vlc):
    window.load_layers_to_panel(0, descriptor(clips))
    window.auto_fit = False
    window.apply_panel_sizes([(800, 600)], validate=False)
    size = window.media_widgets[0].compositor.size
    assert (size.width(), size.height()) == window.panel_sizes()[0] == (800, 600)


def test_session_keeps_layers_with_paths_of_the_data_folder(window, clips, fake_vlc):
    window.load_layers_to_panel(0, descriptor(clips))
    data = window.session_data()
    stored = data["preview_descriptors"][0]
    assert [v["path"] for v in stored["videos"]] == ["media/videos/baixo.mp4", "media/videos/cima.mp4"]
    window.media_widgets[0].clear_media()
    window.apply_session_data(data)
    again = window.media_widgets[0].media_descriptor()
    assert [v["path"] for v in again["videos"]] == clips
    assert [v["opacity"] for v in again["videos"]] == [1.0, 0.5]
    assert again["text"]["body"] == "Santo"


def test_missing_video_and_missing_vlc_warn(window, clips, fake_vlc, boxes, monkeypatch):
    window.load_layers_to_panel(0, layers.new_layers_descriptor([{"path": "C:/nao/existe.mp4"}]))
    assert window.media_widgets[0].current_type == "" and "existe.mp4" in boxes[-1][1]
    monkeypatch.setattr(layers, "available", lambda: False)
    window.load_layers_to_panel(0, descriptor(clips))
    assert "VLC" in boxes[-1][1]


# --- dialog ---------------------------------------------------------------
def test_dialog_swaps_and_returns_the_layers(qapp, clips):
    dialog = layers_dialog.LayersDialog(descriptor(clips)["videos"], {"body": "Oi", "options": {"text_color": "#ff0", "_navigation": {}}})
    dialog.swap_videos()
    assert dialog.videos() == [{"path": clips[1], "opacity": 0.5}, {"path": clips[0], "opacity": 1.0}]
    text = dialog.text()
    assert text["body"] == "Oi" and text["options"] == {"text_color": "#ff0", "font_size": layers_dialog.DEFAULT_FONT_SIZE}
    dialog.set_video(0, "")
    dialog.set_video(1, "")
    assert not dialog.ok_button.isEnabled()
    dialog.text_edit.clear()
    assert dialog.text() == {}


# --- lyrics and Bible over the videos ---------------------------------------
SONG = {"title": "Graça", "author": "Autor", "lyrics": "um\n\ndois\n\ntrês"}
BIBLE = {
    "name": "Teste",
    "books": [{"name": "João", "chapters": [{"number": 3, "verses": [
        {"number": 16, "text": "dezesseis"}, {"number": 17, "text": "dezessete"},
    ]}]}],
}


def slide(window, index):
    if not window.find_song_by_title(SONG["title"]):
        window.upsert_imported_songs([SONG])
    return window.build_song_section_descriptor(window.find_song_by_title(SONG["title"]), index)


def verse(window, index=0):
    window.bible_versions = [BIBLE]
    return window.build_bible_verse_descriptor(BIBLE, {"book_index": 0, "chapter_index": 0, "verse_index": index})


def live(window, index=0):
    return window.projection_window.media_widgets[index]


def body(widget):
    descriptor = widget.media_descriptor()
    assert descriptor["type"] == "layers"
    return descriptor["text"].get("body")


def arrow(qapp, window, key):
    qapp.sendEvent(window, QKeyEvent(QEvent.KeyPress, key, Qt.NoModifier))


@pytest.fixture
def sent(window, clips, fake_vlc):
    """The videos are already on the output."""
    window.toggle_fullscreen()
    window.load_layers_to_panel(0, descriptor(clips))
    window.send_panel_to_live(0)
    return window


def test_lyrics_go_over_the_videos_and_the_arrows_change_them(qapp, sent):
    videos = live(sent).compositor
    sent.project_text_descriptor_live(slide(sent, 1), 0)
    assert body(live(sent)) == body(sent.media_widgets[0]) == "um"
    arrow(qapp, sent, Qt.Key_Right)
    assert body(live(sent)) == body(sent.media_widgets[0]) == "dois"
    arrow(qapp, sent, Qt.Key_Down)
    arrow(qapp, sent, Qt.Key_Right)  # after the last slide nothing changes
    assert body(live(sent)) == "três"
    arrow(qapp, sent, Qt.Key_Left)
    assert body(live(sent)) == "dois"
    assert live(sent).compositor is videos and not videos._stop.is_set(), "the videos did not restart"
    assert set(videos.texts()) == {live(sent).layers_view.html}


def test_bible_goes_over_the_videos_and_the_arrows_change_it(qapp, sent):
    videos = live(sent).compositor
    sent.project_text_descriptor_live(verse(sent), 0)
    arrow(qapp, sent, Qt.Key_Right)
    text = live(sent).media_descriptor()["text"]
    assert (text["title"], text["body"], text["footer"]) == ("João 3:17", "17. dezessete", "Teste")
    arrow(qapp, sent, Qt.Key_Left)
    assert body(live(sent)) == "16. dezesseis" and live(sent).compositor is videos


def test_text_in_the_preview_waits_to_be_sent(sent):
    videos = live(sent).compositor
    sent.load_descriptor_to_preview(slide(sent, 1), 0)
    assert body(sent.media_widgets[0]) == "um" and body(live(sent)) == "Santo"
    assert live(sent).layers_view.html != sent.media_widgets[0].layers_view.html
    assert len(videos.texts()) == 2, "the same videos, with a text for each view"
    sent.send_panel_to_live(0)
    assert body(live(sent)) == "um" and live(sent).compositor is videos
    assert len(videos.texts()) == 1


def test_arrows_keep_the_text_prepared_in_the_preview(qapp, sent):
    sent.project_text_descriptor_live(slide(sent, 1), 0)
    sent.load_descriptor_to_preview(verse(sent), 0)
    arrow(qapp, sent, Qt.Key_Right)
    assert body(live(sent)) == "dois" and body(sent.media_widgets[0]) == "16. dezesseis"


def test_videos_waiting_in_the_preview_never_go_along_with_the_text(qapp, sent, clips):
    videos = live(sent).compositor
    sent.load_layers_to_panel(0, descriptor(clips[::-1]))
    waiting = sent.media_widgets[0].compositor
    sent.project_text_descriptor_live(slide(sent, 1), 0)
    arrow(qapp, sent, Qt.Key_Right)
    assert body(live(sent)) == "dois" and live(sent).compositor is videos
    assert sent.media_widgets[0].compositor is waiting and not sent.is_linked(0)

    sent.clear_all_live()
    sent.project_text_descriptor_live(slide(sent, 1), 0)
    assert live(sent).media_descriptor()["type"] == "text"
    assert sent.media_widgets[0].compositor is waiting


def test_opening_the_output_with_a_slide_takes_the_videos(window, clips, fake_vlc):
    window.load_layers_to_panel(0, descriptor(clips))
    window.project_text_descriptor_live(slide(window, 1), 0)
    assert body(live(window)) == "um" and live(window).compositor is window.media_widgets[0].compositor


def test_part_without_layers_keeps_the_normal_text(qapp, window, fake_vlc):
    window.project_text_descriptor_live(slide(window, 1), 0)
    arrow(qapp, window, Qt.Key_Right)
    assert live(window).media_descriptor()["type"] == "text"
    assert live(window).media_descriptor()["body"] == "dois"
    assert live(window).layers_view is None


def test_arrow_does_not_undo_the_blackout_of_the_layers(qapp, sent):
    sent.project_text_descriptor_live(slide(sent, 1), 0)
    live(sent).set_blackout(True)
    arrow(qapp, sent, Qt.Key_Right)
    assert body(live(sent)) == "dois" and live(sent).blackout_enabled
    assert live(sent).stacked.currentWidget() is live(sent).blackout_label


def test_service_item_goes_over_the_videos_without_reaching_the_output(sent):
    sent.service_items = [{"label": "x", "descriptor": slide(sent, 2)}]
    sent.refresh_service_list()
    sent.load_service_item_to_preview(sent.service_list.item(0))
    assert body(sent.media_widgets[0]) == "dois" and body(live(sent)) == "Santo"
    assert not sent.is_linked(0)


def test_text_case_reaches_the_text_over_the_videos(qapp, sent):
    sent.project_text_descriptor_live(slide(sent, 1), 0)
    sent.apply_text_case_to_kind("letra", "upper")
    assert ">UM<" in live(sent).layers_view.html
    arrow(qapp, sent, Qt.Key_Right)
    assert ">DOIS<" in live(sent).layers_view.html


def test_dialog_keeps_the_arrows_and_the_videos_when_the_text_is_the_same(sent, monkeypatch):
    sent.project_text_descriptor_live(slide(sent, 1), 0)
    videos = sent.media_widgets[0].compositor
    text = sent.media_widgets[0].media_descriptor()["text"]
    dialog = layers_dialog.LayersDialog(sent.media_widgets[0].media_descriptor()["videos"], text)
    assert dialog.text()["options"]["_navigation"]["section_index"] == 1
    dialog.text_edit.setPlainText("outro")
    assert "_navigation" not in dialog.text()["options"]
    monkeypatch.setattr(layers_dialog.LayersDialog, "exec_", lambda self: self.Accepted)
    sent.open_layers(0)
    assert sent.media_widgets[0].compositor is videos


def test_each_view_gets_its_own_text_from_one_composition(qapp, monkeypatch):
    monkeypatch.setattr(layers, "TEXT_PADDING", 0)
    white, green = (f"<table bgcolor='{c}' cellpadding='9'><tr><td></td></tr></table>" for c in ("#ffffff", "#00ff00"))
    compositor = layers.Compositor([], SIZE, True)
    compositor._layers = [layer("red", 1)]
    compositor.set_text("prévia", white)
    compositor.set_text("telão", green)
    compositor.compose()
    assert near(compositor.images[white].pixelColor(8, 8), (255, 255, 255))
    assert near(compositor.images[green].pixelColor(8, 8), (0, 255, 0))
    assert near(compositor.images[green].pixelColor(62, 1), (255 - layers.TEXT_VEIL.alpha(), 0, 0))
    compositor.set_text("prévia", green)
    compositor.compose()
    assert set(compositor.images) == {green}


def test_a_broken_video_does_not_take_the_text_away(qapp):
    class Player:
        def __init__(self, state):
            self.state = state

        def get_state(self):
            return self.state

    class Vlc:
        class State:
            Error, Ended, Playing = "error", "ended", "playing"

    broken, good = layer("red", 1), layer("blue", 1)
    broken.path, broken.player, good.player = "a/ruim.mp4", Player("error"), Player("playing")
    broken.close = lambda: None
    compositor = layers.Compositor([], SIZE, True)
    compositor._layers = [broken, good]
    messages = []
    compositor.failed.connect(messages.append)
    original, layers.vlc = layers.vlc, Vlc
    try:
        compositor._watch_players(True)
    finally:
        layers.vlc = original
    assert compositor._layers == [good] and "ruim.mp4" in messages[0]


def test_bible_looks_reach_the_text_over_the_videos_and_stay_with_the_arrows(qapp, sent):
    sent.project_text_descriptor_live(verse(sent), 0)
    sent.open_bible_window()
    sent.bible_dialog.bible_text_color = "#ffcc00"
    sent.bible_dialog.bible_background_path = "C:/fundo.png"
    sent.bible_dialog.apply_bible_style_to_existing()
    for _ in range(2):
        text = live(sent).media_descriptor()["text"]
        assert text["options"]["text_color"] == "#ffcc00" and "background_path" not in text["options"]
        assert "#ffcc00" in live(sent).layers_view.html
        arrow(qapp, sent, Qt.Key_Right)
    assert body(live(sent)) == "17. dezessete"


# --- Video behind a song or Bible text --------------------------------------
def test_text_does_not_cover_its_video_background(qapp, fake_vlc, clips):
    """VLC used to draw in a window of its own, below the opaque one of the text."""
    widget = media_widget.MediaWidget(1, show_overlay=False)
    widget.set_panel_size(320, 180)
    widget.load_text("", "verso", options={"background_type": "video", "background_path": clips[0]})
    view = widget.text_background_stack.currentWidget()
    frame = QImage(QSize(320, 180), QImage.Format_RGB32)
    frame.fill(QColor("red"))
    view.compositor.images = {"": frame}
    widget.resize(320, 180)
    widget.show()
    qapp.processEvents()
    color = widget.grab().toImage().pixelColor(5, 5).getRgb()
    assert color[0] > 100 and color[1] < 10  # red under the veil
    widget.cleanup()
    widget.deleteLater()


def test_text_background_video_goes_on_between_slides(qapp, fake_vlc, clips):
    options = {"background_type": "video", "background_path": clips[0]}
    preview, output = media_widget.MediaWidget(1), media_widget.MediaWidget(1, show_overlay=False)
    output.set_panel_size(640, 360)
    preview.set_panel_size(320, 180)
    preview.output_size = (640, 360)
    preview.load_text("", "um", options=options)
    output.load_text("", "um", options=options)
    first = output.text_background_compositor
    assert first is preview.text_background_compositor and first.loop
    output.load_text("", "dois", options=options)
    assert output.text_background_compositor is first and first.users == 2
    output.load_text("", "sem fundo")
    preview.clear_media()
    assert first.users == 0 and output.text_background_compositor is None
    for widget in (preview, output):
        widget.cleanup()
        widget.deleteLater()
