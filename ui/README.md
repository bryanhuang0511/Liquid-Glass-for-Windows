# `ui/` — Control Center Frontend

PyWebView (EdgeChromium) interface rendered from [`index.html`](index.html).

- **Static Dark-Glass Aesthetics**: Pure CSS gradients without expensive continuous `backdrop-filter` passes.
- **Standalone Desktop Workflow**: Multi-DPI (`96px` zoom & `48px` desktop) live preview, 4 optical sliders, backup count, and apply/restore progress bar.
- **Zero-Resident Logon Task Controls**: Toggle the highest-privilege Windows Task Scheduler refresh task (`LiquidGlassDesktopApplyOnLogon`) with selectable startup delay (`10s` / `15s` / `30s`) and optional one-click UAC elevation for Public Desktop shortcuts.
