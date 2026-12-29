"""Layers of one part: up to two videos and a text over them.

VLC normally draws straight on a window, and such a picture cannot be mixed
with anything. Here VLC decodes each video into memory, a thread composes the
frame at the real output size, and every view (operator preview and output)
shows that same frame. The text belongs to the view: a slide waiting in the
preview uses the same videos, without a second decoding, and the audience keeps
the slide that was sent. Parts without layers never load this path.
"""

from __future__ import annotations

import ctypes
import os
import threading
import time
import uuid

from PyQt5 import sip
from PyQt5.QtCore import QObject, QPoint, QRect, QSize, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QImage, QPainter
from PyQt5.QtWidgets import QWidget

try:
    import vlc
except (ImportError, OSError):
    vlc = None

import text_style
from error_handler import log_warning

FRAME_RATE = 30
POLL_SECONDS = 0.003
MAX_VIDEO_LAYERS = 2
ROTATED = 4  # libvlc_video_orient_t: from here on, a phone video on its side
FADE_SECONDS = 0.25


def available():
    return vlc is not None


def normalize_layers(videos):
    """Clean list of video layers, from the bottom to the top."""
    layers = []
    for video in videos or []:
        if not isinstance(video, dict) or not video.get("path"):
            continue
        try:
            opacity = float(video.get("opacity", 1.0))
        except (TypeError, ValueError):
            opacity = 1.0
        layers.append({"path": str(video["path"]), "opacity": min(1.0, max(0.0, opacity))})
    return layers[:MAX_VIDEO_LAYERS]


def new_layers_descriptor(videos, text=None):
    """``uid`` identifies this composition: whoever shows the same one shares it."""
    return {
        "type": "layers",
        "uid": uuid.uuid4().hex,
        "videos": normalize_layers(videos),
        "text": dict(text or {}),
    }


def text_of(descriptor):
    """The text of a part, alone or over the videos; empty when there is none."""
    descriptor = descriptor or {}
    if descriptor.get("type") == "layers":
        return descriptor.get("text") or {}
    return descriptor if descriptor.get("type") == "text" else {}


def clean_options(options):
    """The videos are the background: the one of the song or Bible is left out."""
    return {key: value for key, value in (options or {}).items() if not key.startswith("background")}


def with_text(descriptor, text):
    """``text`` over the videos of ``descriptor``; alone if it has no layers."""
    if (descriptor or {}).get("type") != "layers" or text.get("type") != "text":
        return text
    inner = {key: text.get(key, "") for key in ("kind", "title", "body", "footer")}
    inner["options"] = clean_options(text.get("options"))
    return dict(descriptor, text=inner)


def set_text_options(descriptor, options):
    """Change the looks of the text of a part, alone or over the videos."""
    if descriptor.get("type") == "layers":
        descriptor["text"] = dict(descriptor.get("text") or {}, options=clean_options(options))
    else:
        descriptor["options"] = options


def label(descriptor):
    names = [os.path.basename(video["path"]) for video in normalize_layers(descriptor.get("videos"))]
    title = text_of(descriptor).get("title")
    return "Camadas: " + " + ".join(names) + (f" · {title}" if title else "")


class VideoLayer:
    """One video that VLC decodes into memory, without sound."""

    SLOTS = 3  # one being written, the latest one and the one being read

    def __init__(self, instance, path, opacity, area):
        self.path = path
        self.opacity = opacity
        self.position = QPoint(0, 0)
        self.frames = 0
        self._lock = threading.Lock()
        self._latest = self._reading = -1
        self._images = []
        self._buffers = []
        self.player = instance.media_player_new()
        media = instance.media_new_path(path)
        media.add_option(":no-audio")
        self._prepare(self._fitted_size(media, area), area)
        self.player.set_media(media)
        media.release()

    @staticmethod
    def _fitted_size(media, area):
        """Largest size inside ``area`` that keeps the proportions of the video."""
        size = QSize(area)
        media.parse()
        for track in media.tracks_get() or []:
            if track.type != vlc.TrackType.video:
                continue
            # libVLC keeps audio/video/subtitle in one union, but python-vlc
            # declares three pointers: only the first one is at the right place.
            video = ctypes.cast(track.audio, ctypes.POINTER(vlc.VideoTrack)).contents
            width, height = video.width, video.height
            if video.sar_num and video.sar_den:
                width = width * video.sar_num / video.sar_den
            if video.orientation.value >= ROTATED:
                width, height = height, width
            if width and height:
                size = QSize(round(width), round(height)).scaled(area, Qt.KeepAspectRatio)
            break
        return QSize(max(2, size.width() & ~1), max(2, size.height() & ~1))

    def _prepare(self, size, area):
        width, height = size.width(), size.height()
        pitch = (width * 4 + 63) & ~63
        for _ in range(self.SLOTS):
            memory = (ctypes.c_char * (pitch * height + 64))()
            address = (ctypes.addressof(memory) + 63) & ~63
            self._buffers.append((memory, address))
            pixels = sip.voidptr(address, pitch * height)
            self._images.append(QImage(pixels, width, height, pitch, QImage.Format_RGB32))
        self.position = QPoint((area.width() - width) // 2, (area.height() - height) // 2)
        self.covers = size == area
        callbacks = vlc.CallbackDecorators
        # Kept as attributes: VLC only stores the addresses.
        self._callbacks = (
            callbacks.VideoLockCb(self._next_slot),
            callbacks.VideoUnlockCb(lambda *_: None),
            callbacks.VideoDisplayCb(self._publish),
        )
        self.player.video_set_callbacks(*self._callbacks, None)
        self.player.video_set_format("RV32", width, height, pitch)

    # Called by VLC threads.
    def _next_slot(self, _opaque, planes):
        with self._lock:
            slot = next(i for i in range(self.SLOTS) if i not in (self._latest, self._reading))
        planes[0] = self._buffers[slot][1]
        return slot

    def _publish(self, _opaque, slot):
        with self._lock:
            self._latest = int(slot or 0)
            self.frames += 1

    def draw(self, painter):
        with self._lock:
            slot = self._reading = self._latest
        if slot >= 0:
            painter.setOpacity(self.opacity)
            painter.drawImage(self.position, self._images[slot])
        with self._lock:
            self._reading = -1

    def restart(self):
        """The last frame stays on screen meanwhile, so there is no flash."""
        self.player.stop()
        self.player.play()

    def close(self):
        self.player.stop()  # no callback runs after this
        self.player.release()


class Compositor(QObject):
    """Decodes and mixes the layers of one part in its own thread."""

    frameReady = pyqtSignal()
    failed = pyqtSignal(str)
    _shared = {}
    _closing = []

    @classmethod
    def acquire(cls, descriptor, size, loop=True):
        """The composition of ``descriptor`` at ``size``, shared between views."""
        key = cls.key_of(descriptor, size)
        compositor = cls._shared.get(key)
        if compositor is None:
            compositor = cls(descriptor["videos"], size, loop)
            compositor.key = key
            cls._shared[key] = compositor
            compositor._thread.start()
        compositor._users += 1
        return compositor

    @staticmethod
    def key_of(descriptor, size):
        return (descriptor.get("uid"), size.width(), size.height())

    def __init__(self, videos, size, loop):
        super().__init__()
        self.key = None
        self._users = 0
        self.size = QSize(size)
        self.loop = loop
        # Latest frame for each text; replaced, never written again while shown.
        self.images = {}
        self.composed = 0
        self.playing = True
        self._videos = videos
        self._texts = {}  # view: its text; replaced, because the thread reads it
        self._rings = {}  # text: its images and the text already painted
        self._layers = []
        self._stop = threading.Event()
        self._waiting = False  # a frame was announced and no view took it yet
        self._thread = threading.Thread(target=self._run, name="camadas", daemon=True)

    @property
    def users(self):
        return self._users

    def texts(self):
        """Different texts now shown over these videos (usually only one)."""
        return tuple(dict.fromkeys(self._texts.values()))

    def set_text(self, view, spec):
        """Text of one view; None when it no longer shows these videos."""
        texts = {other: text for other, text in self._texts.items() if other != view}
        if spec is not None:
            texts[view] = spec
        self._texts = texts

    def release(self):
        self._users -= 1
        if self._users > 0:
            return
        self._shared.pop(self.key, None)
        self._stop.set()
        # VLC may take a moment to stop: the operator does not wait for it. The
        # reference keeps this QObject alive until its thread ends.
        Compositor._closing = [c for c in self._closing if c._thread.is_alive()] + [self]

    @classmethod
    def shutdown(cls):
        """Before the program ends: wait for VLC to release everything."""
        for compositor in cls._closing:
            compositor._thread.join(10)
        cls._closing = []

    def taken(self):
        """A visible view received the frame; hidden parts stop composing."""
        self._waiting = False

    def set_playing(self, playing):
        self.playing = bool(playing)

    # --- composition thread -------------------------------------------------
    def _run(self):
        instance = None
        try:
            instance = vlc.Instance("--quiet", "--no-video-title-show", "--no-audio")
            for video in self._videos:
                if self._stop.is_set():
                    break
                self._layers.append(VideoLayer(instance, video["path"], video["opacity"], self.size))
            for layer in self._layers:
                layer.player.play()
            self._loop()
        except Exception as error:
            log_warning(f"Falha nas camadas: {error!r}")
            self.failed.emit(f"Não foi possível tocar as camadas: {error}")
        finally:
            for layer in self._layers:
                layer.close()
            if instance is not None:
                instance.release()

    def _loop(self):
        seen = seen_texts = None
        playing = True
        period = 1.0 / FRAME_RATE
        due = checked = time.perf_counter()
        while not self._stop.is_set():
            now = time.perf_counter()
            if now < due:
                time.sleep(due - now)
            if playing != self.playing:
                playing = self.playing
                for layer in self._layers:
                    if playing and layer.player.get_state() == vlc.State.Ended:
                        layer.restart()
                    else:
                        layer.player.set_pause(0 if playing else 1)
            if now - checked > 0.1:
                checked = now
                self._watch_players(playing)
            current = [layer.frames for layer in self._layers]
            # Paused, VLC keeps repeating the same picture.
            paused = not playing and self.composed
            # A new text is composed at once, also when paused or hidden: a slide
            # changed during the blackout must be ready when it ends.
            texts = self.texts()
            if not texts or (texts == seen_texts and (paused or self._waiting or current == seen)):
                time.sleep(POLL_SECONDS)
                continue
            seen, seen_texts = current, texts
            # A late frame does not delay the next ones, unless it is very late.
            due = max(due + period, now - period)
            self.compose(texts)
            self._waiting = True
            self.frameReady.emit()

    def _watch_players(self, playing):
        states = [layer.player.get_state() for layer in self._layers]
        for layer, state in list(zip(self._layers, states)):
            if state == vlc.State.Error:
                # The other video and the text go on.
                self._layers.remove(layer)
                layer.close()
                self.failed.emit(f"Não foi possível tocar o vídeo das camadas: {os.path.basename(layer.path)}")
            elif state == vlc.State.Ended and self.loop and playing:
                layer.restart()
        if not self.loop and all(state == vlc.State.Ended for state in states):
            self.playing = False

    def compose(self, texts=None):
        """Mix the videos only once and put each text over a copy."""
        texts = self.texts() if texts is None else texts
        self._rings = {spec: self._rings.get(spec) or self._new_ring(spec) for spec in texts}
        images = {spec: frames[self.composed % len(frames)] for spec, (frames, _) in self._rings.items()}
        first, *others = images.values()
        self._draw_videos(first)
        for image in others:
            painter = QPainter(image)
            painter.setCompositionMode(QPainter.CompositionMode_Source)
            painter.drawImage(0, 0, first)
            painter.end()
        for spec, (_, overlay) in self._rings.items():
            if overlay is not None:
                painter = QPainter(images[spec])
                painter.drawImage(0, 0, overlay)
                painter.end()
        self.images = images
        self.composed += 1

    def _new_ring(self, spec):
        return [QImage(self.size, QImage.Format_RGB32) for _ in range(3)], text_style.render_text(spec, self.size) if spec else None

    def _draw_videos(self, image):
        painter = QPainter(image)
        bottom = self._layers[0] if self._layers else None
        if bottom is None or not bottom.covers or bottom.opacity < 1 or not bottom.frames:
            painter.fillRect(image.rect(), Qt.black)
        for layer in self._layers:
            layer.draw(painter)
        painter.end()


class LayersView(QWidget):
    """Shows the composed frame; the preview only draws it smaller."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_OpaquePaintEvent, True)
        self.compositor = None
        self.spec = ""
        self._image = None  # stays on screen until the first frame with a new text
        self._image_spec = ""
        self._old = None  # previous slide, fading out
        self._changed = 0.0
        self.painted = 0

    def set_spec(self, spec):
        self.spec = spec
        if spec:
            text_style.render_text(spec, self.compositor.size)  # the videos do not wait for it
        self.compositor.set_text(self, spec)

    def set_compositor(self, compositor, spec=""):
        if self.compositor is not None:
            self.compositor.frameReady.disconnect(self._show_frame)
            self.compositor.set_text(self, None)
        self.compositor = compositor
        self._image = self._old = None
        if compositor is not None:
            self.set_spec(spec)
            compositor.frameReady.connect(self._show_frame)
            compositor.taken()
        self.update()

    def _show_frame(self):
        if self.isVisible() and self.compositor is not None:
            self.compositor.taken()
            self.update()

    def showEvent(self, event):
        super().showEvent(event)
        if self.compositor is not None:
            self.compositor.taken()

    def paintEvent(self, _event):
        painter = QPainter(self)
        image = self.compositor.images.get(self.spec) if self.compositor is not None else None
        if image is not None:
            if self._image is not None and self._image_spec != self.spec:
                # A copy: the composition goes on writing on its own images.
                self._old, self._changed = self._image.copy(), time.perf_counter()
            self._image, self._image_spec = image, self.spec
        if self._image is None:
            painter.fillRect(self.rect(), Qt.black)
        else:
            self._draw(painter, self._image)
        if self._old is not None:
            left = 1 - (time.perf_counter() - self._changed) / FADE_SECONDS
            if left > 0:
                painter.setOpacity(left)
                self._draw(painter, self._old)
                QTimer.singleShot(15, self.update)
            else:
                self._old = None
        painter.end()
        self.painted += 1

    def _draw(self, painter, image):
        if image.size() == self.size():
            painter.drawImage(0, 0, image)
        else:
            painter.setRenderHint(QPainter.SmoothPixmapTransform, True)
            painter.drawImage(QRect(QPoint(0, 0), self.size()), image)
