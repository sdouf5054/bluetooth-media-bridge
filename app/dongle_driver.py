"""
dongle_driver.py — Puts the dongle back on the WinUSB driver that Zadig stored on this PC.

  - reinstall_winusb(): asks for administrator approval, blocks until the install
    ends, raises OSError if it fails or is declined
  - Run as a script (by reinstall_winusb, elevated): installs the driver and exits
    with the Windows error code, 0 on success
"""

from __future__ import annotations

import ctypes
import os
import sys
from ctypes import wintypes
from pathlib import Path

DEVICE_ID = "VID_2357&PID_0604"  # TP-Link UB500

_INSTALLFLAG_FORCE = 1  # without it Windows keeps the newer TP-Link driver
_ERROR_NO_SUCH_DEVINST = 0xE000020B
_SEE_MASK_NOCLOSEPROCESS = 0x40
_SEE_MASK_NOASYNC = 0x100  # required when the calling thread has no message loop


class _ShellExecuteInfo(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("fMask", wintypes.ULONG),
        ("hwnd", wintypes.HWND),
        ("lpVerb", wintypes.LPCWSTR),
        ("lpFile", wintypes.LPCWSTR),
        ("lpParameters", wintypes.LPCWSTR),
        ("lpDirectory", wintypes.LPCWSTR),
        ("nShow", ctypes.c_int),
        ("hInstApp", wintypes.HINSTANCE),
        ("lpIDList", ctypes.c_void_p),
        ("lpClass", wintypes.LPCWSTR),
        ("hkeyClass", wintypes.HKEY),
        ("dwHotKey", wintypes.DWORD),
        ("hIcon", wintypes.HANDLE),
        ("hProcess", wintypes.HANDLE),
    ]


def find_winusb_inf(inf_dir: Path = Path(os.environ["SystemRoot"]) / "INF") -> Path:
    """Return the newest stored WinUSB package made by Zadig (libwdi) for the dongle."""
    matches = []
    for path in inf_dir.glob("oem*.inf"):
        data = path.read_bytes().replace(b"\0", b"")  # INF files are ANSI or UTF-16
        if all(text in data for text in (DEVICE_ID.encode(), b"libwdi", b"winusb.inf")):
            matches.append(path)
    if not matches:
        raise FileNotFoundError(
            "No WinUSB driver for the dongle is stored on this PC. Install it once with Zadig."
        )
    return max(matches, key=lambda path: path.stat().st_mtime)


def reinstall_winusb() -> None:
    find_winusb_inf()

    info = _ShellExecuteInfo(
        cbSize=ctypes.sizeof(_ShellExecuteInfo),
        fMask=_SEE_MASK_NOCLOSEPROCESS | _SEE_MASK_NOASYNC,
        lpVerb="runas",
        lpFile=sys.executable,
        lpParameters=f'-I "{Path(__file__).resolve()}"',
        nShow=0,  # SW_HIDE
    )
    shell32 = ctypes.WinDLL("shell32", use_last_error=True)
    if not shell32.ShellExecuteExW(ctypes.byref(info)):
        raise ctypes.WinError(ctypes.get_last_error())

    kernel32 = ctypes.WinDLL("kernel32")
    process = wintypes.HANDLE(info.hProcess)
    code = wintypes.DWORD()
    kernel32.WaitForSingleObject(process, wintypes.DWORD(0xFFFFFFFF))  # INFINITE
    kernel32.GetExitCodeProcess(process, ctypes.byref(code))
    kernel32.CloseHandle(process)

    if code.value == _ERROR_NO_SUCH_DEVINST:
        raise OSError("The Bluetooth dongle is not plugged in.")
    if code.value:
        raise OSError(f"Driver installation failed (error 0x{code.value:08X}).")


def _install() -> int:
    newdev = ctypes.WinDLL("newdev", use_last_error=True)
    ok = newdev.UpdateDriverForPlugAndPlayDevicesW(
        None, f"USB\\{DEVICE_ID}", str(find_winusb_inf()), _INSTALLFLAG_FORCE, None
    )
    return 0 if ok else ctypes.get_last_error()


if __name__ == "__main__":
    sys.exit(_install())
