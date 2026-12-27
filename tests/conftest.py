"""tests/conftest.py -- 測試共用 Fixtures（純桌面隔離沙盒目錄與假捷徑系統）。"""
from __future__ import annotations

import json
import os
import sys
import tempfile
from typing import Any

import pytest
from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from liquid_glass import renderer as R  # noqa: E402
from liquid_glass import runtime as RT  # noqa: E402
from liquid_glass import shortcut_manager as SM  # noqa: E402
from liquid_glass import specs as S  # noqa: E402
from liquid_glass import tray_controller as TC  # noqa: E402
from liquid_glass import web_api as WA  # noqa: E402
import main as APP_MAIN  # noqa: E402


def solid_disc() -> Image.Image:
    """建立 256x256 飽和藍色實心圓測試圖示。"""
    im = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
    ImageDraw.Draw(im).ellipse([8, 8, 247, 247], fill=(66, 133, 244, 255))
    return im


def white_disc() -> Image.Image:
    """建立 256x256 純白實心圓測試圖示。"""
    im = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
    ImageDraw.Draw(im).ellipse([8, 8, 247, 247], fill=(255, 255, 255, 255))
    return im


def populate(e: Any) -> None:
    """於模擬個人桌面建立標準測試捷徑樣本。"""
    desk = os.path.join(e.home, "Desktop")
    e.mk(os.path.join(desk, "Chrome.lnk"))
    e.mk(os.path.join(desk, "Notes.lnk"))
    e.mk(os.path.join(desk, RT.SELF_SHORTCUT_NAME))


@pytest.fixture()
def env(tmp_path: Any, monkeypatch: pytest.MonkeyPatch) -> Any:
    """提供完全隔離於真實磁碟的純桌面端到端測試沙盒。"""
    base = tmp_path / "app"
    home = tmp_path / "home"
    pdata = tmp_path / "ProgramData"
    temp_dir = tmp_path / "temp"
    for directory in (base, home / "Desktop", pdata, temp_dir):
        directory.mkdir(parents=True, exist_ok=True)

    monkeypatch.setenv("LGFW_BASE_DIR", str(base))
    monkeypatch.setenv("LGIC_BASE_DIR", str(base))
    monkeypatch.setenv("TEMP", str(temp_dir))
    monkeypatch.setenv("TMP", str(temp_dir))
    monkeypatch.setattr(tempfile, "tempdir", str(temp_dir))
    monkeypatch.setenv("USERPROFILE", str(home))
    monkeypatch.setenv("ProgramData", str(pdata))

    monkeypatch.setattr(RT, "BASE_DIR", str(base))
    monkeypatch.setattr(RT, "ICON_VAULT_DIR", str(base / "IconVault"))
    monkeypatch.setattr(RT, "BACKUP_DIR", str(base / "Original_Shortcuts_Backup"))
    monkeypatch.setattr(RT, "SYSTEM_ICONS_BACKUP_PATH", str(base / "Original_Shortcuts_Backup" / "system_icons_backup.json"))
    monkeypatch.setattr(RT, "CONFIG_PATH", str(base / "config.json"))
    monkeypatch.setattr(RT, "CACHE_PATH", str(base / "IconVault" / "_render_cache.json"))
    monkeypatch.setattr(RT, "ADMIN_RESULT_PATH", str(base / "admin_last_result.json"))
    monkeypatch.setattr(RT, "PROFILE_DIR", str(base / ".webview_profile"))
    monkeypatch.setattr(RT, "is_admin", lambda: False)
    monkeypatch.setattr(RT, "relaunch_as_admin", lambda *_a, **_kw: False)

    RT._PENDING_SHELL_PATHS.clear()
    SM.PROGRESS.update({"active": False, "scope": "", "phase": "", "done": 0, "total": 0})
    RT.ensure_dirs()

    calls = {"render": 0, "write": 0, "extract": 0, "notify": 0}
    real_render = R.render_ico

    def fake_render(scope: str, img: Any, params: dict[str, Any], path: str) -> None:
        calls["render"] += 1
        real_render(scope, img, params, path)

    def fake_read(path: str) -> SM.ShortcutInfo:
        try:
            with open(path, encoding="utf-8") as handle:
                data = json.load(handle)
        except Exception:
            return SM._EMPTY_INFO
        return SM.ShortcutInfo(data.get("target", ""), "", data.get("icon", ""), 0, True)

    def fake_write(path: str, ico: str) -> str:
        calls["write"] += 1
        if str(pdata) in path:
            return "denied"
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
        data["icon"] = ico
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(data, handle)
        return "ok"

    def fake_extract(path: str, info: Any = None) -> Image.Image:
        calls["extract"] += 1
        return R.sample_icons()[len(os.path.basename(path)) % 3]

    def fake_notify() -> None:
        calls["notify"] += 1

    monkeypatch.setattr(R, "render_ico", fake_render)
    monkeypatch.setattr(SM, "read_shortcut", fake_read)
    monkeypatch.setattr(SM, "write_shortcut_icon", fake_write)
    monkeypatch.setattr(SM, "read_recycle_bin_icons", lambda: None)
    real_extract = SM.extract_icon_256
    monkeypatch.setattr(SM, "extract_icon_256", fake_extract)

    pub = pdata / "PublicRoot" / "Desktop"
    pub.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(RT, "desktop_dir", lambda: str(home / "Desktop"))
    monkeypatch.setattr(RT, "public_desktop_dir", lambda: str(pub))
    monkeypatch.setattr(RT, "notify_shell", fake_notify)

    def mk(path: str, target: str = "C:/app.exe", icon: str = "") -> str:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            json.dump({"target": target, "icon": icon}, handle)
        return path

    def mk_url(
        path: str,
        icon: str | None = None,
        idx: int = 0,
        enc: str = "utf-8",
        nl: str = "\r\n",
        url: str = "steam://rungameid/1",
    ) -> str:
        lines = [
            "[{000214A0-0000-0000-C000-000000000046}]",
            "Prop3=19,0",
            "[InternetShortcut]",
            "IDList=",
            "URL=" + url,
            "; 註解 遊戲",
        ]
        if icon is not None:
            lines += ["IconFile=" + icon, "IconIndex=" + str(idx)]
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as handle:
            handle.write((nl.join(lines) + nl).encode(enc))
        return path

    class Sandbox:
        pass

    box = Sandbox()
    box.RT = RT
    box.SM = SM
    box.TC = TC
    box.WA = WA
    box.S = S
    box.R = R
    box.main = APP_MAIN
    box.calls = calls
    box.mk = mk
    box.mk_url = mk_url
    box.real_extract = real_extract
    box.pub = str(pub)
    box.home = str(home)
    box.pdata = str(pdata)
    box.base = str(base)
    box.temp_dir = str(temp_dir)
    return box
