import os
import sys

from PyQt5.QtCore import QPropertyAnimation, QTimer, Qt, QUrl, pyqtSignal
from PyQt5.QtGui import QFont, QPixmap
from PyQt5.QtMultimedia import QMediaContent, QMediaPlayer
from PyQt5.QtMultimediaWidgets import QVideoWidget
from PyQt5.QtWidgets import (
    QGraphicsOpacityEffect,
    QLabel,
    QGridLayout,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

try:
    import vlc
except (ImportError, OSError):
    vlc = None

from error_handler import log_warning

from constants import (
    DEFAULT_PANEL_HEIGHT,
    DEFAULT_PANEL_WIDTH,
    IMAGE_EXTENSIONS,
    VIDEO_EXTENSIONS,
)


# Track number that no file has: the video starts without audio, and the track
# can still be switched on later (":no-audio" would not allow that).
VLC_SILENT_START = ":audio-track=99"
VLC_DEFAULT_TRACK = ":audio-track=-1"


class MediaWidget(QWidget):
    """Reusable panel that can show image, video, text, or blackout."""

    statusChanged = pyqtSignal()
    mediaError = pyqtSignal(str)

    def __init__(self, panel_number, parent=None, show_overlay=True):
        super().__init__(parent)

        self.panel_number = panel_number
        self.show_overlay = show_overlay
        self.current_path = ""
        self.current_type = ""
        self.current_backend = ""
        self.current_text_title = ""
        self.current_text_body = ""
        self.current_text_footer = ""
        self.current_text_kind = "text"
        self.current_text_options = {}
        self.text_background_path = ""
        self.text_background_type = "none"
        self.bg_vlc_player = None
        self.panel_width = DEFAULT_PANEL_WIDTH
        self.panel_height = DEFAULT_PANEL_HEIGHT
        self.loop_enabled = True
        self.blackout_enabled = False
        self._last_error_message = ""
        self._vlc_available = False
        self.vlc_instance = None
        self.vlc_player = None
        self._muted = not show_overlay
        self._vlc_media = None
        self.content_scale = 1.0
        self._video_output_widget = None

        self._setup_vlc_backend()
        self._build_ui()
        self.clear_media()
        self.set_panel_size(self.panel_width, self.panel_height)

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.stacked = QStackedWidget(self)
        layout.addWidget(self.stacked)

        self.label_image = QLabel(self)
        self.label_image.setAlignment(Qt.AlignCenter)
        self.label_image.setStyleSheet(
            "background-color: #050505; color: #dddddd; font-size: 18px;"
        )
        self.label_image.setScaledContents(False)
        self.stacked.addWidget(self.label_image)

        self.text_page = QWidget(self)
        text_layout = QGridLayout(self.text_page)
        text_layout.setContentsMargins(0, 0, 0, 0)
        text_layout.setSpacing(0)

        self.text_background_stack = QStackedWidget(self.text_page)
        self.text_plain_background = QLabel(self.text_page)
        self.text_plain_background.setStyleSheet("background-color: #050505;")
        self.text_background_stack.addWidget(self.text_plain_background)

        self.text_background_image = QLabel(self.text_page)
        self.text_background_image.setAlignment(Qt.AlignCenter)
        self.text_background_image.setScaledContents(False)
        self.text_background_image.setStyleSheet("background-color: #050505;")
        self.text_background_stack.addWidget(self.text_background_image)

        self.text_background_video = QWidget(self.text_page)
        self.text_background_video.setStyleSheet("background-color: #050505;")
        self.text_background_stack.addWidget(self.text_background_video)

        text_layout.addWidget(self.text_background_stack, 0, 0)

        self.text_label = QLabel(self.text_page)
        self.text_label.setAlignment(Qt.AlignCenter)
        self.text_label.setWordWrap(True)
        self.text_label.setTextFormat(Qt.RichText)
        self.text_label.setAttribute(Qt.WA_TranslucentBackground, True)
        self.text_label.setStyleSheet(
            "background-color: rgba(0, 0, 0, 90); color: #ffffff; padding: 36px;"
        )
        self.text_label.setFont(QFont("Arial", 28))
        text_layout.addWidget(self.text_label, 0, 0)
        self.text_label.raise_()
        self.stacked.addWidget(self.text_page)

        self.video_widget = QVideoWidget(self)
        self.media_player = QMediaPlayer(self)
        self.media_player.setVideoOutput(self.video_widget)
        self.media_player.stateChanged.connect(self.notify_status_changed)
        self.media_player.positionChanged.connect(self.notify_status_changed)
        self.media_player.durationChanged.connect(self.notify_status_changed)
        self.media_player.mediaStatusChanged.connect(self.handle_media_status)
        self.media_player.error.connect(self.handle_media_error)
        self.stacked.addWidget(self.video_widget)

        self.vlc_video_widget = QWidget(self)
        self.vlc_video_widget.setStyleSheet("background-color: #000;")
        self.stacked.addWidget(self.vlc_video_widget)
        self._video_output_widget = self.vlc_video_widget

        self.blackout_label = QLabel("", self)
        self.blackout_label.setStyleSheet("background-color: #000;")
        self.stacked.addWidget(self.blackout_label)

        self.fade_effect = QGraphicsOpacityEffect(self.label_image)
        self.label_image.setGraphicsEffect(self.fade_effect)
        self.fade_animation = QPropertyAnimation(self.fade_effect, b"opacity", self)
        self.fade_animation.setDuration(250)

        self.overlay_label = QLabel(self)
        self.overlay_label.setStyleSheet(
            "background-color: rgba(0, 0, 0, 170);"
            "color: white; padding: 4px 8px; font-size: 11px;"
        )
        self.overlay_label.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.overlay_label.setVisible(self.show_overlay)
        self._overlay_text = ""

        self.status_timer = QTimer(self)
        self.status_timer.setInterval(500)
        self.status_timer.timeout.connect(self.poll_video_status)
        self.status_timer.start()

    def _setup_vlc_backend(self):
        if vlc is None:
            return
        try:
            self.vlc_instance = vlc.Instance(
                "--quiet", "--no-video-title-show", "--no-snapshot-preview"
            )
            self.vlc_player = self.vlc_instance.media_player_new()
            self.bg_vlc_player = self.vlc_instance.media_player_new()
            self._vlc_available = True
        except Exception:
            self.vlc_instance = None
            self.vlc_player = None
            self._vlc_available = False

    def empty_message(self):
        # Only for the operator: the audience must not see it.
        return f"Parte {self.panel_number}\nSem conteúdo" if self.show_overlay else ""

    def load_media(self, filepath):
        if not filepath or not os.path.isfile(filepath):
            self.clear_media()
            self.mediaError.emit(
                f"Arquivo não encontrado para a parte {self.panel_number}: {filepath}"
            )
            return False

        filepath = os.path.abspath(filepath)
        extension = os.path.splitext(filepath)[1].lower()
        if extension in IMAGE_EXTENSIONS:
            return self.load_image(filepath)
        if extension in VIDEO_EXTENSIONS:
            return self.load_video(filepath)
        return False

    def load_image(self, filepath):
        self.stop_all_video()
        pixmap = QPixmap(filepath)
        if pixmap.isNull():
            self.clear_media()
            return False

        self.current_path = os.path.abspath(filepath)
        self.current_type = "image"
        self.current_backend = ""
        self.current_text_title = ""
        self.current_text_body = ""
        self.current_text_footer = ""
        scaled = pixmap.scaled(
            self.panel_width,
            self.panel_height,
            Qt.KeepAspectRatio,
            Qt.SmoothTransformation,
        )
        self.label_image.setPixmap(scaled)
        self.show_image_page()
        self.update_overlay_text()
        return True

    def load_text(self, title, body, footer="", kind="text", options=None):
        self.stop_all_video()
        self.current_path = ""
        self.current_type = "text"
        self.current_backend = ""
        self.current_text_title = title or ""
        self.current_text_body = body or ""
        self.current_text_footer = footer or ""
        self.current_text_kind = kind or "text"
        self.current_text_options = dict(options or {})
        self.blackout_enabled = False
        self.apply_text_background()
        self.refresh_text_label()
        self.stacked.setCurrentWidget(self.text_page)
        self.update_overlay_text()
        self.notify_status_changed()
        return True

    def refresh_text_label(self):
        title = self.apply_text_case(self.current_text_title, include_reference=True)
        body = self.apply_text_case(self.current_text_body)
        footer = self.apply_text_case(self.current_text_footer, include_reference=True)
        title_html = self._html_escape(title)
        body_html = self._html_escape(body).replace("\n", "<br>")
        footer_html = self._html_escape(footer)
        options = dict(self.current_text_options or {})
        try:
            font_size = int(options.get("font_size", 42) or 42)
        except (TypeError, ValueError):
            font_size = 42
        text_color = options.get("text_color", "#ffffff")
        alignment = options.get("alignment", "center")
        if alignment not in {"left", "center", "right", "justify"}:
            alignment = "center"
        box_enabled = bool(options.get("text_box_enabled", False))
        box_color = options.get("text_box_color", "#000000")
        def px(size):
            return max(1, round(size * self.content_scale))

        self.text_label.setStyleSheet(
            f"background-color: rgba(0, 0, 0, 90); color: #ffffff; padding: {px(36)}px;"
        )
        body_style = (
            f"font-size:{px(font_size)}px;line-height:1.22;color:{text_color};"
            f"text-align:{alignment};font-weight:700;"
        )
        if box_enabled:
            body_style += (
                f"background-color:{box_color};display:inline-block;"
                f"padding:{px(8)}px {px(18)}px;border-radius:2px;"
            )
        html = "<div style='width:100%; text-align:center;'>"
        if title_html:
            html += f"<div style='font-size:{px(32)}px;font-weight:700;margin-bottom:{px(22)}px;color:{text_color};'>{title_html}</div>"
        html += f"<div style='{body_style}'>{body_html}</div>"
        if footer_html:
            html += f"<div style='font-size:{px(22)}px;margin-top:{px(26)}px;color:#dddddd;'>{footer_html}</div>"
        html += "</div>"
        self.text_label.setText(html)

    def apply_text_case(self, text, include_reference=False):
        mode = self.current_text_options.get("text_case", "normal")
        value = str(text or "")
        if mode == "upper":
            return value.upper()
        if mode == "lower":
            return value.lower()
        return value

    def update_text_options(self, options):
        """Update text options and refresh the current text panel without reloading content."""
        if self.current_type != "text":
            return
        self.current_text_options = dict(options or {})
        self.apply_text_background()
        self.refresh_text_label()
        self.update_overlay_text()
        self.notify_status_changed()

    def apply_text_background(self):
        self.stop_text_background_video()
        background_type = self.current_text_options.get("background_type", "none")
        background_path = self.current_text_options.get("background_path", "")
        self.text_background_type = background_type
        self.text_background_path = background_path

        if background_type == "image" and background_path and os.path.isfile(background_path):
            pixmap = QPixmap(background_path)
            if not pixmap.isNull():
                scaled = pixmap.scaled(
                    self.panel_width,
                    self.panel_height,
                    Qt.KeepAspectRatioByExpanding,
                    Qt.SmoothTransformation,
                )
                self.text_background_image.setPixmap(scaled)
                self.text_background_stack.setCurrentWidget(self.text_background_image)
                return

        if background_type == "video" and background_path and os.path.isfile(background_path):
            if self._vlc_available and self.bg_vlc_player:
                try:
                    self._attach_vlc_to_text_background()
                    abs_path = os.path.abspath(background_path)
                    media = (
                        self.vlc_instance.media_new_path(abs_path)
                        if hasattr(self.vlc_instance, "media_new_path")
                        else self.vlc_instance.media_new(abs_path)
                    )
                    if media is None:
                        raise RuntimeError("VLC não retornou mídia para o fundo.")
                    media.add_option(":no-audio")
                    self.bg_vlc_player.set_media(media)
                    self.text_background_stack.setCurrentWidget(self.text_background_video)
                    QTimer.singleShot(100, self.bg_vlc_player.play)
                    return
                except Exception as exc:
                    # The text background widget has no mediaError signal wired
                    # to the operator UI. Without this log line, a broken video
                    # background would silently fall through to a plain black
                    # surface with no clue to the operator.
                    log_warning(
                        f"Falha ao tocar fundo de texto da parte {self.panel_number} "
                        f"({background_path}): {exc}"
                    )

        self.text_background_image.clear()
        self.text_background_stack.setCurrentWidget(self.text_plain_background)

    def _attach_vlc_to_text_background(self):
        if not self.bg_vlc_player:
            return
        window_id = int(self.text_background_video.winId())
        if sys.platform.startswith("win"):
            self.bg_vlc_player.set_hwnd(window_id)
        elif sys.platform == "darwin":
            self.bg_vlc_player.set_nsobject(window_id)
        else:
            self.bg_vlc_player.set_xwindow(window_id)

    def stop_text_background_video(self):
        if self.bg_vlc_player:
            self.bg_vlc_player.stop()

    def cleanup(self):
        """Release native VLC resources held by this widget.

        VLC objects (`vlc.Instance`, `MediaPlayer`) are allocated in C and are
        not freed by Python's garbage collector. Without an explicit release,
        each panel removal / window close leaks native handles and audio
        device claims. Call this before deleteLater() on the widget.
        """
        # Stop the status timer first to avoid touching a freed player.
        if getattr(self, "status_timer", None):
            try:
                self.status_timer.stop()
            except RuntimeError:
                pass

        try:
            self.media_player.stop()
        except (AttributeError, RuntimeError):
            pass

        for attr in ("vlc_player", "bg_vlc_player"):
            player = getattr(self, attr, None)
            if player is None:
                continue
            try:
                player.stop()
            except Exception:
                pass
            try:
                player.release()
            except Exception:
                pass
            setattr(self, attr, None)

        if self.vlc_instance is not None:
            try:
                self.vlc_instance.release()
            except Exception:
                pass
            self.vlc_instance = None

        self._vlc_available = False

    @staticmethod
    def _html_escape(text):
        return (
            str(text)
            .replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
            .replace('"', "&quot;")
        )

    def load_video(self, filepath):
        filepath = os.path.abspath(filepath)
        self.stop_all_video()
        self._last_error_message = ""
        self.current_path = filepath
        self.current_type = "video"
        self.current_backend = ""
        self.current_text_title = ""
        self.current_text_body = ""
        self.current_text_footer = ""
        self.blackout_enabled = False

        # Preserve the desired audio state across media reloads. Projection
        # widgets are muted before loading, and some backends reset audio
        # when a new media object is attached.
        self.set_muted(self._muted, force=True)

        if self._vlc_available and self.load_video_with_vlc(filepath):
            self.current_backend = "vlc"
            self.stacked.setCurrentWidget(self.vlc_video_widget)
            self.set_muted(self._muted, force=True)
            QTimer.singleShot(100, self.play)
            self.update_overlay_text()
            return True

        self.current_backend = "qt"
        self.stacked.setCurrentWidget(self.video_widget)
        self.set_muted(self._muted, force=True)
        return self.load_video_with_qt(filepath)

    def load_video_with_vlc(self, filepath):
        if not self.vlc_instance or not self.vlc_player:
            return False
        try:
            self._attach_vlc_to_widget()
            # media_new_path resolves Unicode/long-path quirks better than
            # media_new on Windows. Some python-vlc builds segfault on
            # media_new() when the path contains accented characters.
            media = (
                self.vlc_instance.media_new_path(filepath)
                if hasattr(self.vlc_instance, "media_new_path")
                else self.vlc_instance.media_new(filepath)
            )
            if media is None:
                self.mediaError.emit(
                    self.build_error_message(
                        extra_detail="VLC não conseguiu abrir o arquivo."
                    )
                )
                return False
            if self._muted:
                media.add_option(VLC_SILENT_START)
            self._vlc_media = media
            self.vlc_player.set_media(media)
            return True
        except Exception as exc:
            self.mediaError.emit(
                self.build_error_message(
                    extra_detail=f"Falha ao inicializar o backend VLC: {exc}"
                )
            )
            return False

    def _attach_vlc_to_widget(self, output_widget=None):
        if not self.vlc_player:
            return
        if output_widget is None:
            output_widget = self._video_output_widget or self.vlc_video_widget
        self._video_output_widget = output_widget

        # Make sure the native window exists before VLC writes to its handle.
        # winId() on an unrealized QWidget can return 0 on Windows, which
        # causes VLC to render to NULL and either show a black frame or crash
        # on the next surface refresh.
        output_widget.setAttribute(Qt.WA_NativeWindow, True)
        if not output_widget.testAttribute(Qt.WA_WState_Created):
            output_widget.create()
        try:
            window_id = int(output_widget.winId())
        except (TypeError, ValueError):
            return
        if not window_id:
            return

        try:
            if sys.platform.startswith("win"):
                self.vlc_player.set_hwnd(window_id)
            elif sys.platform == "darwin":
                self.vlc_player.set_nsobject(window_id)
            else:
                self.vlc_player.set_xwindow(window_id)
        except Exception as exc:
            self.mediaError.emit(
                self.build_error_message(
                    extra_detail=f"Falha ao vincular superfície VLC: {exc}"
                )
            )

    def load_video_with_qt(self, filepath):
        self.media_player.setMedia(QMediaContent())
        media_url = QUrl.fromLocalFile(filepath)
        self.media_player.setVideoOutput(self.video_widget)
        self.media_player.setMedia(QMediaContent(media_url))
        self.set_muted(self._muted, force=True)
        QTimer.singleShot(0, self.play)
        self.update_overlay_text()
        return True


    def video_surface_widget(self):
        """Return the widget currently used to render this panel's video."""
        if self.current_backend == "vlc" and self.vlc_player:
            return self.vlc_video_widget
        return self.video_widget

    def attach_video_output_to_widget(self, output_widget, refresh=True):
        """Attach the single video player to another video surface.

        VLC on Windows may keep rendering a black frame when its native window
        handle is changed while playback is already running. To avoid the user
        needing to press Stop/Play manually, the first projection bind performs
        a tiny pause/play handshake at the same timestamp. This keeps one single
        player and one single audio source; it does not create a second player.
        """
        if self.current_type != "video":
            return
        if output_widget is None:
            return

        output_widget.setUpdatesEnabled(True)
        output_widget.setAttribute(Qt.WA_NativeWindow, True)
        output_widget.setAttribute(Qt.WA_DontCreateNativeAncestors, False)
        output_widget.show()
        output_widget.raise_()
        output_widget.repaint()
        output_widget.winId()

        if self.current_backend == "vlc" and self.vlc_player:
            snapshot = self.video_playback_snapshot()
            self._attach_vlc_to_widget(output_widget)
            if refresh:
                self._activate_vlc_surface(snapshot)
            return

        self.media_player.setVideoOutput(output_widget)

    def _activate_vlc_surface(self, snapshot):
        """Force VLC to render on the newly attached native surface.

        This is intentionally lighter than stop/play. It pauses only when the
        video was already playing, re-applies the timestamp, and resumes. Paused
        videos remain paused at the same position.
        """
        if self.current_backend != "vlc" or not self.vlc_player:
            return

        snapshot = snapshot or self.video_playback_snapshot()
        try:
            position = max(0, int(snapshot.get("position_ms", 0) or 0))
        except (TypeError, ValueError):
            position = 0
        was_playing = bool(snapshot.get("is_playing", False))

        if was_playing:
            try:
                self.vlc_player.set_pause(1)
            except Exception:
                pass

        def activate():
            if self.current_type != "video" or not self.vlc_player:
                return
            try:
                if position > 0:
                    self.vlc_player.set_time(position)
                if was_playing:
                    self.vlc_player.play()
                else:
                    self.vlc_player.set_pause(1)
            except Exception:
                pass
            self.update_overlay_text()

        QTimer.singleShot(35, activate)

    def force_vlc_decoder_refresh(self, position_ms=None, should_play=True):
        """Restart only the VLC decoder on the current surface.

        This method is used after changing the native video output surface. It
        keeps a single MediaPlayer instance, but restarts decoding at the same
        position so the projection does not remain black.
        """
        if self.current_backend != "vlc" or not self.vlc_player:
            return
        if self.current_type != "video" or not self.current_path:
            return

        if position_ms is None:
            position_ms = self.position_ms()
        position_ms = max(0, int(position_ms or 0))

        try:
            self.vlc_player.stop()
        except Exception:
            pass

        def restart():
            if self.current_type != "video" or not self.vlc_player:
                return
            self._attach_vlc_to_widget(self._video_output_widget or self.vlc_video_widget)
            self.vlc_player.play()
            self.set_muted(self._muted)
            QTimer.singleShot(120, lambda: self.vlc_player.set_time(position_ms))
            if not should_play:
                QTimer.singleShot(180, lambda player=self.vlc_player: player.set_pause(1))
            QTimer.singleShot(220, self.update_overlay_text)

        QTimer.singleShot(40, restart)

    def attach_video_output_to_own_widget(self, refresh=True):
        """Restore video rendering to this preview panel."""
        if self.current_type != "video":
            return
        if self.current_backend == "vlc":
            self._video_output_widget = self.vlc_video_widget
            self.stacked.setCurrentWidget(self.vlc_video_widget)
            self.attach_video_output_to_widget(self.vlc_video_widget, refresh=refresh)
            return
        self.media_player.setVideoOutput(self.video_widget)
        self.stacked.setCurrentWidget(self.video_widget)

    def prepare_external_video_surface(self, source_widget):
        """Compatibility no-op for older projection flows.

        v48 uses an independent muted projection player instead of moving the
        preview player's native video surface. Keeping this method avoids
        breaking older callers, but it no longer rebinds any player.
        """
        self.current_type = "video"
        self.current_path = source_widget.current_path
        self.current_backend = source_widget.current_backend
        self.blackout_enabled = False
        self.stacked.setCurrentWidget(
            self.vlc_video_widget if source_widget.current_backend == "vlc" else self.video_widget
        )
        self.update_overlay_text()

    def load_from_descriptor(self, descriptor):
        descriptor = descriptor or {}
        media_type = descriptor.get("type", "")
        if media_type in {"image", "video"}:
            loaded = self.load_media(descriptor.get("path", ""))
            playback = descriptor.get("playback")
            if loaded and media_type == "video" and playback:
                path = self.current_path

                def restore():
                    if self.current_path == path:
                        self.apply_video_playback_snapshot(playback)

                QTimer.singleShot(350, restore)
            return loaded
        if media_type == "text":
            return self.load_text(
                descriptor.get("title", ""),
                descriptor.get("body", ""),
                descriptor.get("footer", ""),
                descriptor.get("kind", "text"),
                descriptor.get("options", {}),
            )
        self.clear_media()
        return True

    def media_descriptor(self):
        if self.current_type == "video":
            return {
                "type": self.current_type,
                "path": self.current_path,
                "playback": self.video_playback_snapshot(),
            }
        if self.current_type == "image":
            return {"type": self.current_type, "path": self.current_path}
        if self.current_type == "text":
            return {
                "type": "text",
                "kind": self.current_text_kind,
                "title": self.current_text_title,
                "body": self.current_text_body,
                "footer": self.current_text_footer,
                "options": self.current_text_options,
            }
        return {"type": "empty"}


    def video_playback_snapshot(self):
        """Return the current video position/state for preview-to-live sync."""
        if self.current_type != "video":
            return {"position_ms": 0, "is_playing": False, "is_paused": False}
        return {
            "position_ms": self.position_ms(),
            "is_playing": self.is_playing(),
            "is_paused": self.is_paused(),
        }

    def apply_video_playback_snapshot(self, snapshot):
        """Apply a saved video position/state after loading a descriptor."""
        if self.current_type != "video":
            return
        snapshot = snapshot or {}
        try:
            position = int(snapshot.get("position_ms", 0) or 0)
        except (TypeError, ValueError):
            position = 0
        should_play = bool(snapshot.get("is_playing", False))
        should_pause = bool(snapshot.get("is_paused", False))

        self.set_position(position)
        if should_play:
            self.play()
        elif should_pause or position > 0:
            self.pause()
        else:
            self.pause()
        self.update_overlay_text()

    def sync_video_from(self, source_widget, tolerance_ms=650):
        """Synchronize this projection video with the preview widget.

        The projection owns its own player. This avoids
        VLC black screens caused by moving native windows while keeping the
        projected image close to the preview position/state.
        """
        if source_widget is None:
            return
        if source_widget.current_type != "video" or self.current_type != "video":
            return
        try:
            source_position = int(source_widget.position_ms() or 0)
            target_position = int(self.position_ms() or 0)
        except (TypeError, ValueError):
            return

        if abs(source_position - target_position) > int(tolerance_ms):
            self.set_position(source_position)

        source_playing = source_widget.is_playing()
        source_paused = source_widget.is_paused()
        if source_playing and not self.is_playing():
            self.play()
            self.set_position(source_position)
        elif source_paused and not self.is_paused():
            self.pause()
        self.update_overlay_text()

    def play(self):
        # Blackout hides the visual output, but it must not stop playback.
        # This keeps the live projection synchronized with the operator preview.
        if self.current_type != "video":
            return
        if self.current_backend == "vlc" and self.vlc_player:
            self._attach_vlc_to_widget(self._video_output_widget or self.vlc_video_widget)
            self.vlc_player.play()
            self.update_overlay_text()
            return
        self.media_player.play()
        self.set_muted(self._muted, force=True)

    def pause(self):
        if self.current_type != "video":
            return
        if self.current_backend == "vlc" and self.vlc_player:
            # libVLC pause() toggles; set_pause(1) always pauses.
            self.vlc_player.set_pause(1)
            self.update_overlay_text()
            return
        self.media_player.pause()

    def stop(self):
        if self.current_type != "video":
            return
        if self.current_backend == "vlc" and self.vlc_player:
            self.vlc_player.stop()
            self.update_overlay_text()
            return
        self.media_player.stop()

    def stop_all_video(self):
        self.media_player.stop()
        self.media_player.setMedia(QMediaContent())
        if self.vlc_player:
            self.vlc_player.stop()
        self.stop_text_background_video()

    def seek_relative(self, delta_ms):
        if self.current_type != "video":
            return
        duration = self.duration_ms()
        position = self.position_ms() + int(delta_ms)
        if duration:
            position = min(position, duration)
        self.set_position(max(0, position))

    def set_position(self, position_ms):
        if self.current_type != "video":
            return
        position_ms = max(0, int(position_ms))
        if self.current_backend == "vlc" and self.vlc_player:
            self.vlc_player.set_time(position_ms)
            self.update_overlay_text()
            return
        self.media_player.setPosition(position_ms)

    def duration_ms(self):
        if self.current_backend == "vlc" and self.vlc_player:
            return max(0, int(self.vlc_player.get_length() or 0))
        return max(0, self.media_player.duration())

    def position_ms(self):
        if self.current_backend == "vlc" and self.vlc_player:
            return max(0, int(self.vlc_player.get_time() or 0))
        return max(0, self.media_player.position())

    def clear_media(self):
        self.stop_all_video()
        self.current_path = ""
        self.current_type = ""
        self.current_backend = ""
        self.current_text_title = ""
        self.current_text_body = ""
        self.current_text_footer = ""
        self.current_text_kind = "text"
        self.current_text_options = {}
        self.text_background_path = ""
        self.text_background_type = "none"
        self.label_image.clear()
        self.label_image.setText(self.empty_message())
        self.show_image_page()
        self.update_overlay_text()

    def set_panel_size(self, width, height, content_scale=1.0):
        """``content_scale``: preview size / real size, so text looks alike."""
        self.panel_width = int(width)
        self.panel_height = int(height)
        self.content_scale = float(content_scale)
        self.setFixedSize(self.panel_width, self.panel_height)
        if self.current_type == "image" and self.current_path:
            blackout = self.blackout_enabled
            self.load_image(self.current_path)
            if blackout:
                self.set_blackout(True)
        elif self.current_type == "text":
            self.apply_text_background()
            self.refresh_text_label()
        self.update_overlay_geometry()

    def set_blackout(self, enabled):
        """Show or hide the blackout layer without changing playback/audio state."""
        self.blackout_enabled = enabled
        if enabled:
            self.stacked.setCurrentWidget(self.blackout_label)
            self.update_overlay_text()
            return

        if self.current_type == "video":
            self.stacked.setCurrentWidget(
                self.vlc_video_widget
                if str(self.current_backend).startswith("vlc")
                else self.video_widget
            )
        elif self.current_type == "text":
            self.stacked.setCurrentWidget(self.text_page)
        else:
            self.show_image_page()
        self.update_overlay_text()

    def set_loop_enabled(self, enabled):
        self.loop_enabled = enabled

    def set_muted(self, muted, force=False):
        """Silence or enable the audio of this panel only.

        On Windows, libVLC mute/volume act on the whole process, so muting one
        player would silence the others. A silent panel has its audio track
        switched off instead.
        """
        muted = bool(muted)
        if not force and self._muted == muted:
            return

        self._muted = muted
        self.media_player.setMuted(muted)
        self.media_player.setVolume(0 if muted else 100)
        if self.vlc_player:
            if self._vlc_media is not None:
                # Used from the next play() on, when the video loops.
                self._vlc_media.add_option(VLC_SILENT_START if muted else VLC_DEFAULT_TRACK)
            if not muted:
                self.vlc_player.audio_set_mute(False)
                self.vlc_player.audio_set_volume(100)
            self._apply_vlc_audio_track()

    def _apply_vlc_audio_track(self):
        """Switch the audio track on or off to match the mute state."""
        if self.current_backend != "vlc" or not self.vlc_player:
            return
        has_audio = self.vlc_player.audio_get_track() != -1
        if self._muted and has_audio:
            self.vlc_player.audio_set_track(-1)
        elif not self._muted and not has_audio:
            tracks = [item[0] for item in self.vlc_player.audio_get_track_description() or []]
            tracks = [track for track in tracks if track != -1]
            if tracks:
                self.vlc_player.audio_set_track(tracks[0])

    def show_image_page(self):
        self.blackout_enabled = False
        self.stacked.setCurrentWidget(self.label_image)
        self.fade_effect.setOpacity(0.0)
        self.fade_animation.stop()
        self.fade_animation.setStartValue(0.0)
        self.fade_animation.setEndValue(1.0)
        self.fade_animation.start()
        self.update_overlay_text()

    def handle_media_status(self, status):
        if self.current_backend != "qt":
            return
        if status == QMediaPlayer.InvalidMedia:
            self.mediaError.emit(self.build_error_message())
            self.update_overlay_text()
            return
        if status != QMediaPlayer.EndOfMedia or not self.loop_enabled:
            self.update_overlay_text()
            return
        self.media_player.setPosition(0)
        self.media_player.play()
        self.set_muted(self._muted)
        self.update_overlay_text()

    def handle_media_error(self, *_args):
        if self.current_backend != "qt":
            return
        if self.media_player.error() == QMediaPlayer.NoError:
            return
        message = self.build_error_message()
        if message != self._last_error_message:
            self._last_error_message = message
            self.mediaError.emit(message)
        self.update_overlay_text()

    @staticmethod
    def _restart_vlc_player(player):
        """Replay from the beginning. In the Ended state libVLC ignores
        set_time()/play(); only stop() makes the media playable again."""
        player.stop()
        player.play()

    def poll_video_status(self):
        if self.current_type == "text":
            if (
                vlc
                and self.bg_vlc_player
                and self.text_background_type == "video"
                and self.bg_vlc_player.get_state() == vlc.State.Ended
            ):
                self._restart_vlc_player(self.bg_vlc_player)
            return
        if self.current_type != "video":
            return
        if self.current_backend == "vlc" and self.vlc_player:
            state = self.vlc_player.get_state()
            self._apply_vlc_audio_track()
            if vlc and state == vlc.State.Ended and self.loop_enabled:
                self._restart_vlc_player(self.vlc_player)
            elif vlc and state == vlc.State.Error:
                message = self.build_error_message(
                    extra_detail=(
                        "O VLC retornou erro ao abrir/reproduzir esta mídia. "
                        "Verifique se o VLC 64-bit está instalado e se o arquivo "
                        "não está corrompido."
                    )
                )
                if message != self._last_error_message:
                    self._last_error_message = message
                    self.mediaError.emit(message)
        self.notify_status_changed()

    def notify_status_changed(self, *_args):
        self.statusChanged.emit()
        self.update_overlay_text()

    def is_playing(self):
        # Blackout only hides the image. Reporting it as "stopped" made the
        # projection sync replay and seek the hidden video at every tick.
        if self.current_type != "video":
            return False
        if self.current_backend == "vlc" and self.vlc_player:
            return bool(self.vlc_player.is_playing())
        return self.media_player.state() == QMediaPlayer.PlayingState

    def is_paused(self):
        if self.current_type != "video":
            return False
        if self.current_backend == "vlc" and self.vlc_player and vlc:
            return self.vlc_player.get_state() == vlc.State.Paused
        return self.media_player.state() == QMediaPlayer.PausedState

    def build_error_message(self, extra_detail=""):
        error_text = ""
        if self.current_backend == "qt":
            error_text = self.media_player.errorString().strip()
        file_name = os.path.basename(self.current_path) if self.current_path else "mídia não informada"
        base_message = f"Erro ao reproduzir a parte {self.panel_number}: {file_name}"
        details = [detail for detail in (extra_detail, error_text) if detail]
        if details:
            base_message += "\n\nDetalhe: " + "\n".join(details)
        if self.current_backend == "vlc":
            base_message += (
                "\n\nBackend usado: VLC. Confirme se o VLC 64-bit está "
                "instalado no Windows e se o pacote python-vlc está no ambiente."
            )
        else:
            base_message += (
                "\n\nBackend usado: Qt Multimedia. Para melhor compatibilidade, "
                "instale o VLC 64-bit; o ScreenChurch usará o VLC automaticamente."
            )
        return base_message

    def media_state_text(self):
        if self.blackout_enabled:
            return "blackout"
        if self.current_type == "video":
            if self.is_playing():
                return "tocando"
            if self.is_paused():
                return "pausado"
            return "carregado/parado"
        if self.current_type == "image":
            return "imagem"
        if self.current_type == "text":
            return self.current_text_kind
        return "vazio"

    def current_media_label(self):
        if self.current_path:
            return os.path.basename(self.current_path)
        if self.current_type == "text":
            return self.current_text_title or "Texto"
        return "Sem mídia"

    def overlay_text(self):
        if self.current_type:
            backend = f" | {self.current_backend.capitalize()}" if self.current_backend else ""
            return (
                f"Parte {self.panel_number} | {self.current_media_label()} | "
                f"{self.media_state_text()}{backend}"
            )
        return f"Parte {self.panel_number} | {self.media_state_text()}"

    def update_overlay_text(self):
        self._overlay_text = self.overlay_text()
        self.overlay_label.setText(self._overlay_text)
        self.update_overlay_geometry()

    def update_overlay_geometry(self):
        if not self.show_overlay:
            return
        self.overlay_label.setGeometry(0, self.height() - 24, self.width(), 24)
        self.overlay_label.raise_()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.update_overlay_geometry()
