"""
single_instance.py — Single instance guard using a Windows named mutex and event.
"""

import ctypes

MUTEX_NAME = "Global\\BluetoothMediaBridge_SingleInstance"
EVENT_NAME = "Global\\BluetoothMediaBridge_ShowWindow"


def acquire_mutex():
    """Return the mutex handle, or None if another instance is running."""
    handle = ctypes.windll.kernel32.CreateMutexW(None, False, MUTEX_NAME)
    last_err = ctypes.windll.kernel32.GetLastError()
    if last_err == 183:  # ERROR_ALREADY_EXISTS
        ctypes.windll.kernel32.CloseHandle(handle)
        return None
    return handle


def signal_existing_instance():
    """Ask the running instance to show its window."""
    handle = ctypes.windll.kernel32.OpenEventW(
        0x0002, False, EVENT_NAME  # EVENT_MODIFY_STATE
    )
    if handle:
        ctypes.windll.kernel32.SetEvent(handle)
        ctypes.windll.kernel32.CloseHandle(handle)
