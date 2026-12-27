"""liquid_glass/specs.py -- 純桌面液態玻璃風格規格、參數範圍、來源規範、生命週期與設定遷移。

Functionality:
1. 定義 desktop 光學參數規格與合法邊界（單一真值來源）。
2. 提供來源標籤（user / common）、副檔名支援（.lnk / .url）與母本／IconVault 命名規則。
3. 提供退出生命週期預設值與舊版 v1.x～v3.x 設定檔平滑遷移。
4. 純 Python 零重型依賴（刻意不匯入 PIL / NumPy / os），確保視窗啟動毫秒級讀取。
"""
from __future__ import annotations

from typing import Any

# 版本號與範圍狀態（v4.0.0 純桌面獨立核心）
VERSION = "4.0.0"

# 演算法或輸出格式變動時 +1，IconVault 的渲染快取會自動失效並重新生成。
RENDER_VERSION = 7

SCOPES: tuple[str, ...] = ("desktop",)
ACTIVE_SCOPES: tuple[str, ...] = ("desktop",)
LOCKED_SCOPES: tuple[str, ...] = ()
ICO_SIZES: tuple[int, ...] = (256, 128, 96, 64, 48, 40, 36, 32, 24, 16)


def is_scope_locked(scope: str) -> bool:
    """僅開放桌面範圍，未知範圍一律拒絕。"""
    return scope not in ACTIVE_SCOPES


# 來源標籤、副檔名與母本 / IconVault 路徑契約
SOURCE_USER = "user"        # 個人位置：%USERPROFILE%\Desktop
SOURCE_COMMON = "common"    # 公用位置：C:\Users\Public\Desktop
SOURCE_TAGS: tuple[str, ...] = (SOURCE_USER, SOURCE_COMMON)
SOURCE_LABELS: dict[str, str] = {SOURCE_USER: "個人", SOURCE_COMMON: "公用"}

# 修改該來源的捷徑通常需要管理員權限（公用桌面刪改會跳 UAC）。
SOURCE_NEEDS_ADMIN: dict[str, bool] = {SOURCE_USER: False, SOURCE_COMMON: True}

# 每個範圍要掃描哪些來源、接受哪些副檔名（全部小寫）。
SCOPE_SOURCES: dict[str, tuple[str, ...]] = {
    "desktop": (SOURCE_USER, SOURCE_COMMON),
}
SCOPE_EXTS: dict[str, tuple[str, ...]] = {
    "desktop": (".lnk", ".url"),
}

# .url（網際網路捷徑，INI 文字檔）
URL_SECTION = "InternetShortcut"
URL_ICON_KEYS: tuple[str, str] = ("IconFile", "IconIndex")
# 逐行讀寫時依序嘗試的編碼；寫回時必須沿用讀到的那一種，不可擅自轉碼。
URL_ENCODINGS: tuple[str, ...] = ("utf-8-sig", "utf-8", "cp950", "cp1252")

# Microsoft Store / MSIX 捷徑（TargetPath 與 IconLocation 皆空，只有 AUMID）
AUMID_SHELL_PREFIX = "shell:AppsFolder\\"


def aumid_shell_path(aumid: str) -> str:
    """將 AUMID 轉為 Shell 可解析路徑（shell:AppsFolder\\<AUMID>）。"""
    return AUMID_SHELL_PREFIX + str(aumid).strip()


def shortcut_ext(scope: str, filename: str) -> str | None:
    """檔名若屬於該範圍可處理的捷徑類型，回傳小寫副檔名（如 '.url'），否則回傳 None。"""
    exts = SCOPE_EXTS.get(scope, ())
    low = str(filename).lower()
    for ext in exts:
        if low.endswith(ext):
            return ext
    return None


def backup_parts(scope: str, source: str) -> tuple[str, ...]:
    """母本備份目錄（相對於 Original_Shortcuts_Backup）的路徑片段。"""
    if scope not in SCOPE_SOURCES:
        raise ValueError(f"unknown scope: {scope!r}")
    if source not in SOURCE_TAGS:
        raise ValueError(f"unknown source: {source!r}")
    return () if source == SOURCE_USER else ("PublicDesktop",)


def vault_tag(scope: str, source: str, ext: str) -> str:
    """ICO 檔名中介字串（置於安全名稱與風格後綴之間），避免跨來源或跨副檔名撞名。"""
    tag = ""
    if scope == "desktop" and source == SOURCE_COMMON:
        tag += "_pub"
    if str(ext).lower() == ".url":
        tag += "_url"
    return tag


# 程式退出生命週期契約（v4.0.0 純桌面版預設關閉視窗即退出，0 MB 背景常駐）
LIFECYCLE_DEFAULTS: dict[str, bool] = {
    "exit_when_window_closes": True,
}


def default_lifecycle() -> dict[str, bool]:
    """回傳一份新的生命週期預設設定。"""
    return dict(LIFECYCLE_DEFAULTS)


def clamp_lifecycle(raw: Any) -> dict[str, bool]:
    """正規化 lifecycle 設定，確保布林欄位安全合法。"""
    out = default_lifecycle()
    if not isinstance(raw, dict):
        return out
    for key in LIFECYCLE_DEFAULTS:
        val = raw.get(key, out[key])
        if isinstance(val, bool):
            out[key] = val
        elif isinstance(val, int) and val in (0, 1):
            out[key] = bool(val)
    return out


# 套用 / 還原結果統計欄位與桌面規格表
RESULT_FIELDS: tuple[str, ...] = (
    "applied",
    "unchanged",
    "no_backup",
    "denied",
    "failed",
    "no_icon",
    "backed_up",
    "restored",
    "untouched",
    "needs_admin",
)


def new_result(scope: str, total: int) -> dict[str, Any]:
    """建立單一區域批次作業統計結果字典。"""
    res: dict[str, Any] = {"scope": scope, "total": total}
    for key in RESULT_FIELDS:
        res[key] = 0
    return res


def _p(key: str, label: str, desc: str, lo: float, hi: float, step: float, default: float) -> dict[str, Any]:
    return {
        "key": key,
        "label": label,
        "desc": desc,
        "min": lo,
        "max": hi,
        "step": step,
        "default": default,
    }


def _optical_params() -> list[dict[str, Any]]:
    return [
        _p("opacity", "玻璃主體透光", "彩色與暗部轉清透玻璃的基礎不透明度倍率", 0.20, 1.80, 0.05, 1.00),
        _p("frost", "霜白高光濃度", "純白與亮面圖騰的半透明霜白飽和度（嚴格低於實心死白）", 0.20, 1.30, 0.05, 1.00),
        _p("glow", "邊緣折光反光", "原位內縮斜角（Rim）與色塊交界捕光（Seam）強度", 0.30, 1.80, 0.05, 1.00),
        _p("dark_protect", "深暗標誌保護", "全暗標誌的玻璃底層亮度補償（亮底黑字維持透空）", 0.50, 2.00, 0.05, 1.00),
    ]


SPECS: dict[str, dict[str, Any]] = {
    "desktop": {
        "id": "desktop",
        "label": "桌面",
        "icon": "🖥️",
        "style": "即時光學液態玻璃（桌面獨立核心）",
        "summary": "免外掛獨立運作；高透光清透本體＋銳利加厚外緣斜角（Rim）與內部接縫捕光（支援個人／公用捷徑、資源回收筒雙態與開機自動補刷）。",
        "framed": False,
        "actual_px": 48,
        "ico_suffix": "_framed_glass.ico",
        "params": _optical_params(),
    },
}

# 來源與副檔名只在 SCOPE_SOURCES / SCOPE_EXTS 定義一次，這裡同步進 SPECS 供前端取用。
for _sid in SCOPES:
    SPECS[_sid]["sources"] = list(SCOPE_SOURCES[_sid])
    SPECS[_sid]["exts"] = list(SCOPE_EXTS[_sid])
    SPECS[_sid]["locked"] = is_scope_locked(_sid)


def param_spec(scope: str, key: str) -> dict[str, Any] | None:
    """查詢指定區域與鍵值的滑桿規格；找不到時回傳 None。"""
    if scope not in SPECS:
        return None
    for param in SPECS[scope]["params"]:
        if param["key"] == key:
            return param
    return None


def default_params(scope: str = "desktop") -> dict[str, float]:
    """回傳指定區域的預設光學參數字典。"""
    return {p["key"]: p["default"] for p in SPECS[scope]["params"]}


def clamp_params(scope: str, params: Any) -> dict[str, float]:
    """依規格補齊缺漏、轉型並夾在合法範圍內；不合法的值一律退回預設。"""
    src = params if isinstance(params, dict) else {}
    out: dict[str, float] = {}
    for p in SPECS[scope]["params"]:
        try:
            val = float(src.get(p["key"], p["default"]))
            if val != val or val in (float("inf"), float("-inf")):
                raise ValueError
        except (TypeError, ValueError):
            val = float(p["default"])
        out[p["key"]] = round(min(p["max"], max(p["min"], val)), 3)
    return out


def default_config() -> dict[str, Any]:
    """回傳完整且合法的初始設定字典。"""
    return {
        "version": VERSION,
        "desktop": default_params("desktop"),
        "lifecycle": default_lifecycle(),
    }


def migrate_config(raw: Any) -> dict[str, Any]:
    """讀入任何版本（含 v1.x～v3.x）的 config.json，安全平滑升級為純桌面 v4.0.0 格式。"""
    cfg = default_config()
    if not isinstance(raw, dict):
        return cfg
    raw_desktop = raw.get("desktop")
    if isinstance(raw_desktop, dict):
        if any(k in raw_desktop for k in ("opacity", "frost", "dark_protect")):
            cfg["desktop"] = clamp_params("desktop", raw_desktop)
        else:
            cfg["desktop"] = default_params("desktop")
    elif any(k in raw for k in ("line_strength", "glow_amount", "film_opacity")):
        cfg["desktop"] = default_params("desktop")
    if "lifecycle" in raw:
        cfg["lifecycle"] = clamp_lifecycle(raw["lifecycle"])
    # 自 v3.x 及更舊版升級至 v4.0.0 純桌面版時，強制回歸「關閉視窗即退出、0 MB 常駐」
    raw_ver = str(raw.get("version", "") or "")
    if raw_ver and not raw_ver.startswith("4."):
        cfg["lifecycle"]["exit_when_window_closes"] = True
    return cfg

