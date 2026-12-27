"""tests/test_lifecycle_api.py -- v4.0.0 純桌面獨立核心、登入排程 XML/CLI、UI API 與生命週期測試。"""
from __future__ import annotations

import json
import os
import threading

from conftest import populate
from liquid_glass import runtime as RT
from liquid_glass import shortcut_manager as SM
from liquid_glass import specs as S
from liquid_glass import tray_controller as TC
from liquid_glass import web_api as WA


def test_desktop_only_active_and_unsupported_scopes_rejected(env):
    populate(env)
    d_lnk = os.path.join(env.home, "Desktop", "Chrome.lnk")

    assert S.SCOPES == ("desktop",)
    assert S.ACTIVE_SCOPES == ("desktop",)
    assert SM.effective_active_scopes() == ["desktop"]
    assert not S.is_scope_locked("desktop")
    for sc in ("taskbar", "startmenu", "tray", "bogus"):
        assert S.is_scope_locked(sc)

    res = SM.run_batch("apply", ["desktop", "taskbar"], S.default_config())
    r_map = {r["scope"]: r for r in res}
    assert r_map["desktop"]["applied"] == 2
    assert r_map["taskbar"].get("locked") is True
    assert json.load(open(d_lnk))["icon"].endswith("_framed_glass.ico")

    res_r = SM.run_batch("restore", ["desktop"], S.default_config())
    assert res_r[0]["restored"] == 2


def test_api_desktop_state_preview_and_apply_restore(env, monkeypatch):
    populate(env)
    monkeypatch.setattr(RT, "get_logon_task_status", lambda: {
        "installed": True,
        "task_name": RT.LOGON_TASK_NAME,
        "delay_sec": 15,
        "command": "C:\\Tools\\LiquidGlassForWindows.exe",
        "arguments": "--apply desktop",
        "run_level": "HighestAvailable",
        "enabled": True,
    })
    app = TC.LiquidGlassApp()
    api = WA.LiquidGlassApi(app)
    st = api.get_state()
    assert st["version"] == S.VERSION
    assert st["mode"] == "desktop-standalone"
    assert st["scopes"] == ["desktop"]
    assert st["active_scopes"] == ["desktop"]
    assert st["default_scope"] == "desktop"
    assert st["lifecycle"] == {"exit_when_window_closes": True}
    assert st["logon_task"]["installed"] is True
    assert st["logon_task"]["delay_sec"] == 15

    assert api.apply_scope("taskbar", S.default_params("desktop"))["ok"] is False
    assert api.restore_scope("tray")["ok"] is False
    assert api.open_folder("windhawk") is False

    r_apply = api.apply_all({"desktop": S.default_params("desktop")})
    assert r_apply["ok"] is True and r_apply["results"][0]["applied"] == 2
    r_restore = api.restore_all()
    assert r_restore["ok"] is True and r_restore["results"][0]["restored"] == 2

    pv = api.preview("desktop", S.default_params("desktop"), 1.5, 7)
    assert pv["seq"] == 7 and pv["scope"] == "desktop" and len(pv["big"]) == 4 and len(pv["actual"]) == 4
    assert all(u.startswith("data:image/png;base64,") for u in pv["big"] + pv["actual"])
    assert api.preview("taskbar", S.default_params("desktop"), 1.0, 8)["error"] == "bad scope"


def test_cli_defaults_to_desktop_only_and_autostart_exits_after_apply(env, capsys):
    populate(env)
    M = env.main
    assert M._parse_target(["--apply"], "--apply") == ("desktop", ["desktop"])
    assert M._parse_target(["--apply", "all"], "--apply") == ("all", ["desktop"])
    assert M._parse_target(["--restore"], "--restore") == ("desktop", ["desktop"])
    assert M.main(["--apply", "bogus"]) == 2
    assert M.main(["--apply", "taskbar"]) == 2
    assert M.main(["--restore", "startmenu"]) == 2

    assert M.main(["--apply"]) == 0
    assert "桌面：更新 2" in capsys.readouterr().out

    # Legacy --autostart flag runs one-shot desktop check and exits cleanly
    assert M.main(["--autostart"]) == 0
    assert "未變更略過 2" in capsys.readouterr().out

    assert M.main(["--restore"]) == 0
    assert "桌面：還原 2" in capsys.readouterr().out


def test_logon_task_xml_roundtrip_and_cli_api(env, monkeypatch):
    xml15 = RT.build_logon_task_xml(
        r"C:\Apps\視覺動態效果\LiquidGlassForWindows.exe",
        r"C:\Apps\視覺動態效果",
        delay_sec=15,
        user_id="PC\\tester",
    )
    parsed = RT.parse_logon_task_xml(xml15)
    assert parsed["installed"] is True
    assert parsed["delay_sec"] == 15
    assert parsed["arguments"] == "--apply desktop"
    assert parsed["run_level"] == "HighestAvailable"
    assert parsed["command"].endswith("LiquidGlassForWindows.exe")
    assert parsed["enabled"] is True

    xml0 = RT.build_logon_task_xml("C:\\a.exe", "C:\\", delay_sec=0, user_id="PC\\u")
    assert "<Delay>" not in xml0
    assert RT.parse_logon_task_xml(xml0)["delay_sec"] == 0
    assert RT.parse_logon_task_xml("not xml")["installed"] is False

    uac_calls = []
    monkeypatch.setattr(RT, "is_admin", lambda: False)
    monkeypatch.setattr(RT, "relaunch_as_admin", lambda args, show=0: uac_calls.append(args) or True)
    api = WA.LiquidGlassApi(TC.LiquidGlassApp())
    r_en = api.set_logon_task(True, 30)
    assert r_en["ok"] is True and r_en["elevating"] is True
    assert uac_calls[-1] == ["--install-logon-task", "30"]

    r_dis = api.set_logon_task(False)
    assert r_dis["ok"] is True and r_dis["elevating"] is True
    assert uac_calls[-1] == ["--uninstall-logon-task"]

    monkeypatch.setattr(RT, "is_admin", lambda: True)
    monkeypatch.setattr(
        RT,
        "install_logon_task",
        lambda delay_sec=15: {"ok": True, "installed": True, "logon_task": {"installed": True, "delay_sec": delay_sec}, "message": "ok-in"},
    )
    monkeypatch.setattr(
        RT,
        "uninstall_logon_task",
        lambda: {"ok": True, "installed": False, "logon_task": {"installed": False, "delay_sec": 15}, "message": "ok-out"},
    )
    assert env.main.main(["--install-logon-task", "20"]) == 0
    ar1 = api.get_admin_result()
    assert ar1["kind"] == "install_logon_task" and ar1["ok"] is True and ar1["logon_task"]["delay_sec"] == 20
    assert env.main.main(["--uninstall-logon-task"]) == 0
    ar2 = api.get_admin_result()
    assert ar2["kind"] == "uninstall_logon_task" and ar2["logon_task"]["installed"] is False


def test_api_apply_scope_exposes_top_level_needs_admin_and_admin_result(env, monkeypatch):
    env.mk(os.path.join(env.home, "Desktop", "Mine.lnk"))
    env.mk(os.path.join(env.pub, "Steam.lnk"))
    real_write = SM.write_any_shortcut

    def deny_pub(path, ico):
        if str(env.pdata) in path:
            return "denied"
        return real_write(path, ico)

    monkeypatch.setattr(SM, "write_any_shortcut", deny_pub)
    api = WA.LiquidGlassApi(TC.LiquidGlassApp())
    out = api.apply_scope("desktop", S.default_params("desktop"))
    assert out["ok"] is True and out["kind"] == "apply" and out["needs_admin"] == 1
    assert api.get_admin_result() == {}
    RT.atomic_write_json(RT.ADMIN_RESULT_PATH, {"kind": "apply", "message": "done", "time": 123.0})
    assert api.get_admin_result()["message"] == "done"


def test_parse_startup_scope_and_webview_storage_path(env, monkeypatch):
    M = env.main
    assert M._parse_startup_scope(["--settings", "--scope", "desktop"]) == "desktop"
    assert M._parse_startup_scope(["--settings", "--scope=taskbar"]) == ""
    assert M._parse_startup_scope(["--settings", "--scope", "bogus"]) == ""
    assert M._parse_startup_scope([]) == ""

    monkeypatch.setattr(RT, "PROFILE_DIR", "C:\\tmp\\.webview_profile")
    monkeypatch.setattr(RT, "is_admin", lambda: False)
    assert TC._webview_storage_path() == "C:\\tmp\\.webview_profile"
    monkeypatch.setattr(RT, "is_admin", lambda: True)
    assert TC._webview_storage_path() == "C:\\tmp\\.webview_profile_admin"


def test_ui_url_with_cache_bust_tracks_content_and_resolves_relative(tmp_path):
    from urllib.parse import urljoin

    sample = tmp_path / "index.html"
    sample.write_text("<html><title>v1</title></html>", encoding="utf-8")
    url1 = TC._ui_url_with_cache_bust(str(sample))
    assert url1.startswith(f"{sample}?v=")
    tok1 = url1.split("?v=", 1)[1]
    assert len(tok1) == 12
    assert urljoin("http://127.0.0.1:42001/", os.path.relpath(url1, os.path.dirname(url1))) == f"http://127.0.0.1:42001/index.html?v={tok1}"

    sample.write_text("<html><title>v2</title></html>", encoding="utf-8")
    url2 = TC._ui_url_with_cache_bust(str(sample))
    assert url2 != url1
    assert len(url2.split("?v=", 1)[1]) == 12


def test_api_relaunch_admin_and_focus(env, monkeypatch):
    calls = []

    class DummyWin:
        def __init__(self):
            self.evt = threading.Event()

        def destroy(self):
            self.evt.set()

    app = TC.LiquidGlassApp()
    app.window = DummyWin()
    api = WA.LiquidGlassApi(app)

    monkeypatch.setattr(RT, "is_admin", lambda: True)
    monkeypatch.setattr(RT, "relaunch_as_admin", lambda args, show=0: calls.append((args, show)) or True)
    r_adm = api.relaunch_admin("desktop")
    assert r_adm["ok"] is False and r_adm["already_admin"] is True and calls == []

    monkeypatch.setattr(RT, "is_admin", lambda: False)
    monkeypatch.setattr(RT, "relaunch_as_admin", lambda args, show=0: calls.append((args, show)) or False)
    r_cancel = api.relaunch_admin("desktop")
    assert r_cancel["ok"] is False and not app.window.evt.is_set()
    assert calls == [(["--settings", "--scope", "desktop"], 1)]

    calls.clear()
    monkeypatch.setattr(RT, "relaunch_as_admin", lambda args, show=0: calls.append((args, show)) or True)
    assert api.relaunch_admin("bogus")["scope"] == "desktop"
    assert calls[-1] == (["--settings", "--scope", "desktop"], 1)
    assert app.window.evt.wait(1.5)


def test_ui_html_is_desktop_standalone_without_windhawk_card(env):
    with open(RT.UI_HTML_PATH, "r", encoding="utf-8") as handle:
        html = handle.read()
    for token in (
        "adminPill",
        "adminBanner",
        "btnRelaunchAdmin",
        "btnTheme",
        "data-theme",
        "chkLogonTask",
        "selDelay",
        "set_logon_task",
        "btnApply",
        "btnRestore",
        "btnAdminRetry",
    ):
        assert token in html
    assert "btnOpenWindhawkDir" not in html
    assert "liquid_glass_icons.wh.cpp" not in html


def test_cli_version_and_self_check(env, capsys):
    M = env.main
    assert M.main(["--version"]) == 0
    assert capsys.readouterr().out.strip() == S.VERSION
    assert M.main(["--check"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["version"] == S.VERSION
    assert report["mode"] == "desktop-standalone"
    assert all(report[k] is True for k in ("ui_html", "app_ico", "app_png"))
    assert "windhawk_unified_cpp" not in report
