# Bluetooth Media Bridge

Stream audio from your iPhone (or any A2DP source) to your PC over Bluetooth — with metadata, cover art, and media key control.

Built on [BTstack](https://github.com/bluekitchen/btstack) + Python/PySide6.

## How It Works

```
iPhone  ──A2DP──►  bt_bridge.exe  ──TCP/IPC──►  Python GUI
         AVRCP                      JSON events    (tray app)
```

`bt_bridge.exe` runs BTstack as a Bluetooth A2DP sink, decodes audio (AAC or SBC), and streams events to the Python GUI over a local TCP socket.

## Requirements

### Hardware
- **Realtek-chipset USB Bluetooth dongle** (tested: TP-Link UB500, RTL8761B)
- Other chipsets are untested and likely unsupported

### Software
- Windows 10/11
- [MSYS2](https://www.msys2.org/) (MinGW64) — only to build bt_bridge.exe, not to run it
- [Zadig](https://zadig.akeo.ie/) — to replace the dongle driver with WinUSB
- Python 3.11 or 3.12 (`winsdk` has no prebuilt package for newer versions)

## Setup

### 1. Replace Dongle Driver (Zadig)

1. Plug in your Bluetooth dongle
2. Open Zadig → Options → List All Devices
3. Select your dongle → Install **WinUSB** driver

> ⚠️ This replaces the default Windows BT driver. Your dongle will no longer work with Windows Bluetooth settings while WinUSB is active.

Windows can switch the dongle back to the TP-Link driver. The app then shows a **Fix driver** button that reinstalls the WinUSB driver made by Zadig (TP-Link UB500 only, needs administrator approval).

### 2. Install MSYS2 Dependencies

```bash
pacman -S mingw-w64-x86_64-gcc mingw-w64-x86_64-cmake mingw-w64-x86_64-ninja \
          mingw-w64-x86_64-portaudio mingw-w64-x86_64-fdk-aac
```

### 3. Clone

```bash
git clone --recurse-submodules https://github.com/sdouf5054/bluetooth-media-bridge
cd bluetooth-media-bridge
```

### 4. Build bt_bridge.exe

Open MSYS2 MinGW64 terminal:

```bash
cd bluetooth_bridge/btstack/port/windows-winusb
mkdir build && cd build
cmake .. -G "Ninja"
ninja bt_bridge -j$(nproc)
cp /mingw64/bin/libportaudio.dll /mingw64/bin/libfdk-aac-2.dll .
```

The last command puts the required DLLs next to bt_bridge.exe, so the app runs without MSYS2.

### 5. Add the Dongle Firmware

Download `rtl8761bu_fw.bin` and `rtl8761bu_config.bin` from [linux-firmware](https://git.kernel.org/pub/scm/linux/kernel/git/firmware/linux-firmware.git/tree/rtl_bt) and remove the `.bin` extension. Put both files in `%LOCALAPPDATA%\BluetoothMediaBridge` (create the folder if needed).

This folder also holds the pairing keys, the last connected device and the log, so deleting `build/` does not affect them.

### 6. Install Python Dependencies

```bash
pip install -r app/requirements.txt
```


## Running

```bash
python -m app.main
```

A tray icon will appear. The app also adds a **Bluetooth Bridge** shortcut to the Start menu; Windows shows the shortcut's name in the media controls, so rename the shortcut to change it.

- **First time:** on your iPhone, open Settings → Bluetooth and select **BT Bridge**.
- **After that:** the bridge connects to your iPhone automatically.

> **Note:** If Windows reports that `libportaudio.dll` or `libfdk-aac-2.dll` is missing, copy it from MSYS2's `mingw64\bin` folder to the `build/` folder that contains bt_bridge.exe. `build/` is not tracked by git, so deleting it also removes bt_bridge.exe and these DLLs.


## Features

| Feature | Status |
|---------|--------|
| AAC audio (iPhone preferred codec) | ✅ |
| SBC audio fallback | ✅ |
| AVRCP metadata (title, artist, album) | ✅ |
| Cover art download | ✅ |
| Media key control (play/pause/next/prev) | ✅ |
| Windows SMTC integration (taskbar media card) | ✅ |
| Auto-reconnect to last device | ✅ |
| System tray app | ✅ |
| Single instance enforcement | ✅ |

## Compatibility

### Bluetooth Dongles

| Chipset | Example | Support |
|---------|---------|---------|
| Realtek RTL8761B/BU | TP-Link UB500 | ✅ Tested |
| Realtek RTL8761B/BU | ASUS BT500 | ⚠️ Likely works, untested |
| Other Realtek | Various | ⚠️ Likely works, untested |
| Intel / CSR / Broadcom / MediaTek | Various | ❌ Not supported |

### Source Devices

| Device | Audio | Metadata | Cover Art |
|--------|-------|----------|-----------|
| iPhone (tested: iPhone 17 Pro, iOS 18) | ✅ | ✅ | ✅ |
| Other iPhone / iOS | ✅ likely | ✅ likely | ✅ likely |
| Android | ⚠️ untested | ⚠️ untested | ⚠️ untested |

## Project Structure

```
bluetooth-media-bridge/
├── app/                  # Python GUI (PySide6)
│   ├── main.py           # Entry point
│   ├── bridge_engine.py  # Core orchestrator
│   ├── tray_app.py       # System tray
│   ├── settings_window.py
│   ├── ipc_client.py     # TCP client for bt_bridge
│   ├── dongle_driver.py  # WinUSB driver repair
│   ├── smtc_manager.py   # Windows media controls
│   ├── start_menu.py     # Start menu shortcut
│   └── single_instance.py
├── bluetooth_bridge/
│   └── btstack/          # BTstack submodule
│       └── port/windows-winusb/
│           └── bt_bridge.c   # C core (A2DP sink + IPC server)
└── config.json           # Runtime config (auto-generated)
```

## Known Limitations

- Realtek dongles only (for now)
- Windows only
- Dongle must use WinUSB driver — incompatible with Windows native Bluetooth stack while active

---

## License

**Personal, non-commercial use only**, because of the BTstack license.

Based on [BTstack](https://github.com/bluekitchen/btstack) by BlueKitchen GmbH (non-commercial license).  
Python GUI and bt_bridge.c modifications: MIT.
