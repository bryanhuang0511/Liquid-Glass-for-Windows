"""tests/test_specs.py -- 純桌面規格表、參數範圍、命名規則與舊版設定檔平滑遷移測試。"""
from __future__ import annotations

import pytest

from liquid_glass import specs as S


def test_desktop_only_specs_and_legacy_config_migration():
    assert S.VERSION == "4.0.0"
    assert S.SCOPES == ("desktop",)
    assert S.ACTIVE_SCOPES == ("desktop",)
    assert S.LOCKED_SCOPES == ()
    assert not S.is_scope_locked("desktop")
    for sc in ("taskbar", "startmenu", "tray", "bogus"):
        assert S.is_scope_locked(sc)

    # v3.0.1 -> v4.0.0 smooth migration keeps desktop optical params & drops legacy keys
    upgraded = S.migrate_config({
        "version": "3.0.1",
        "desktop": {"opacity": 1.25, "frost": 0.9, "glow": 1.1, "dark_protect": 1.0},
        "taskbar": {"opacity": 0.8},
        "tray_whitelist": "HWiNFO64.exe",
        "windhawk_dir": "C:\\Windhawk",
        "watcher": {"enabled": True, "debounce_sec": 5.0},
        "lifecycle": {"restore_live_on_exit": True, "exit_when_window_closes": False},
    })
    assert upgraded == {
        "version": "4.0.0",
        "desktop": {"opacity": 1.25, "frost": 0.9, "glow": 1.1, "dark_protect": 1.0},
        "lifecycle": {"exit_when_window_closes": True},
    }

    # v1.x flat config falls back cleanly to default optical params
    cfg = S.migrate_config({"line_strength": 1.9, "glow_amount": 0.35, "film_opacity": 0.88})
    assert cfg["desktop"] == S.default_params("desktop") == {
        "opacity": 1.0,
        "frost": 1.0,
        "glow": 1.0,
        "dark_protect": 1.0,
    }


def test_clamp_rejects_garbage():
    p = S.clamp_params("desktop", {"opacity": "abc", "frost": float("nan"), "glow": -5, "dark_protect": None, "x": 1})
    assert p == {"opacity": 1.0, "frost": 1.0, "glow": 0.3, "dark_protect": 1.0}
    assert S.migrate_config("not a dict") == S.default_config()
    assert S.clamp_lifecycle("junk") == {"exit_when_window_closes": True}
    assert S.clamp_lifecycle({"exit_when_window_closes": 0}) == {"exit_when_window_closes": False}


def test_specs_paths_tags_and_ext():
    assert S.backup_parts("desktop", "user") == ()
    assert S.backup_parts("desktop", "common") == ("PublicDesktop",)
    assert S.vault_tag("desktop", "user", ".lnk") == ""
    assert S.vault_tag("desktop", "common", ".lnk") == "_pub"
    assert S.vault_tag("desktop", "user", ".URL") == "_url"
    assert S.vault_tag("desktop", "common", ".url") == "_pub_url"
    assert S.shortcut_ext("desktop", "A.URL") == ".url"
    assert S.shortcut_ext("desktop", "a.LNK") == ".lnk"
    assert S.shortcut_ext("taskbar", "a.lnk") is None
    assert S.new_result("desktop", 3)["needs_admin"] == 0
    assert S.param_spec("desktop", "opacity")["default"] == 1.0
    assert S.param_spec("taskbar", "opacity") is None
    with pytest.raises(ValueError):
        S.backup_parts("desktop", "nobody")
    with pytest.raises(ValueError):
        S.backup_parts("taskbar", "user")
