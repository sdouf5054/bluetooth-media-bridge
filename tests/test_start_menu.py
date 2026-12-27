from __future__ import annotations

from pathlib import Path

import pythoncom
import pytest
from win32com.propsys import propsys, pscon
from win32com.shell import shell

from app import start_menu
from app.config import get_launch_target

APP_ID = "BluetoothMediaBridge.Test"


def read_shortcut(path: Path) -> tuple[str, str, str]:
    """Return target, arguments and AppUserModelID."""
    link = pythoncom.CoCreateInstance(
        shell.CLSID_ShellLink, None, pythoncom.CLSCTX_INPROC_SERVER, shell.IID_IShellLink
    )
    link.QueryInterface(pythoncom.IID_IPersistFile).Load(str(path))
    store = link.QueryInterface(propsys.IID_IPropertyStore)
    app_id = store.GetValue(pscon.PKEY_AppUserModel_ID).GetValue()
    return link.GetPath(shell.SLGP_RAWPATH)[0], link.GetArguments(), app_id


def test_new_shortcut_launches_the_app_with_its_id(tmp_path: Path) -> None:
    path = tmp_path / "Bridge.lnk"
    start_menu.write_shortcut(path, APP_ID)
    exe, arguments, app_id = read_shortcut(path)
    assert (exe.lower(), arguments) == (get_launch_target()[0].lower(), get_launch_target()[1])
    assert app_id == APP_ID


def test_existing_shortcut_keeps_its_target(tmp_path: Path) -> None:
    path = tmp_path / "Bridge.lnk"
    link = pythoncom.CoCreateInstance(
        shell.CLSID_ShellLink, None, pythoncom.CLSCTX_INPROC_SERVER, shell.IID_IShellLink
    )
    link.SetPath(r"C:\Windows\notepad.exe")
    link.SetArguments("--verbose")
    link.QueryInterface(pythoncom.IID_IPersistFile).Save(str(path), True)

    start_menu.write_shortcut(path, APP_ID)
    exe, arguments, app_id = read_shortcut(path)
    assert (exe.lower(), arguments, app_id) == (r"c:\windows\notepad.exe", "--verbose", APP_ID)


@pytest.mark.parametrize("registered", [True, False])
def test_shortcut_is_written_only_when_the_id_is_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, registered: bool
) -> None:
    path = tmp_path / "Bridge.lnk"
    monkeypatch.setattr(start_menu, "SHORTCUT_PATH", path)
    monkeypatch.setattr(start_menu, "_is_registered", lambda _app_id: registered)
    start_menu.ensure_shortcut(APP_ID)
    assert path.exists() is not registered
