from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication

from app.config import AppConfig
from app.settings_window import SettingsWindow, _StatusDot


@pytest.fixture
def window(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> SettingsWindow:
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    app = QApplication.instance() or QApplication([])
    window = SettingsWindow(AppConfig(tmp_path / "config.json"))
    window._app = app  # PySide destroys the application when its last reference is dropped
    return window


@pytest.mark.parametrize("state, color", _StatusDot._COLORS.items())
def test_status_dot_is_drawn_in_the_state_color(window: SettingsWindow, state: str, color: str) -> None:
    window._status_dot.set_state(state)
    image = window.grab().toImage()
    center = window._status_dot.geometry().center() * image.devicePixelRatio()
    assert image.pixelColor(center).name().upper() == color


def test_fix_driver_button_is_offered_only_for_a_driver_error(window: SettingsWindow) -> None:
    button = window._fix_driver_btn
    assert button.isHidden()
    window.show_error("exe missing")
    assert button.isHidden()
    window.show_error("dongle", can_fix_driver=True)
    assert not button.isHidden()
    window.update_connection_state("INITIALIZING")
    assert button.isHidden()
