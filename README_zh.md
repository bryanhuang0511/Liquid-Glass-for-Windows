# Liquid Glass for Windows

[English](README.md) | [中文 (繁體)](README_zh.md)

Windows 11 純桌面液態玻璃圖示工具（`v4.0.0`）。可獨立為個人與公用桌面捷徑及資源回收筒生成多解析度（`256px` 至 `16px`）毛玻璃 `.ico` 圖示並保留位元組級原始備份，搭配 Windows 工作排程器登入靜默補刷，平常維持 **0 MB 背景常駐**。

> 自 `v4.0.0` 起，本倉庫專注於桌面圖示核心；工作列、開始功能表與系統匣的 Windhawk 即時渲染模組已獨立拆分維護，本程式絕不修改或停用 Windhawk 設定。

---

## 檔案清單與元件職責

| 路徑 | 角色定位 | 核心職責 |
|---|---|---|
| [`main.py`](main.py) | CLI 與程式入口 | 分派圖形介面（`--settings`）、無頭批次指令（`--apply` / `--restore`）、公用桌面提權重試（`--apply-admin` / `--restore-admin`）與開機排程管理（`--install-logon-task` / `--uninstall-logon-task`） |
| [`liquid_glass/`](liquid_glass/README.md) | Python 核心套件 | 拆分為 `specs.py`、`runtime.py`、`renderer.py`、`shortcut_manager.py`、`tray_controller.py` 與 `web_api.py` |
| [`ui/`](ui/README.md) | 控制中心介面 | 基於 PyWebView EdgeChromium 的控制台，提供多 DPI 預覽、4 項光學滑桿、備份數量顯示與開機排程開關 |
| [`setup_desktop_login_task.ps1`](setup_desktop_login_task.ps1) | 開機排程腳本 | 安裝、移除或查詢 `LiquidGlassDesktopApplyOnLogon` 工作排程器的 PowerShell 輔助腳本 |
| [`assets/`](assets/) | 應用資源檔 | 應用程式圖示（`app.ico`、`app.png`） |
| [`tests/`](tests/) | 自動化測試集 | 包含 `65` 項 `pytest` 測試，驗證光學數學、`.lnk`／`.url` 往返、AUMID、資源回收筒雙態、唯讀捷徑、開機排程 XML/CLI、`--check` 與 UI 控制項 |
| [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) | 工程技術文件 | 系統架構說明與核心不變量 |
| [`指引.md`](指引.md) / [`CHANGELOG.md`](CHANGELOG.md) | 詳細指南與更新紀錄 | 完整正體中文技術指引與版本變更紀錄 |

---

## 核心架構與功能

* **純桌面獨立核心**：支援個人與公用桌面捷徑（`.lnk`、`.url` 與 MSIX/AUMID 市集應用）及 Windows 資源回收桶（`empty`／`full` 雙態切換），於 `Original_Shortcuts_Backup/` 保存原始備份、相容唯讀屬性鎖定捷徑，並在軟體升級時自動更新過期備份。
* **零常駐設計**：關閉控制視窗即乾淨退出（`0 MB` 背景常駐記憶體）。舊參數 `--autostart` 相容改為執行一次靜默 `--apply desktop` 後立即退出。
* **開機靜默補刷排程**：透過原生 `schtasks /XML` 建立 `LiquidGlassDesktopApplyOnLogon`（`HighestAvailable` 最高權限，可調 `10s` / `15s` / `30s` 登入延遲），免跳 UAC 自動補刷新增或被更新洗掉的捷徑（含公用桌面）並立刻退出。
* **光學著色器**：Float32 NumPy/PIL 實作，具備半透明霜白高光上限（`<= 0.90` Alpha）、左上方向 Fresnel 邊緣與色縫捕光偵測。
* **平滑設定遷移**：舊版 `v1.x`～`v3.x` 的 `config.json` 會自動保留桌面光學參數並升級為乾淨的 `v4.0.0` 純桌面結構。

---

## 安裝與使用

### 可攜免安裝版

1. 自 [GitHub Releases](https://github.com/bryanhuang0511/Liquid-Glass-for-Windows/releases) 下載 **`LiquidGlassForWindows_v4.0.0_Portable.zip`**。
2. 解壓縮至固定資料夾（例如 `Tools\Liquid_Glass_for_Windows`），確保 Windows 捷徑圖示路徑有效。
3. 執行 **`LiquidGlassForWindows.exe`**（或 **`啟動圖示中樞.bat`**），依需求微調光學滑桿並點擊套用。
4. *（選用）* 於介面開啟**開機自動補刷排程**（或執行 `setup_desktop_login_task.ps1 -Install`），重開機後自動補刷圖示。

執行期資料（`config.json`、`IconVault/`、`Original_Shortcuts_Backup/`）均存放於解壓目錄內。搬移或刪除資料夾前，請先於程式內執行「還原桌面原生圖示」。

### 原始碼建置與測試

```powershell
# 1. 安裝相依套件（建議 Python 3.12+，Windows 11 x64）
pip install -r requirements.txt pytest

# 2. 執行單元與光學測試
python -m pytest tests -q

# 3. 由原始碼啟動控制中心介面
python main.py

# 4. 打包單一執行檔目錄與可攜 ZIP（releases/）
.\build.ps1 -Version "4.0.0" -PackageZip
.\verify_build.ps1
```

---

## 授權條款

本專案採用 [MIT License](LICENSE) 授權條款釋出。
