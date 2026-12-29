"""Background workers for ScreenChurch.

Large media imports (multi-gigabyte videos) cannot run on the Qt event loop:
they would freeze the UI and may be killed by Windows as "not responding".
This module copies files in chunks on a QThread, reports progress to a modal
QProgressDialog, and supports cancellation.
"""

from __future__ import annotations

import os
import re
import shutil
import threading
import urllib.parse
import urllib.request
import zipfile

from PyQt5.QtCore import QEventLoop, QObject, QThread, QTimer, Qt, pyqtSignal
from PyQt5.QtWidgets import QMessageBox, QProgressDialog, QPushButton

from error_handler import log_warning


_CHUNK_BYTES = 4 * 1024 * 1024
_MAX_PAGE_BYTES = 10 * 1024 * 1024


def _remove_partial(path: str) -> None:
    try:
        if os.path.exists(path):
            os.remove(path)
    except OSError as cleanup_error:
        log_warning(f"Falha ao remover arquivo parcial {path}: {cleanup_error}")


def _run_file_worker(parent, worker, dialog) -> dict:
    """Run a cancellable file worker on a QThread until it has really finished.

    The local event loop only ends with the thread, so cancelling never blocks
    the UI and a running QThread is never destroyed (that aborts the process).
    """
    thread = QThread(parent)
    worker.moveToThread(thread)
    loop = QEventLoop()
    result = {"path": None, "error": None}

    def _on_finished(path: str) -> None:
        result["path"] = path
        thread.quit()

    def _on_failed(message: str) -> None:
        result["error"] = message
        thread.quit()

    def _on_cancel() -> None:
        # Called in the UI thread; the worker checks the event between chunks.
        worker.cancel()
        # Disabled, not removed: this runs inside the button's own signal.
        for button in dialog.findChildren(QPushButton):
            button.setEnabled(False)
        dialog.setLabelText("Cancelando…")
        dialog.show()

    thread.started.connect(worker.run)
    worker.finished.connect(_on_finished)
    worker.failed.connect(_on_failed)
    dialog.canceled.connect(_on_cancel)
    thread.finished.connect(loop.quit)
    thread.finished.connect(worker.deleteLater)

    dialog.show()
    thread.start()
    loop.exec_()
    thread.wait()
    thread.deleteLater()
    dialog.canceled.disconnect(_on_cancel)
    dialog.close()
    dialog.deleteLater()
    return result


class _CopyWorker(QObject):
    progress = pyqtSignal(int)
    finished = pyqtSignal(str)
    failed = pyqtSignal(str)

    def __init__(self, source: str, destination: str):
        super().__init__()
        self.source = source
        self.destination = destination
        self._cancelled = threading.Event()

    def cancel(self) -> None:
        """Thread-safe: may be called while run() is busy in another thread."""
        self._cancelled.set()

    def run(self) -> None:
        # Copy under a temporary name: an incomplete video must never look like
        # a library file, even if the disk fills up or the program is closed.
        partial = self.destination + ".part"
        try:
            size = os.path.getsize(self.source) or 1
            copied = 0
            last_percent = -1
            with open(self.source, "rb") as src, open(partial, "wb") as dst:
                while True:
                    if self._cancelled.is_set():
                        break
                    chunk = src.read(_CHUNK_BYTES)
                    if not chunk:
                        break
                    dst.write(chunk)
                    copied += len(chunk)
                    percent = int(copied * 100 / size)
                    if percent != last_percent:
                        last_percent = percent
                        self.progress.emit(percent)
            if self._cancelled.is_set():
                _remove_partial(partial)
                self.failed.emit("Cópia cancelada pelo operador.")
                return
            try:
                shutil.copystat(self.source, partial)
            except OSError:
                pass
            os.replace(partial, self.destination)
            self.finished.emit(self.destination)
        except Exception as error:
            _remove_partial(partial)
            self.failed.emit(str(error))


def _unique_destination(folder: str, source: str) -> str:
    os.makedirs(folder, exist_ok=True)
    base = os.path.basename(source)
    name, ext = os.path.splitext(base)
    safe = re.sub(r"[^\w\-.]+", "_", name, flags=re.UNICODE).strip("_") or "arquivo"
    candidate = os.path.join(folder, safe + ext.lower())
    counter = 2
    while os.path.exists(candidate):
        candidate = os.path.join(folder, f"{safe}_{counter}{ext.lower()}")
        counter += 1
    return candidate


def copy_file_to_folder(parent, source: str, destination_folder: str, *,
                        title: str = "Copiando arquivo") -> str | None:
    """Copy `source` into `destination_folder` showing a modal progress dialog.

    Returns the destination path on success, or None on cancel/failure. The
    dialog keeps the Qt event loop responsive while a QThread performs the I/O.
    """
    if not source or not os.path.isfile(source):
        return None

    destination = _unique_destination(destination_folder, source)

    dialog = QProgressDialog(
        f"Copiando {os.path.basename(source)}…",
        "Cancelar",
        0,
        100,
        parent,
    )
    dialog.setWindowTitle(title)
    dialog.setWindowModality(Qt.WindowModal)
    dialog.setMinimumDuration(0)
    dialog.setAutoClose(True)
    dialog.setAutoReset(False)
    dialog.setValue(0)

    worker = _CopyWorker(source, destination)
    worker.progress.connect(dialog.setValue)
    result = _run_file_worker(parent, worker, dialog)

    if result["error"]:
        log_warning(f"Falha ao copiar {source} -> {destination}: {result['error']}")
        QMessageBox.warning(parent, "Erro ao copiar", result["error"])
        return None
    return result["path"]


class _ArchiveWorker(QObject):
    finished = pyqtSignal(str)
    failed = pyqtSignal(str)

    def __init__(self, base_name: str, root_dir: str, exclude_dirs=()):
        super().__init__()
        self.destination = base_name + ".zip"
        self.root_dir = root_dir
        self.exclude_dirs = {os.path.normcase(os.path.abspath(d)) for d in exclude_dirs}
        self._cancelled = threading.Event()

    def cancel(self) -> None:
        """Thread-safe: may be called while run() is busy in another thread."""
        self._cancelled.set()

    def run(self) -> None:
        partial = self.destination + ".part"
        # The archive may be saved inside the folder being archived: skip the
        # file being written and the previous version it replaces.
        skip = {os.path.normcase(os.path.abspath(p)) for p in (partial, self.destination)}
        try:
            with zipfile.ZipFile(partial, "w", zipfile.ZIP_DEFLATED) as archive:
                for folder, dirs, files in os.walk(self.root_dir):
                    dirs[:] = sorted(
                        d for d in dirs
                        if os.path.normcase(os.path.abspath(os.path.join(folder, d))) not in self.exclude_dirs
                    )
                    if folder != self.root_dir:
                        archive.write(folder, os.path.relpath(folder, self.root_dir))
                    for name in sorted(files):
                        path = os.path.join(folder, name)
                        if os.path.normcase(os.path.abspath(path)) in skip:
                            continue
                        if not self._add_file(archive, path):
                            break
                    if self._cancelled.is_set():
                        break
            if self._cancelled.is_set():
                _remove_partial(partial)
                self.failed.emit("Backup cancelado pelo operador.")
                return
            os.replace(partial, self.destination)
            self.finished.emit(self.destination)
        except Exception as error:
            _remove_partial(partial)
            self.failed.emit(str(error))

    def _add_file(self, archive, path: str) -> bool:
        """Add one file in chunks; False when the operator cancelled."""
        info = zipfile.ZipInfo.from_file(
            path, os.path.relpath(path, self.root_dir), strict_timestamps=False
        )
        info.compress_type = zipfile.ZIP_DEFLATED
        with open(path, "rb") as src, archive.open(info, "w") as dst:
            while not self._cancelled.is_set():
                chunk = src.read(_CHUNK_BYTES)
                if not chunk:
                    return True
                dst.write(chunk)
        return False


def make_archive_in_background(parent, base_name: str, root_dir: str, *,
                               exclude_dirs=(),
                               title: str = "Criando backup") -> str | None:
    """Zip root_dir on a QThread with an indeterminate, cancellable dialog.

    ZIP creation for a multi-GB ScreenChurchData folder takes long enough to
    freeze the UI synchronously; Windows can flag the app as "not responding".
    Folders in exclude_dirs (previous backups) are left out.
    Returns the resulting archive path, or None on cancel/failure.
    """
    dialog = QProgressDialog(
        "Compactando dados em ZIP. Isto pode levar alguns minutos…",
        "Cancelar",
        0,
        0,  # 0/0 = indeterminate (busy) bar
        parent,
    )
    dialog.setWindowTitle(title)
    dialog.setWindowModality(Qt.WindowModal)
    dialog.setMinimumDuration(0)
    dialog.setAutoClose(True)
    dialog.setAutoReset(False)

    result = _run_file_worker(parent, _ArchiveWorker(base_name, root_dir, exclude_dirs), dialog)

    if result["error"]:
        log_warning(f"Falha ao criar backup em {base_name}: {result['error']}")
        QMessageBox.warning(parent, "Backup", result["error"])
        return None
    return result["path"]


def _fetch(url: str, headers: dict, timeout: int, cancelled: threading.Event, result: dict,
           data: bytes = None) -> None:
    try:
        if urllib.parse.urlsplit(url).scheme not in ("http", "https"):
            raise ValueError("Endereço não permitido: use http ou https.")
        request = urllib.request.Request(url, data=data, headers=headers or {})
        raw = b""
        with urllib.request.urlopen(request, timeout=timeout) as response:
            while not cancelled.is_set():
                chunk = response.read(64 * 1024)
                if not chunk:
                    break
                raw += chunk
                if len(raw) > _MAX_PAGE_BYTES:
                    raise ValueError("Página grande demais.")
            charset = response.headers.get_content_charset() or "utf-8"
        result.update(raw=raw, charset=charset)
    except Exception as error:
        result["error"] = str(error)


def fetch_url_in_background(parent, url: str, *, headers: dict = None,
                            timeout: int = 15,
                            title: str = "Buscando online",
                            label: str = "Buscando online…",
                            data: bytes = None):
    """Download a page on another thread with a modal progress dialog; `data` sends a POST.

    Returns (raw_bytes, charset) on success, or (None, None) on failure/cancel.
    urlopen cannot be interrupted, so cancelling returns at once and leaves the
    daemon thread to end by itself, without touching any Qt object.
    """
    dialog = QProgressDialog(label, "Cancelar", 0, 0, parent)
    dialog.setWindowTitle(title)
    dialog.setWindowModality(Qt.WindowModal)
    dialog.setMinimumDuration(200)  # avoid flashing for sub-200 ms responses

    cancelled = threading.Event()
    result = {}
    thread = threading.Thread(target=_fetch, args=(url, headers, timeout, cancelled, result, data), daemon=True)
    loop = QEventLoop()
    timer = QTimer()
    timer.setInterval(30)
    timer.timeout.connect(lambda: None if thread.is_alive() else loop.quit())
    dialog.canceled.connect(cancelled.set)
    dialog.canceled.connect(loop.quit)
    thread.start()
    timer.start()
    loop.exec_()
    timer.stop()
    was_cancelled = cancelled.is_set()
    dialog.canceled.disconnect()
    dialog.close()
    dialog.deleteLater()

    if was_cancelled:
        return None, None
    if "error" in result:
        # Without the query: it may carry a token.
        log_warning(f"Falha HTTP em {url.split('?')[0]}: {result['error']}")
        return None, None
    return result["raw"], result["charset"]
