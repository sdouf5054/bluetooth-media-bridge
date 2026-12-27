"""
start_menu.py — Start menu shortcut that gives the app its name in Windows.

  - ensure_shortcut(app_id): creates the shortcut if no Start menu entry has this
    AppUserModelID; raises pythoncom.com_error if Windows refuses
"""

from __future__ import annotations

import logging
import os
from pathlib import Path

import pythoncom
from win32com.propsys import propsys, pscon
from win32com.shell import shell

from .config import get_launch_target

logger = logging.getLogger(__name__)

SHORTCUT_PATH = (
    Path(os.environ["APPDATA"])
    / "Microsoft/Windows/Start Menu/Programs/Bluetooth Bridge.lnk"  # media controls show the file name
)
_ICON_PATH = Path(__file__).resolve().parent / "assets" / "simple" / "icon.ico"


def ensure_shortcut(app_id: str) -> None:
    if _is_registered(app_id):
        return
    write_shortcut(SHORTCUT_PATH, app_id)
    logger.info("Start menu shortcut written: %s", SHORTCUT_PATH)


def _is_registered(app_id: str) -> bool:
    # Finds the entry by ID, so a renamed shortcut still counts
    try:
        shell.SHCreateItemFromParsingName(
            f"shell:AppsFolder\\{app_id}", None, shell.IID_IShellItem
        )
        return True
    except pythoncom.com_error:
        return False


def write_shortcut(path: Path, app_id: str) -> None:
    """An existing shortcut at path keeps its target and only gets the ID."""
    link = pythoncom.CoCreateInstance(
        shell.CLSID_ShellLink, None, pythoncom.CLSCTX_INPROC_SERVER, shell.IID_IShellLink
    )
    file = link.QueryInterface(pythoncom.IID_IPersistFile)
    if path.exists():
        file.Load(str(path), 2)  # STGM_READWRITE
    else:
        exe, arguments = get_launch_target()
        link.SetPath(exe)
        link.SetArguments(arguments)
        if _ICON_PATH.is_file():
            link.SetIconLocation(str(_ICON_PATH), 0)

    store = link.QueryInterface(propsys.IID_IPropertyStore)
    store.SetValue(pscon.PKEY_AppUserModel_ID, propsys.PROPVARIANTType(app_id, pythoncom.VT_LPWSTR))
    store.Commit()
    file.Save(str(path), True)
