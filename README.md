# Liquid Glass for Windows

[English](README.md) | [中文 (繁體)](README_zh.md)

Windows 11 standalone desktop icon utility (`v4.0.0`). Generates multi-resolution frosted glass `.ico` files (`256px` down to `16px`) for user and public desktop shortcuts plus the Recycle Bin, with optional silent logon refresh via Windows Task Scheduler and `0 MB` background memory footprint.

> Starting with `v4.0.0`, this repository focuses strictly on Desktop icons. Real-time Taskbar, Start Menu, and System Tray Windhawk rendering is maintained separately and is never modified or disabled by this app.

---

## File List and Component Roles

| Path | Role | Core Responsibility |
|---|---|---|
| [`main.py`](main.py) | CLI and App Entrypoint | Dispatches GUI (`--settings`), headless CLI (`--apply` / `--restore`), elevated Public Desktop retries (`--apply-admin` / `--restore-admin`), and logon task setup (`--install-logon-task` / `--uninstall-logon-task`) |
| [`liquid_glass/`](liquid_glass/README.md) | Core Python Package | Contains `specs.py`, `runtime.py`, `renderer.py`, `shortcut_manager.py`, `tray_controller.py`, and `web_api.py` |
| [`ui/`](ui/README.md) | Control Center UI | PyWebView EdgeChromium interface for multi-DPI previews, 4 optical sliders, backup count, and logon task controls |
| [`setup_desktop_login_task.ps1`](setup_desktop_login_task.ps1) | Logon Task Helper | PowerShell script to install, uninstall, or inspect the `LiquidGlassDesktopApplyOnLogon` scheduled task |
| [`assets/`](assets/) | Application Assets | App icons (`app.ico`, `app.png`) |
| [`tests/`](tests/) | Test Suite | `pytest` coverage (`65` tests) for optical math, `.lnk`/`.url` round-trips, AUMID fallback, Recycle Bin dual-state icons, read-only shortcuts, logon task XML/CLI, `--check`, and UI controls |
| [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) | Engineering Docs | Architecture overview and key invariants |
| [`指引.md`](指引.md) / [`CHANGELOG.md`](CHANGELOG.md) | Manual & Changelog | Extended Traditional Chinese guide and release history |

---

## Core Architecture and Capabilities

* **Standalone Desktop Core**: Transforms user and public desktop shortcuts (`.lnk`, `.url`, and MSIX/AUMID Store apps) plus the Windows Recycle Bin (`empty`/`full` dual-state) with byte-exact backups in `Original_Shortcuts_Backup/`, read-only shortcut attribute preservation, and automatic stale-backup refresh when apps update.
* **Zero-Resident Operation**: Closing the control window exits the process immediately (`0 MB` idle RAM). Legacy `--autostart` invocations run a single silent `--apply desktop` pass and exit.
* **Silent Logon Refresh Task**: Registers `LiquidGlassDesktopApplyOnLogon` (`RunLevel: HighestAvailable`, configurable `10s` / `15s` / `30s` delay) via native `schtasks /XML` to catch newly added or updated shortcuts—including Public Desktop items—without UAC prompts.
* **Optical Liquid Glass Shader**: Float32 NumPy/PIL rendering with translucent ice-white highlights (`<= 0.90` alpha), directional Fresnel bevels, and seam glint detection.
* **Smooth Config Migration**: Existing `v1.x`–`v3.x` `config.json` files migrate automatically to the clean `v4.0.0` desktop-only schema while keeping desktop optical sliders intact.

---

## Quick Start and Development

### Portable Release

1. Download **`LiquidGlassForWindows_v4.0.0_Portable.zip`** from [GitHub Releases](https://github.com/bryanhuang0511/Liquid-Glass-for-Windows/releases).
2. Extract to a permanent folder (for example, `Tools\Liquid_Glass_for_Windows`) so Windows shortcut icon references remain valid.
3. Run **`LiquidGlassForWindows.exe`** (or **`啟動圖示中樞.bat`**), adjust sliders if desired, and click apply.
4. *(Optional)* Toggle the **logon refresh task** inside the UI (or run `setup_desktop_login_task.ps1 -Install`) so icons re-sync automatically after reboot.

Runtime data (`config.json`, `IconVault/`, `Original_Shortcuts_Backup/`) is stored inside the extracted folder. Run icon restoration inside the app before moving or deleting the folder.

### Build and Test from Source

```powershell
# 1. Install dependencies (Python 3.12+ recommended, Windows 11 x64)
pip install -r requirements.txt pytest

# 2. Run unit and optical test suite
python -m pytest tests -q

# 3. Launch UI from source
python main.py

# 4. Package standalone onedir EXE and Portable ZIP (releases/)
.\build.ps1 -Version "4.0.0" -PackageZip
.\verify_build.ps1
```

---

## License

Released under the [MIT License](LICENSE).
