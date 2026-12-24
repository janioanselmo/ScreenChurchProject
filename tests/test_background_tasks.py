"""Copy and backup: cancelling, failures and the backup inside its own folder."""

from __future__ import annotations

import os
import time
import zipfile
from pathlib import Path

import pytest
from PyQt5.QtCore import QTimer
from PyQt5.QtWidgets import QApplication, QProgressDialog, QPushButton, QWidget

import background_tasks


@pytest.fixture
def parent(qapp):
    widget = QWidget()
    yield widget
    widget.deleteLater()


@pytest.fixture
def slow_source(tmp_path, monkeypatch):
    """200 chunks with a pause each: about 4 s when not cancelled."""
    monkeypatch.setattr(background_tasks, "_CHUNK_BYTES", 1024)
    source = tmp_path / "video.mp4"
    source.write_bytes(os.urandom(200 * 1024))
    real_open = open

    def slow_open(path, mode="r", *args, **kwargs):
        handle = real_open(path, mode, *args, **kwargs)
        if mode == "rb":
            read = handle.read

            class Slow:
                def __enter__(self):
                    return self

                def __exit__(self, *exc):
                    handle.close()

                def read(self, size):
                    time.sleep(0.02)
                    return read(size)

            return Slow()
        return handle

    monkeypatch.setattr(background_tasks, "open", slow_open, raising=False)
    return source


def cancel_soon(delay=200):
    def cancel():
        dialog = next(w for w in QApplication.topLevelWidgets() if isinstance(w, QProgressDialog) and w.isVisible())
        dialog.findChild(QPushButton).click()

    QTimer.singleShot(delay, cancel)


def test_copy(parent, tmp_path):
    source = tmp_path / "a b.mp4"
    source.write_bytes(os.urandom(100_000))
    out = tmp_path / "out"
    path = background_tasks.copy_file_to_folder(parent, str(source), str(out))
    assert Path(path).read_bytes() == source.read_bytes()
    assert os.listdir(out) == ["a_b.mp4"]


def test_cancel_stops_the_copy_and_keeps_the_ui_alive(parent, slow_source, tmp_path):
    out = tmp_path / "out"
    ticks = []
    timer = QTimer()
    timer.timeout.connect(lambda: ticks.append(1))
    timer.start(10)
    cancel_soon()
    path = background_tasks.copy_file_to_folder(parent, str(slow_source), str(out))
    assert path is None
    assert os.listdir(out) == []
    assert 5 < len(ticks) < 150  # event loop alive, and far less than the 4 s copy


def test_failed_copy_leaves_nothing_behind(parent, tmp_path, monkeypatch, boxes):
    source = tmp_path / "a.mp4"
    source.write_bytes(b"x" * 5000)
    out = tmp_path / "out"

    def disk_full(*_args):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(background_tasks.os, "replace", disk_full)
    assert background_tasks.copy_file_to_folder(parent, str(source), str(out)) is None
    assert os.listdir(out) == []
    assert "No space left" in boxes[0][1]


def test_backup_inside_its_own_folder(parent, tmp_path):
    root = tmp_path / "data"
    (root / "backups").mkdir(parents=True)
    (root / "backups" / "old.zip").write_bytes(b"old")
    (root / "media" / "empty").mkdir(parents=True)
    (root / "media" / "ação.mp4").write_bytes(os.urandom(300_000))
    for target in (root / "backups" / "new", root / "other"):
        path = background_tasks.make_archive_in_background(
            parent, str(target), str(root), exclude_dirs=[str(root / "backups")]
        )
        assert Path(path) == target.with_suffix(".zip")
        with zipfile.ZipFile(path) as archive:
            assert archive.testzip() is None
            assert sorted(archive.namelist()) == ["media/", "media/ação.mp4", "media/empty/"]
            assert archive.read("media/ação.mp4") == (root / "media" / "ação.mp4").read_bytes()
        assert not target.with_suffix(".zip.part").exists()


def test_cancelled_backup_keeps_the_previous_one(parent, slow_source, tmp_path):
    previous = tmp_path / "backup.zip"
    previous.write_bytes(b"previous")
    cancel_soon()
    assert background_tasks.make_archive_in_background(parent, str(tmp_path / "backup"), str(tmp_path)) is None
    assert previous.read_bytes() == b"previous"
    assert not (tmp_path / "backup.zip.part").exists()
