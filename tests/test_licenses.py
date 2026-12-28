"""The distributed program is GPLv3 and takes every license text with it."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
INSTALLER = (ROOT / "installer" / "ScreenChurch.iss").read_text(encoding="utf-8")


@pytest.mark.parametrize(
    "name, title",
    [
        ("GPL-3.0.txt", "GNU GENERAL PUBLIC LICENSE"),
        ("LGPL-3.0.txt", "GNU LESSER GENERAL PUBLIC LICENSE"),
        ("LGPL-2.1.txt", "GNU LESSER GENERAL PUBLIC LICENSE"),
        ("Apache-2.0.txt", "Apache License"),
        ("Python.txt", "PYTHON SOFTWARE FOUNDATION LICENSE"),
        ("PyInstaller.txt", "PyInstaller"),
        ("PyQt5-sip-BSD.txt", "Redistribution and use"),
        ("Qt-third-party.txt", "FreeType"),
    ],
)
def test_license_texts(name, title):
    text = (ROOT / "licenses" / name).read_text(encoding="utf-8")
    assert title in text
    assert name in (ROOT / "licenses" / "README.txt").read_text(encoding="utf-8")


def test_own_code_stays_mit_and_the_package_takes_the_licenses():
    assert (ROOT / "LICENSE").read_text(encoding="utf-8").startswith("MIT License")
    assert '"licenses"' in (ROOT / "ScreenChurchProject.spec").read_text(encoding="utf-8")
    assert re.search(r"^LicenseFile=.*GPL-3\.0\.txt", INSTALLER, re.M)


def test_about_tells_the_license(window, boxes):
    window.show_about()
    assert "GPL" in boxes[-1][1]
