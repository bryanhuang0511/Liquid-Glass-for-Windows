"""liquid_glass/web_api.py -- PyWebView 前端與 Python 後端橋接介面（v4.0.0 純桌面獨立版）。

Functionality:
1. 曝露公開 API 方法給前端 control UI（狀態讀取、即時預覽圖產出、參數儲存、桌面套用／還原）。
2. 提供管理員提權重啟（非強制橫幅）與公用桌面提權重試。
3. 提供開機登入靜默補刷排程與本工具桌面捷徑開關。
"""
from __future__ import annotations

import base64
import io
import json
import os
import threading
from typing import Any

from liquid_glass import runtime as RT
from liquid_glass import shortcut_manager as SM
from liquid_glass import specs as S


class LiquidGlassApi:
    """PyWebView JS-Python 橋接 API。內部狀態一律以底線開頭以免被 PyWebView 遞迴掃描。"""

    def __init__(self, app: Any) -> None:
        self._app = app
        self._pcache: dict[tuple[str, str, float], dict[str, Any]] = {}
        self._plock = threading.Lock()

    def get_state(self) -> dict[str, Any]:
        """回傳前端啟動所需完整狀態（v4.0.0 純桌面模式）。"""
        lc = self._app.get_lifecycle()
        return {
            "version": S.VERSION,
            "mode": "desktop-standalone",
            "scopes": list(S.SCOPES),
            "active_scopes": list(S.ACTIVE_SCOPES),
            "default_scope": "desktop",
            "specs": S.SPECS,
            "config": {"desktop": self._app.config["desktop"]},
            "logon_task": RT.get_logon_task_status(),
            "shortcut": RT.desktop_shortcut_exists(),
            "lifecycle": lc,
            "backup_count": SM.count_backups(),
            "is_admin": RT.is_admin(),
        }

    def preview(self, scope: str, params: dict[str, Any], dpr: float = 1.0, seq: int = 0) -> dict[str, Any]:
        """計算指定區域與滑桿參數之預覽 PNG Data URI，附帶序號以丟棄過期回應。"""
        if scope not in S.ACTIVE_SCOPES:
            return {"seq": seq, "error": "bad scope"}
        clamped = S.clamp_params(scope, params)
        try:
            scale = min(3.0, max(1.0, float(dpr)))
        except (TypeError, ValueError):
            scale = 1.0
        return dict(self._render_preview(scope, clamped, scale), seq=seq)

    def _render_preview(self, scope: str, params: dict[str, float], dpr: float) -> dict[str, Any]:
        from liquid_glass import renderer as R

        ck = (scope, json.dumps(params, sort_keys=True), round(dpr, 2))
        with self._plock:
            hit = self._pcache.get(ck)
        if hit:
            return hit

        big_css, act_css = 96, S.SPECS[scope]["actual_px"]

        def _enc(im: Any) -> str:
            buf = io.BytesIO()
            im.save(buf, format="PNG", compress_level=1)
            return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")

        samples = R.sample_icons()
        out = {
            "scope": scope,
            "big_css": big_css,
            "actual_css": act_css,
            "big": [_enc(R.render_preview(scope, im, params, int(round(big_css * dpr)))) for im in samples],
            "actual": [_enc(R.render_preview(scope, im, params, int(round(act_css * dpr)))) for im in samples],
        }
        with self._plock:
            if len(self._pcache) > 24:
                self._pcache.clear()
            self._pcache[ck] = out
        return out

    def save_params(self, scope: str, params: dict[str, Any]) -> bool:
        """儲存桌面光學參數。"""
        if scope in S.ACTIVE_SCOPES:
            self._app.config[scope] = S.clamp_params(scope, params)
            self._app.save_config()
        return True

    def _batch_response(self, kind: str, res: list[dict[str, Any]] | None) -> dict[str, Any]:
        ok = res is not None and not any(r.get("failed") for r in res)
        needs_admin = sum(r.get("needs_admin", 0) for r in (res or []))
        return {
            "ok": ok,
            "kind": kind,
            "needs_admin": needs_admin,
            "results": res,
            "backup_count": SM.count_backups(),
            "message": SM.summarize(res, kind),
        }

    def apply_scope(self, scope: str, params: dict[str, Any]) -> dict[str, Any]:
        """套用桌面 Liquid Glass。"""
        if scope not in S.ACTIVE_SCOPES:
            return {"ok": False, "message": "未知或未支援的區域"}
        self.save_params(scope, params)
        return self._batch_response("apply", SM.run_batch("apply", [scope], self._app.config))

    def restore_scope(self, scope: str) -> dict[str, Any]:
        """還原桌面原生圖示。"""
        if scope not in S.ACTIVE_SCOPES:
            return {"ok": False, "message": "未知或未支援的區域"}
        return self._batch_response("restore", SM.run_batch("restore", [scope], self._app.config))

    def apply_all(self, all_params: dict[str, Any]) -> dict[str, Any]:
        """套用桌面（個人桌面＋公用桌面＋資源回收筒）。"""
        if isinstance(all_params, dict):
            raw = all_params.get("desktop", all_params)
            if isinstance(raw, dict):
                self._app.config["desktop"] = S.clamp_params("desktop", raw)
                self._app.save_config()
        return self._batch_response("apply", SM.run_batch("apply", ["desktop"], self._app.config))

    def restore_all(self) -> dict[str, Any]:
        """還原桌面全部原生圖示（個人桌面＋公用桌面＋資源回收筒）。"""
        return self._batch_response("restore", SM.run_batch("restore", ["desktop"], self._app.config))

    def get_progress(self) -> dict[str, Any]:
        """回傳桌面批次套用／還原的即時進度字典。"""
        return dict(SM.PROGRESS)

    def get_admin_result(self) -> dict[str, Any]:
        """讀取前次提權無主控台批次作業結果 JSON。"""
        try:
            if os.path.exists(RT.ADMIN_RESULT_PATH):
                with open(RT.ADMIN_RESULT_PATH, "r", encoding="utf-8") as handle:
                    return json.load(handle)
        except Exception:
            pass
        return {}

    def get_startup_scope(self) -> str:
        """取得啟動視窗指定之初始切換分頁。"""
        sc = getattr(self._app, "initial_scope", "")
        return sc if sc in S.ACTIVE_SCOPES else ""

    def relaunch_admin(self, scope: str = "desktop") -> dict[str, Any]:
        """非強制由使用者主動點擊以系統管理員身分重新開啟設定視窗。"""
        if RT.is_admin():
            return {"ok": False, "already_admin": True, "message": "目前已是系統管理員身分"}
        sc = scope if scope in S.ACTIVE_SCOPES else "desktop"
        self._app._relaunching_admin = True
        if not RT.relaunch_as_admin(["--settings", "--scope", sc], show=1):
            self._app._relaunching_admin = False
            return {"ok": False, "message": "未取得系統管理員權限（UAC 已取消或無法提權）"}
        win = getattr(self._app, "window", None)
        if win is not None:

            def _close_old() -> None:
                try:
                    win.destroy()
                except Exception:
                    pass

            timer = threading.Timer(0.25, _close_old)
            timer.daemon = True
            timer.start()
        return {"ok": True, "scope": sc, "message": "已啟動系統管理員視窗，正在重啟…"}

    def apply_admin(self, scope: str = "desktop") -> dict[str, Any]:
        """針對公用桌面權限不足項目以系統管理員權限重試套用。"""
        return self._admin("--apply-admin", scope)

    def restore_admin(self, scope: str = "desktop") -> dict[str, Any]:
        """針對公用桌面權限不足項目以系統管理員權限重試還原。"""
        return self._admin("--restore-admin", scope)

    def get_logon_task_status(self) -> dict[str, Any]:
        """查詢 Windows 工作排程器開機登入靜默補刷任務狀態。"""
        return RT.get_logon_task_status()

    def set_logon_task(self, enabled: Any, delay_sec: Any = RT.LOGON_TASK_DELAY_DEFAULT) -> dict[str, Any]:
        """啟用或移除開機登入最高權限靜默補刷排程（非管理員時自動觸發 UAC 執行）。"""
        want = bool(enabled)
        delay = RT.clamp_logon_delay(delay_sec)
        if RT.is_admin():
            return RT.install_logon_task(delay_sec=delay) if want else RT.uninstall_logon_task()
        args = ["--install-logon-task", str(delay)] if want else ["--uninstall-logon-task"]
        ok = RT.relaunch_as_admin(args)
        return {
            "ok": ok,
            "elevating": ok,
            "logon_task": RT.get_logon_task_status(),
            "message": (
                "已送出管理員授權，請於 UAC 視窗按「是」完成排程設定…"
                if ok
                else "未取得系統管理員權限（UAC 已取消）"
            ),
        }

    @staticmethod
    def _admin(flag: str, scope: str) -> dict[str, Any]:
        if scope != "all" and scope not in S.ACTIVE_SCOPES:
            return {"ok": False, "message": "未知或未支援的區域"}
        if RT.is_admin():
            return {"ok": False, "message": "目前已是系統管理員身分，請直接套用"}
        ok = RT.relaunch_as_admin([flag, scope])
        return {"ok": ok, "message": "已送出提權請求，請在 UAC 視窗按「是」" if ok else "未取得管理員權限（UAC 被取消或無法提權）"}

    def set_shortcut(self, val: Any) -> bool:
        """建立或移除桌面捷徑。"""
        return RT.create_desktop_shortcut() if val else RT.remove_desktop_shortcut()

    def open_folder(self, which: str) -> bool:
        """在檔案總管開啟 IconVault 或 Original_Shortcuts_Backup 資料夾。"""
        path = {
            "vault": RT.ICON_VAULT_DIR,
            "backup": RT.BACKUP_DIR,
        }.get(which)
        try:
            if path and RT.IS_WIN and os.path.exists(path):
                os.startfile(path)
                return True
        except Exception:
            pass
        return False

