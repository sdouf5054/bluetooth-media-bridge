from __future__ import annotations

import os
from pathlib import Path

import pytest

from app.dongle_driver import find_winusb_inf

ZADIG_INF = 'DeviceID = "VID_2357&PID_0604"\nProvider = "libwdi"\nInclude = winusb.inf\n'


def add_inf(folder: Path, name: str, text: str, mtime: int) -> Path:
    path = folder / name
    path.write_text(text, encoding="utf-16")
    os.utime(path, (mtime, mtime))
    return path


def test_newest_zadig_package_for_the_dongle_is_chosen(tmp_path: Path) -> None:
    add_inf(tmp_path, "oem1.inf", ZADIG_INF, 100)
    newest = add_inf(tmp_path, "oem2.inf", ZADIG_INF, 200)
    add_inf(tmp_path, "oem3.inf", "USB\\VID_2357&PID_0604 ;TP-Link Bluetooth", 300)
    add_inf(tmp_path, "oem4.inf", ZADIG_INF.replace("VID_2357&PID_0604", "VID_8087&PID_0033"), 400)
    assert find_winusb_inf(tmp_path) == newest


def test_missing_package_points_to_zadig(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="Zadig"):
        find_winusb_inf(tmp_path)
