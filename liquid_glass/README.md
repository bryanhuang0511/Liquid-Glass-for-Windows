# `liquid_glass/` — Core Modular Package

Single-responsibility Python package powering **Liquid Glass for Windows (`v4.0.0`, Desktop Standalone)**.

## Module Dependency Hierarchy

1. [`specs.py`](specs.py) — Pure-Python desktop optical specs, source/extension contracts, lifecycle defaults, and smooth config migration from `v1.x`–`v3.x` (zero heavy imports).
2. [`runtime.py`](runtime.py) — OS path resolution, Win32 ctypes bindings, DPI/WebView2 setup, admin elevation helpers, self-shortcut management, and Windows Task Scheduler logon-task XML management.
3. [`renderer.py`](renderer.py) — Float32 NumPy/PIL optical Liquid Glass shader, solid-backplate detection, multi-size ICO layering (`256px`–`16px`), and live preview rendering (lazy-imported).
4. [`shortcut_manager.py`](shortcut_manager.py) — `.lnk` COM & lossless `.url` text read/write, HICON/HBITMAP/AUMID 256px extraction, Recycle Bin dual-state registry handling, read-only attribute preservation, backup/stale-refresh logic, and batch orchestration.
5. [`tray_controller.py`](tray_controller.py) — `LiquidGlassApp` config/window lifecycle coordinator (single-window focus helper, separate WebView2 profiles, clean exit on window close with `0 MB` resident footprint).
6. [`web_api.py`](web_api.py) — Public PyWebView JS-Python bridge (`LiquidGlassApi`) for preview rendering, optical slider persistence, apply/restore batches, UAC retry, and logon-task toggles.
