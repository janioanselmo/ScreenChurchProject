"""Pictures on screen: fade between slides, no black bars, and thumbnails."""

from __future__ import annotations

import ctypes
import hashlib
import os
import threading
import time

from PyQt5.QtCore import QEvent, QObject, QRect, QSize, Qt, QTimer, QVariantAnimation, pyqtSignal
from PyQt5.QtGui import QColor, QIcon, QImage, QImageReader, QPainter, QPixmap
from PyQt5.QtWidgets import QWidget

try:
    import vlc
except (ImportError, OSError):
    vlc = None

import text_style
from constants import VIDEO_EXTENSIONS
from error_handler import log_warning

FADE_MS = 250
THUMBNAIL = QSize(224, 126)
ICON = QSize(112, 63)
VIDEO_TIMEOUT = 4.0


def covering(pixmap, size):
    """The whole area filled, cutting what is left over."""
    scaled = pixmap.scaled(size, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
    x, y = (scaled.width() - size.width()) // 2, (scaled.height() - size.height()) // 2
    return scaled.copy(QRect(x, y, size.width(), size.height())).toImage()


def without_bars(pixmap, size):
    """The whole picture, over itself enlarged and blurred where it does not reach."""
    if size.isEmpty():
        return pixmap
    front = pixmap.scaled(size, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    if front.width() >= size.width() - 2 and front.height() >= size.height() - 2:
        return front
    small = covering(pixmap, size.scaled(48, 48, Qt.KeepAspectRatio).expandedTo(QSize(1, 1)))
    # Enlarged in steps: at once, the squares of the small one would show.
    for step in (4, 1):
        small = small.scaled(QSize(max(1, size.width() // step), max(1, size.height() // step)),
                             Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    result = QPixmap(size)
    result.fill(Qt.black)
    painter = QPainter(result)
    painter.drawImage(0, 0, small)
    painter.fillRect(result.rect(), QColor(0, 0, 0, 110))
    painter.drawPixmap((size.width() - front.width()) // 2, (size.height() - front.height()) // 2, front)
    painter.end()
    return result


class FadingView(QWidget):
    """Shows one image and changes smoothly to the next one."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.key = None
        self.image = self._old = None
        self._animation = QVariantAnimation(self)
        self._animation.setStartValue(0.0)
        self._animation.setEndValue(1.0)
        self._animation.setDuration(FADE_MS)
        self._animation.valueChanged.connect(lambda _value: self.update())
        self._animation.finished.connect(self._finish)

    def show_image(self, image, key):
        if key == self.key:
            return
        # Hidden (another content, blackout): there is nothing to change from.
        self._old = self.image if self.isVisible() else None
        self.key, self.image = key, image
        self._animation.stop()
        if self._old is not None:
            self._animation.start()
        self.update()

    def show_text(self, spec, size, reference=None):
        key = (spec, size.width(), size.height(), reference and tuple(reference))
        if key != self.key:
            self.show_image(text_style.render_text(spec, size, reference), key)

    def text(self):
        """What is written, for tests and diagnosis."""
        return self.key[0] if self.key else ""

    def clear(self):
        self._animation.stop()
        self.key = self.image = self._old = None
        self.update()

    def _finish(self):
        self._old = None
        self.update()

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        progress = self._animation.currentValue() if self._old is not None else 1.0
        progress = 1.0 if progress is None else float(progress)
        if self._old is not None:
            painter.setOpacity(1 - progress)
            painter.drawImage(self.rect(), self._old)
        if self.image is not None:
            painter.setOpacity(progress)
            painter.drawImage(self.rect(), self.image)
        painter.end()


class Thumbnails(QObject):
    """Small pictures of the media, made only for what the operator is seeing.

    They are kept in the data folder, so each video is opened only once.
    """

    ready = pyqtSignal(str, QImage)

    def __init__(self, folder, parent=None):
        super().__init__(parent)
        self.folder = folder
        self._known = {}
        self._wanted = []
        self._condition = threading.Condition()
        self._closing = False
        self._thread = None
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(120)
        self._timer.timeout.connect(self._ask_for_visible)
        self._list = None
        self.ready.connect(self._received)

    # --- list of media ------------------------------------------------------
    def attach(self, media_list):
        self._list = media_list
        media_list.setIconSize(ICON)
        media_list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        media_list.setTextElideMode(Qt.ElideMiddle)
        media_list.verticalScrollBar().valueChanged.connect(lambda _value: self._timer.start())
        media_list.viewport().installEventFilter(self)

    def eventFilter(self, _watched, event):
        if event.type() in (QEvent.Resize, QEvent.Show):
            self._timer.start()
        return False

    def refresh(self):
        self._timer.start()

    def icon(self, path):
        """The picture already made, or a grey one of the same size."""
        image = self._known.get(path)
        if image is None:
            return self._blank()
        return QIcon(QPixmap.fromImage(image))

    def picture(self, path):
        """Picture of one video, or None and it is made; ``ready`` tells when."""
        if path not in self._known:
            self.ask([path], first=True)
        return self._known.get(path)

    def _blank(self):
        if not hasattr(self, "_blank_icon"):
            pixmap = QPixmap(ICON)
            pixmap.fill(QColor("#303030"))
            self._blank_icon = QIcon(pixmap)
        return self._blank_icon

    def _ask_for_visible(self):
        if self._list is None or not self._list.isVisible():
            return
        area = self._list.viewport().rect()
        visible = []
        for row in range(self._list.count()):
            item = self._list.item(row)
            rect = self._list.visualItemRect(item)
            if rect.top() > area.bottom():
                break
            if rect.intersects(area):
                visible.append(item.data(Qt.UserRole))
        self.ask(path for path in visible if path not in self._known)

    def _received(self, path, image):
        self._known[path] = image
        if self._list is None:
            return
        for row in range(self._list.count()):
            item = self._list.item(row)
            if item.data(Qt.UserRole) == path:
                item.setIcon(self.icon(path))

    # --- worker -------------------------------------------------------------
    def ask(self, paths, first=False):
        paths = list(paths)
        if self._closing or not paths:
            return
        with self._condition:
            # What left the screen no longer matters.
            self._wanted = paths + [p for p in self._wanted if p not in paths] if first else paths
            self._condition.notify()
        if self._thread is None:
            self._thread = threading.Thread(target=self._work, name="miniaturas", daemon=True)
            self._thread.start()

    def close(self):
        with self._condition:
            self._closing = True
            self._wanted = []
            self._condition.notify()
        if self._thread is not None:
            self._thread.join(VIDEO_TIMEOUT + 2)
            self._thread = None

    def _work(self):
        instance = None
        try:
            while True:
                with self._condition:
                    while not self._wanted and not self._closing:
                        self._condition.wait()
                    if self._closing:
                        return
                    path = self._wanted.pop(0)
                try:
                    if vlc is not None and instance is None and os.path.splitext(path)[1].lower() in VIDEO_EXTENSIONS:
                        instance = vlc.Instance("--quiet", "--no-audio", "--no-video-title-show")
                    image = self._make(path, instance)
                except Exception as error:  # one bad file must not stop the others
                    log_warning(f"Miniatura não criada: {path}: {error!r}")
                    image = QImage()
                if image.isNull():
                    image = QImage(THUMBNAIL, QImage.Format_RGB32)
                    image.fill(QColor("#303030"))
                if not self._closing:
                    self.ready.emit(path, image)
        finally:
            if instance is not None:
                instance.release()

    def _make(self, path, instance):
        status = os.stat(path)
        name = hashlib.sha1(f"{os.path.normcase(path)}|{status.st_size}|{status.st_mtime_ns}".encode()).hexdigest()
        saved = os.path.join(self.folder, name + ".jpg")
        image = QImage(saved)
        if not image.isNull():
            return image
        if os.path.splitext(path)[1].lower() in VIDEO_EXTENSIONS:
            image = video_frame(instance, path) if instance is not None else QImage()
        else:
            image = _small_image(path)
        if not image.isNull():
            os.makedirs(self.folder, exist_ok=True)
            image.save(saved, "JPG", 82)
        return image


def _framed(image):
    """Inside the size of the thumbnails, over black."""
    result = QImage(THUMBNAIL, QImage.Format_RGB32)
    result.fill(Qt.black)
    scaled = image.scaled(THUMBNAIL, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    painter = QPainter(result)
    painter.drawImage((result.width() - scaled.width()) // 2, (result.height() - scaled.height()) // 2, scaled)
    painter.end()
    return result


def _small_image(path):
    reader = QImageReader(path)
    reader.setAutoTransform(True)
    if reader.size().isValid():
        reader.setScaledSize(reader.size().scaled(THUMBNAIL, Qt.KeepAspectRatio))
    image = reader.read()
    return image if image.isNull() else _framed(image)


def video_frame(instance, path):
    """One picture of the video, from after its fade in."""
    width, height = THUMBNAIL.width(), THUMBNAIL.height()
    buffer = (ctypes.c_ubyte * (width * height * 4))()
    arrived = threading.Event()
    seen = [0]

    @vlc.CallbackDecorators.VideoLockCb
    def lock(_opaque, planes):
        planes[0] = ctypes.addressof(buffer)

    @vlc.CallbackDecorators.VideoDisplayCb
    def display(_opaque, _picture):
        seen[0] += 1
        if seen[0] == 2:
            arrived.set()

    unlock = vlc.CallbackDecorators.VideoUnlockCb()
    player = instance.media_player_new()
    media = instance.media_new_path(path)
    try:
        media.add_option(":no-audio")
        media.parse()
        if (media.get_duration() or 0) > 6000:
            media.add_option(":start-time=3")
        player.video_set_callbacks(lock, unlock, display, None)
        player.video_set_format("RV32", width, height, width * 4)
        player.set_media(media)
        player.play()
        end = time.monotonic() + VIDEO_TIMEOUT
        while not arrived.wait(0.05) and time.monotonic() < end:
            if player.get_state() in (vlc.State.Error, vlc.State.Ended):
                break
    finally:
        player.stop()  # from here on VLC no longer writes on the buffer
        player.release()
        media.release()
    if not seen[0]:
        return QImage()
    image = QImage(bytes(buffer), width, height, width * 4, QImage.Format_RGB32).copy()
    return _framed(image)
