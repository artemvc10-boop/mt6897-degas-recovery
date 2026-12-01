# Phoenix Service Tool Server Watcher & Interactive Telegram Bot (`degas` / `MT6897`)

**Timestamp:** `2026-12-01 18:57 +07:00` (`57-18-01-12-2026`)  
**Status:** **Completed & Verified Offline** (`py_compile`, `--self-test`, WinRT OCR E2E, PIL grid overlay, and repo leak scan `PASS`; live `@BotFather` token + interactive desktop run pending user token entry).  
**Safety State:** Phone USB disconnected (`0` active `0E8D` ports); `10` Phoenix credits untouched; no binary patching, auth bypass, or credential bundling performed.

---

## 1. Objective & Engineering Constraint

Public status cards on `https://phoenixservicetool.com/` omit `Xiaomi MTK V6 New Sec` (showing only `Xiaomi MTK V6 Old Sec`, `Xiaomi MTK V5 Auth`, and `Xiaomi QC Auth`), whereas the desktop client (`Phoenix Service Tool` `v10.6.0`) directly queries the `MT6897` `New Sec` backend and surfaces server readiness or `Checking server... FAIL ( Server Offline )`.

To avoid manually staring at the PC screen while waiting for `Xiaomi MTK V6 New Sec` to recover, we built an unattended dual-source watcher and interactive Telegram bot in:
- [`tools/brom_probe/phoenix_status_watcher.py`](tools/brom_probe/phoenix_status_watcher.py)
- [`tools/brom_probe/phoenix_watcher_config.example.json`](tools/brom_probe/phoenix_watcher_config.example.json)

All secrets and runtime files remain **outside the git repository** under `D:\PortWork\degas_recovery_ready\`:
- `D:\PortWork\degas_recovery_ready\phoenix_watcher_config.json` (git-isolated token, `allowed_chat_ids`, interval, mode, optional `safe_refresh_click_xy`)
- `D:\PortWork\degas_recovery_ready\RUN_PHOENIX_WATCHER.ps1` (interactive PowerShell launcher)
- `D:\PortWork\degas_recovery_ready\phoenix_watcher_state.json` & `phoenix_watcher.log`

---

## 2. Implemented Capabilities

### 2.1 Dual-Source Status Probing (`both` | `desktop` | `web`)
- **Desktop Window Probe (`UIAutomation` + `PrintWindow` + `WinRT OCR`):**
  - `find_phoenix_window()` matches visible Win32 windows containing `"Phoenix Service Tool"` (filtering out non-target processes when needed via `desktop_process_hint`).
  - `read_uia_text_for_pid()` queries native Windows `.NET UIAutomationClient` (`System.Windows.Automation`) elements inside the target PID without injecting DLLs or tampering with memory.
  - `capture_window_png()` uses Win32 `PrintWindow` (`PW_RENDERFULLCONTENT = 2`, fallback `0`) so captures work even when partially occluded, optionally redacting the top-left account header (`[0, 0, min(w, 340), min(h, 60)]`) before forwarding screenshots to Telegram.
  - `winrt_ocr_image_bytes()` invokes Windows 11 native `Windows.Media.Ocr.OcrEngine` over PNG bytes so status text and server banners are extracted even from custom-drawn widgets.
  - `parse_desktop_text_for_targets()` strips username/credit lines before building status excerpts, tracks watched services (`Xiaomi MTK V6 New Sec`, `Old Sec`, `V5 Auth`, `QC Auth`), detects `FAIL ( Server Offline )`, and notes `degas` selection visibility.
  - **Session boundary observed:** Non-interactive/background shells cannot enumerate desktop Win32 windows across Windows Session/WinStation boundaries (`Phoenix Service Tool` runs in interactive `Console` session). The watcher must therefore be started from the user's normal desktop session (and elevated as Administrator if Phoenix itself runs elevated).
- **Web Probe (`parse_web_status_html`, `fetch_web_snapshot`):**
  - Fetches `https://phoenixservicetool.com/` via `requests` + `BeautifulSoup`, recording overall headline, online service ratio, uptime percentage, update time, and per-service cards while explicitly warning that `Xiaomi MTK V6 New Sec` is absent from the public page.

### 2.2 Alerts, Auto-Updating Status Message & Remote Coordinate Calibration
- **Immediate Diff Alerts (`compute_changes`):**
  - Pushes loud notifications (`critical=True`) whenever `Xiaomi MTK V6 New Sec` appears online on the website, flips to `ONLINE` in the desktop window, or `FAIL ( Server Offline )` clears.
  - Pushes silent status notifications on non-critical changes and maintains a 20-entry transition history.
- **Auto-Updating Dashboard (`editMessageText`):**
  - Tracks `status_msg_ids` per paired `chat_id` and updates a single dashboard message with inline buttons after each polling cycle (benign `"message is not modified"` API responses are suppressed cleanly).
- **Remote UI Refresh Calibration (`/grid` + `/setclick`):**
  - `_draw_coordinate_grid()` overlays a 50 px / 100 px pixel coordinate grid anchored strictly to the **client origin** `(ClientToScreen(0, 0) - GetWindowRect(left, top))` of the Phoenix window so visual coordinates match Win32 `WM_LBUTTONDOWN` coordinates 1:1.
  - `send_safe_click()` refuses to act unless `"phoenix"` is present in the target HWND title, validates bounds (`0 <= x, y < 4096`), walks nested child controls via `ChildWindowFromPointEx` + `MapWindowPoints`, and is documented with explicit warnings **never** to target `FLASH` while phone USB is connected.
- **Access Control & Pairing:**
  - Restricted strictly to `allowed_chat_ids`. When `allowed_chat_ids` is empty and `pair_on_first_start=true`, sending `/start` once automatically binds only that chat ID to `phoenix_watcher_config.json`.

### 2.3 Telegram Bot Commands & Inline Keyboard
| Command / Button | Function |
|---|---|
| `/start`, `/menu`, `/status` | Print dashboard + inline keyboard (`🔍 Проверить сейчас`, `⏸ Пауза` / `▶ Вкл вотчер`, `📸 Скрин Phoenix`, `🔄 Авто-апдейт`, `📡 Режим`, `⏱ Интервал`, `📐 Сетка координат`, `📜 История изменений`) |
| `/check` | Run immediate web + desktop probe |
| `/watch on\|off` | Enable or pause periodic polling |
| `/autoupdate on\|off` | Toggle in-place `editMessageText` updates on status message |
| `/interval <sec>` | Set polling interval (`15..3600` s, persisted to config) |
| `/mode both\|web\|desktop` | Switch active probe source |
| `/snap` | Capture redacted Phoenix window PNG + WinRT OCR excerpt |
| `/grid` | Capture redacted PNG with client-coordinate grid (`X`/`Y`) |
| `/setclick X Y \| off` | Configure or disable optional safe Refresh/Status button click |
| `/history` | Show recent server status transitions |
| `/help` | Command reference |

---

## 3. Verification Results

All checks below ran cleanly after the final edit to [`tools/brom_probe/phoenix_status_watcher.py`](tools/brom_probe/phoenix_status_watcher.py):

1. `python -m py_compile tools/brom_probe/phoenix_status_watcher.py` -> **exit `0`**
2. `python tools/brom_probe/phoenix_status_watcher.py --self-test` -> **exit `0`**:
   ```json
   SELF_TEST PASS: {
     "web_services_parsed": 3,
     "diff_events": [
       "[WEB NEW] Xiaomi MTK V6 New Sec: ONLINE (10.00 credits)",
       "[APP] Xiaomi MTK V6 New Sec: OFFLINE -> ONLINE",
       "[APP] Исчез баннер FAIL (Server Offline) -> сервер ответил OK!"
     ],
     "critical_alert": true,
     "winrt_ocr_e2e_ok": true,
     "grid_overlay_ok": true
   }
   ```
   Verified synthetic HTML parsing, UIA/OCR credential masking, critical transition detection, chat ID authorization, `/interval 120`, `/setclick 420 180` / bounds rejection (`9999`) / `/setclick off`, inline keyboard callbacks, native Windows WinRT OCR on a generated PNG, and `_draw_coordinate_grid()` PIL overlay rendering.
3. `python tools/brom_probe/prepare_recovery_kit.py --self-test` (`rc=0`, `expected_asset_count: 8`) and `--verify` (`all_ok: true`, `logo_b_prefix_matches_os305: true`).
4. `python tools/brom_probe/test_xiaomi_auth_and_da_offline.py` (`rc=0`) & `python tools/brom_probe/usbpcap_urb_audit.py --self-test` (`rc=0`).
5. **Not yet tested in this headless session:** live `@BotFather` token authentication against `api.telegram.org`, live `phoenixservicetool.com` polling inside the watcher loop, and desktop `PrintWindow` against the operator's `Console`-session `Phoenix Service Tool` window (to be verified when the operator starts `D:\PortWork\degas_recovery_ready\RUN_PHOENIX_WATCHER.ps1`).
