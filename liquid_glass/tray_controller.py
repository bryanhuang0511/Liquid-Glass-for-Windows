"""liquid_glass/tray_controller.py -- 應用程式視窗控制器與生命週期管理（v4.0.0 純桌面零常駐版）。

Functionality:
1. 實作 LiquidGlassApp：負責 config.json 讀寫遷移與 PyWebView 控制中心視窗生命週期。
2. 提供已開啟設定視窗喚回（防多開重複視窗）與管理員／一般權限獨立 WebView2 Profile。
3. 關閉設定視窗即乾淨退出（0 MB 背景常駐），不介入任何系統匣或 Windhawk 模組。
"""
from __future__ import annotations

import ctypes
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import traceback
from typing import Any

from liquid_glass import runtime as RT
from liquid_glass import specs as S


def _spawn(flag: str, extra_flags: int = 0) -> Any:
    try:
        if getattr(sys, "frozen", False):
            cmd = [sys.executable, flag]
        else:
            cmd = [sys.executable, os.path.join(RT.PROJECT_ROOT, "main.py"), flag]
        return subprocess.Popen(cmd, creationflags=extra_flags)
    except Exception:
        return None


def _log_exc(where: str) -> None:
    """於無主控台執行時期記錄未預期例外至暫存日誌，避免靜默失敗。"""
    try:
        path = os.path.join(tempfile.gettempdir(), "lgfw_app.log")
        with open(path, "a", encoding="utf-8") as handle:
            handle.write(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {where}\n{traceback.format_exc()}\n")
    except Exception:
        pass


def _focus_existing_settings_window() -> bool:
    """若控制中心視窗已開啟，將其還原並帶至前景，避免重複開啟多視窗（跨權限封鎖時退回新開）。"""
    if not RT.IS_WIN or RT.user32 is None:
        return False
    found: list[int] = []
    try:
        from ctypes import wintypes

        WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_int, wintypes.HWND, ctypes.c_void_p)
        RT.user32.IsWindowVisible.argtypes = [wintypes.HWND]
        RT.user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
        RT.user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
        RT.user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
        RT.user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
        RT.user32.SetForegroundWindow.argtypes = [wintypes.HWND]

        def _cb(hwnd: int, _lp: int) -> int:
            if not RT.user32.IsWindowVisible(hwnd):
                return 1
            length = RT.user32.GetWindowTextLengthW(hwnd)
            if length <= 0:
                return 1
            buf = ctypes.create_unicode_buffer(length + 1)
            RT.user32.GetWindowTextW(hwnd, buf, length + 1)
            if buf.value.startswith(RT.APP_TITLE):
                found.append(hwnd)
                return 0
            return 1

        RT.user32.EnumWindows(WNDENUMPROC(_cb), 0)
        if found:
            hwnd = found[0]
            if not RT.user32.PostMessageW(hwnd, 0, 0, 0):  # UIPI 阻擋跨權限操作
                return False
            RT.user32.ShowWindow(hwnd, 9)  # SW_RESTORE
            RT.user32.SetForegroundWindow(hwnd)
            return True
    except Exception:
        _log_exc("_focus_existing_settings_window")
    return False


def spawn_settings_ui() -> None:
    """啟動或喚起圖形設定視窗行程。"""
    if not _focus_existing_settings_window():
        _spawn("--settings")


def _webview_storage_path() -> str:
    """一般權限與提權模式分開使用獨立 WebView2 Profile 目錄。"""
    return (RT.PROFILE_DIR + "_admin") if RT.is_admin() else RT.PROFILE_DIR


def _ui_url_with_cache_bust(path: str | None = None) -> str:
    """為本地 UI 路徑加上內容雜湊查詢參數，避免 WebView2 固定埠快取讀到舊版 HTML。"""
    target = path or RT.UI_HTML_PATH
    token = S.VERSION
    try:
        with open(target, "rb") as handle:
            token = hashlib.sha256(handle.read()).hexdigest()[:12]
    except OSError:
        pass
    return f"{target}?v={token}"


class LiquidGlassApp:
    """管理設定持久化與 PyWebView 控制中心視窗生命週期。"""

    def __init__(self) -> None:
        self.config: dict[str, Any] = S.default_config()
        self.window: Any = None
        self.initial_scope: str = ""
        self._relaunching_admin: bool = False
        self.load_config()

    def get_lifecycle(self) -> dict[str, bool]:
        """取得正規化後的生命週期設定。"""
        return S.clamp_lifecycle(self.config.get("lifecycle"))

    @staticmethod
    def _read_raw_config() -> dict[str, Any] | None:
        try:
            with open(RT.CONFIG_PATH, "r", encoding="utf-8") as handle:
                raw = json.load(handle)
            return raw if isinstance(raw, dict) else None
        except Exception:
            return None

    def load_config(self) -> None:
        """載入設定檔並自動完成舊版格式平滑升級。"""
        raw = self._read_raw_config() if os.path.exists(RT.CONFIG_PATH) else None
        self.config = S.migrate_config(raw)
        if isinstance(raw, dict) and raw.get("version") != S.VERSION:
            self.save_config()

    def save_config(self) -> None:
        """原子寫入純桌面 v4.0.0 設定至 config.json。"""
        try:
            self.config["version"] = S.VERSION
            RT.atomic_write_json(RT.CONFIG_PATH, self.config)
        except Exception:
            pass

    def open_settings_window(self, initial_scope: str = "") -> None:
        """開啟 PyWebView 控制中心視窗並於背景預熱預覽圖。"""
        from liquid_glass.web_api import LiquidGlassApi
        import webview

        self.initial_scope = initial_scope if initial_scope in S.ACTIVE_SCOPES else ""
        api = LiquidGlassApi(self)
        threading.Thread(target=self._warm_previews, args=(api,), daemon=True).start()

        kw = dict(
            title=f"{RT.APP_TITLE} v{S.VERSION}（桌面獨立版）",
            url=_ui_url_with_cache_bust(),
            width=760,
            height=790,
            min_size=(640, 660),
            resizable=True,
            js_api=api,
            background_color="#050914",
        )
        try:
            self.window = webview.create_window(hidden=True, **kw)
        except TypeError:
            self.window = webview.create_window(**kw)
        shown = threading.Event()
        show_timer: list[threading.Timer | None] = [None]

        def show(*_args: Any) -> None:
            if not shown.is_set():
                shown.set()
                if show_timer[0] is not None:
                    try:
                        show_timer[0].cancel()
                    except Exception:
                        pass
                try:
                    self.window.show()
                except Exception:
                    pass

        try:
            self.window.events.loaded += show
        except Exception:
            pass
        show_timer[0] = threading.Timer(5.0, show)
        show_timer[0].daemon = True
        show_timer[0].start()

        start_kw = dict(gui="edgechromium", private_mode=False, storage_path=_webview_storage_path())
        try:
            try:
                webview.start(**start_kw)
            except TypeError:
                webview.start(gui="edgechromium")
        except Exception:
            _log_exc("open_settings_window")
        finally:
            self.handle_window_closed()
        # 確保 WebView2 / pythonnet 背景執行緒不會把已關閉的視窗卡在無頭殭屍行程狀態。
        if not os.environ.get("PYTEST_CURRENT_TEST"):
            os._exit(0)

    def handle_window_closed(self) -> None:
        """視窗關閉收尾：管理員提權重啟交接期間不動作；否則直接結束不留背景常駐。"""
        if self._relaunching_admin:
            return

    def _warm_previews(self, api: Any) -> None:
        """在背景提前熱載入 NumPy / PIL 並快取桌面預設預覽圖。"""
        try:
            dpr = 1.0
            if RT.IS_WIN and RT.user32 is not None:
                try:
                    dpr = max(1.0, RT.user32.GetDpiForSystem() / 96.0)
                except Exception:
                    pass
            api._render_preview("desktop", S.clamp_params("desktop", self.config["desktop"]), min(3.0, dpr))
        except Exception:
            pass
