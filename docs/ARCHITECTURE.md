# System Architecture

## Standalone Zero-Resident Design (`v4.0.0`)

```text
+-------------------------------------------------------------------+
|                        User / Windows OS                          |
+-----------------------+--------------------------+----------------+
                        |                          |
                        | (On-demand GUI)          | (Logon Task: +15s delay)
                        v                          v
        +---------------+---------------+   +------+----------------------+
        | LiquidGlassForWindows.exe     |   | LiquidGlassForWindows.exe   |
        | (--settings)                  |   | (--apply desktop)           |
        |  * PyWebView EdgeChromium     |   |  * HighestAvailable (no UAC)|
        |  * Live multi-DPI previews    |   |  * Updates User/Public .lnk |
        |  * Exits cleanly on close     |   |    & Recycle Bin icons      |
        |    (0 MB resident)            |   |  * Exits immediately        |
        +-------------------------------+   +-----------------------------+
```

## Key Invariants

1. **Byte-Exact Backup & Recovery**: Original `.lnk` / `.url` shortcuts are copied byte-for-byte into `Original_Shortcuts_Backup/` (and Recycle Bin registry defaults into `system_icons_backup.json`) before replacement. Restoration detects ownership via `IconVault/` path signatures regardless of folder relocation.
2. **Read-Only Shortcut Compatibility**: `_writable_file()` temporarily lifts and restores the Windows Read-Only attribute during apply/restore so locked shortcuts (protected against third-party cold-start icon overwrites) remain manageable.
3. **Zero Forced UAC**: Normal desktop shortcuts and UI previews run under standard privileges. Admin elevation (`--apply-admin` / `relaunch_admin` / `--install-logon-task`) is only requested interactively for `PublicDesktop` shortcuts or Task Scheduler registration.
4. **Decoupled Real-Time Mods**: Starting with `v4.0.0`, real-time Taskbar / Start Menu / System Tray rendering lives outside this repository as a separate Windhawk module. This application never modifies Windhawk configs or files.
