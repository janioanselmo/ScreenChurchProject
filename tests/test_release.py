"""One version number, project identification, isolated test profile."""

from __future__ import annotations

import re
from pathlib import Path

import constants
import error_handler
import main_window

ROOT = Path(__file__).resolve().parents[1]
VERSION = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
INSTALLER = (ROOT / "installer" / "ScreenChurch.iss").read_text(encoding="utf-8")


def about(window, boxes):
    window.show_about()
    return boxes[-1][1]


def test_only_the_version_file_has_the_number():
    assert re.fullmatch(r"\d+\.\d+\.\d+", VERSION)
    assert constants.APP_VERSION == VERSION
    for name in ("build_installer_windows.ps1", "build_windows.ps1", "installer/ScreenChurch.iss", "README.md"):
        text = (ROOT / name).read_text(encoding="utf-8")
        assert not re.search(r"(?:Version\W{1,5}|_v)\d+\.\d+\.\d+", text), name


def test_changelog_starts_with_the_version():
    first = re.search(r"^## \[(.+?)\]", (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"), re.M)
    assert first.group(1) == VERSION


def test_about_shows_version_and_project_page(window, boxes):
    text = about(window, boxes)
    assert VERSION in text and "github.com/janioanselmo/ScreenChurchProject" in text


def test_personal_project_has_no_company_contact(window, boxes):
    assert "ensa.com.br" not in about(window, boxes)
    assert "ensa.com.br" not in INSTALLER


def test_data_folder_from_the_environment_keeps_its_own_settings(monkeypatch, tmp_path, qapp):
    """A test profile must not change the settings of the installed program."""
    opened = []
    monkeypatch.setattr(main_window, "QSettings", lambda *args: opened.append(args))
    main_window.open_settings()
    assert opened[-1][0] == str(tmp_path / "data" / "config" / "settings.ini")
    monkeypatch.delenv("SCREENCHURCH_DATA_DIR")
    main_window.open_settings()
    assert opened[-1] == (constants.ORGANIZATION_NAME, constants.APP_NAME)


def test_log_goes_to_the_same_folder_as_the_data(monkeypatch, tmp_path):
    monkeypatch.undo()
    monkeypatch.setenv("SCREENCHURCH_DATA_DIR", str(tmp_path / "other"))
    assert Path(error_handler._resolve_logs_dir()) == tmp_path / "other" / "logs"
