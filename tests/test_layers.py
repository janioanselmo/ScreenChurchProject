"""Layers: order, opacity, one composition for preview and output, no side effects."""

from __future__ import annotations

import threading

import layers
import layers_dialog
import pytest
from PyQt5.QtCore import QPoint, QSize
from PyQt5.QtGui import QColor, QImage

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
    compositor = layers.Compositor([], html, SIZE, True)
    compositor._layers = list(video_layers)
    image = QImage(SIZE, QImage.Format_RGB32)
    image.fill(QColor("magenta"))
    compositor._compose(image, compositor._render_text())
    return image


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
