"""main.py -- Liquid Glass for Windows 純桌面獨立版主入口與 CLI 調度器。

Functionality:
1. 支援圖形設定介面啟動（--settings / 無參數預設），關閉視窗即退出不常駐。
2. 支援無介面批次指令模式：--apply / --restore [desktop|all]（相容舊參數 --autostart 單次補刷後退出）。
3. 支援系統管理員權限重試模式：--apply-admin / --restore-admin [desktop|all]。
4. 支援開機登入靜默補刷排程安裝與移除：--install-logon-task [delay] / --uninstall-logon-task。
"""
from __future__ import annotations

import json
import os
import sys
import time
from typing import Sequence

from liquid_glass import runtime as RT
from liquid_glass import shortcut_manager as SM
from liquid_glass import specs as S
from liquid_glass import tray_controller as TC


def _parse_target(argv: Sequence[str], flag: str) -> tuple[str, list[str]]:
    idx = list(argv).index(flag)
    target = argv[idx + 1] if idx + 1 < len(argv) and not str(argv[idx + 1]).startswith("--") else "desktop"
    scopes = list(S.ACTIVE_SCOPES) if target in ("all", "desktop") else [target]
    return target, scopes


def _validate_scopes(scopes: list[str]) -> int | None:
    if any(sc not in S.ACTIVE_SCOPES for sc in scopes):
        print("scope must be one of: desktop")
        return 2
    return None


def _cli(app: TC.LiquidGlassApp, argv: Sequence[str]) -> int:
    """無介面批次套用或還原桌面圖示。"""
    kind = "apply" if "--apply" in argv else "restore"
    flag = "--apply" if kind == "apply" else "--restore"
    target, scopes = _parse_target(argv, flag)
    err = _validate_scopes(scopes)
    if err is not None:
        return err
    res = SM.run_batch(kind, scopes, app.config)
    msg = SM.summarize(res, kind)
    print(msg)
    return 0


def _cli_admin(app: TC.LiquidGlassApp, argv: Sequence[str]) -> int:
    """提權批次執行公用桌面項目並回寫 admin_last_result.json。"""
    kind = "apply" if "--apply-admin" in argv else "restore"
    flag = "--apply-admin" if kind == "apply" else "--restore-admin"
    target, scopes = _parse_target(argv, flag)
    err = _validate_scopes(scopes)
    if err is not None:
        return err
    if not RT.is_admin():
        ok = RT.relaunch_as_admin([flag, target])
        print("已送出提權請求" if ok else "未取得管理員權限（UAC 被取消或無法提權）")
        return 0 if ok else 1
    sources = tuple(src for src, need in S.SOURCE_NEEDS_ADMIN.items() if need)
    res = SM.run_batch(kind, scopes, app.config, sources=sources)
    msg = SM.summarize(res, kind)
    print(msg)
    try:
        RT.atomic_write_json(
            RT.ADMIN_RESULT_PATH,
            {"kind": kind, "scopes": scopes, "message": msg, "results": res, "time": time.time()},
        )
    except Exception:
        pass
    return 0


def _cli_logon_task(argv: Sequence[str]) -> int:
    """安裝或移除開機登入最高權限靜默補刷排程並回寫 admin_last_result.json。"""
    installing = "--install-logon-task" in argv
    flag = "--install-logon-task" if installing else "--uninstall-logon-task"
    delay = RT.LOGON_TASK_DELAY_DEFAULT
    if installing:
        idx = list(argv).index(flag)
        if idx + 1 < len(argv) and not str(argv[idx + 1]).startswith("--"):
            delay = RT.clamp_logon_delay(argv[idx + 1])
    if not RT.is_admin():
        relaunch_args = [flag, str(delay)] if installing else [flag]
        ok = RT.relaunch_as_admin(relaunch_args)
        print("已送出提權請求" if ok else "未取得管理員權限（UAC 被取消或無法提權）")
        return 0 if ok else 1
    res = RT.install_logon_task(delay_sec=delay) if installing else RT.uninstall_logon_task()
    print(res.get("message", ""))
    try:
        RT.atomic_write_json(
            RT.ADMIN_RESULT_PATH,
            {
                "kind": "install_logon_task" if installing else "uninstall_logon_task",
                "ok": bool(res.get("ok")),
                "message": res.get("message", ""),
                "logon_task": res.get("logon_task", RT.get_logon_task_status()),
                "time": time.time(),
            },
        )
    except Exception:
        pass
    return 0 if res.get("ok") else 1


def _parse_startup_scope(argv: Sequence[str] | None) -> str:
    """解析啟動參數中的 --scope / --scope= 以決定 UI 預設停駐分頁。"""
    for i, arg in enumerate(argv or ()):
        if arg == "--scope" and argv is not None and i + 1 < len(argv):
            val = str(argv[i + 1]).strip().lower()
            if val in S.ACTIVE_SCOPES:
                return val
        elif isinstance(arg, str) and arg.startswith("--scope="):
            val = arg.split("=", 1)[1].strip().lower()
            if val in S.ACTIVE_SCOPES:
                return val
    return ""


def _run_self_check() -> int:
    """無副作用自我診斷：確認打包執行檔內嵌核心套件與必要靜態資源皆完整可用。"""
    import numpy  # noqa: F401
    import webview  # noqa: F401
    from PIL import Image  # noqa: F401
    from liquid_glass import renderer as _R  # noqa: F401

    report = {
        "version": S.VERSION,
        "mode": "desktop-standalone",
        "ui_html": os.path.exists(RT.UI_HTML_PATH),
        "app_ico": os.path.exists(RT.resolve_app_icon_path()),
        "app_png": os.path.exists(RT.resolve_app_png_path()),
    }
    print(json.dumps(report, ensure_ascii=False))
    return 0 if all(report.values()) else 1


def main(argv: Sequence[str] | None = None) -> int:
    """應用程式主入口函式。"""
    args = list(sys.argv[1:] if argv is None else argv)
    if "--version" in args:
        print(S.VERSION)
        return 0
    if "--check" in args:
        return _run_self_check()
    RT.ensure_dirs()
    if "--install-logon-task" in args or "--uninstall-logon-task" in args:
        return _cli_logon_task(args)
    app = TC.LiquidGlassApp()
    if "--apply-admin" in args or "--restore-admin" in args:
        return _cli_admin(app, args)
    if "--apply" in args or "--restore" in args:
        return _cli(app, args)
    if "--autostart" in args:
        # 相容舊自啟呼叫：靜默補刷桌面一次後立即退出，不再常駐背景
        return _cli(app, ["--apply", "desktop"])
    app.open_settings_window(initial_scope=_parse_startup_scope(args))
    return 0


if __name__ == "__main__":
    sys.exit(main())

