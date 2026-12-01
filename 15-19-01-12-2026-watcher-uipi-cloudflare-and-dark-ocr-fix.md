# Phoenix Watcher Live Triage: UIPI Elevation, Cloudflare 403 & Dark-UI Row OCR Fix

**Timestamp:** `2026-12-01 19:15 +07:00` (`15-19-01-12-2026`)  
**Status:** **Fixed & Verified** (self-test `PASS` + real `Phoenix_Service_Tool` screenshot OCR extraction `4/4` services + `FAIL ( Server Offline )` verified; live elevated relaunch pending operator step).  
**Safety State:** Phone USB disconnected (`0` active `0E8D` ports); `10` credits untouched; Cloudflare challenge strictly respected (not bypassed).

---

## 1. Root Causes Found on First Live Run

Testing the initial bot deployment against the live desktop `Phoenix Service Tool [ Version 10.6.0 ]` window surfaced two concrete blockers:

1. **Windows UIPI Access Mismatch (`line_count: 0` on Desktop Probe):**
   - Inspecting token privileges via `OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION)` + `OpenProcessToken` + `GetTokenInformation(TokenElevation=20)` proved `Phoenix_Service_Tool_V10.6.0(1).exe` runs **elevated** (`elevated=1`), while the user-launched `python.exe` watcher ran **non-elevated** (`elevated=0`).
   - Across UIPI integrity boundaries, `.NET UIAutomationClient`, Win32 `PrintWindow`, and `PostMessageW` return empty/black captures without raising an obvious error, and `fetch_desktop_snapshot()` previously logged fallback exceptions only at `.debug()` level.

2. **Cloudflare Anti-Bot Challenge on `https://phoenixservicetool.com/` (`403`):**
   - Probing response headers returned `403`, `Server: cloudflare`, `Cf-Mitigated: challenge`, `Just a moment...`.
   - Per standing rules, Cloudflare challenges are **not** bypassed; moreover, the public web page omits `Xiaomi MTK V6 New Sec` anyway.

3. **Dark-Theme Thin Font & Column-Split Ordering in WinRT OCR:**
   - Testing `winrt_ocr_image_bytes()` directly on a real captured `Phoenix Service Tool` screenshot revealed that `Windows.Media.Ocr` emitted table columns vertically (separating `"V6 New Sec"` from `"Credit: 10"` and `"OFFLINE"` across non-adjacent lines) and mixed Cyrillic characters when using default RU profile settings on small colored text (`11–12 px` red/green/yellow on `#0c0c0e` background).
   - Also confirmed Russian locale formatting outputs float `BoundingRect` coordinates with commas (`110,0`), requiring integer rounding inside PowerShell before Python parsing.

---

## 2. Implemented Fixes

### 2.1 Watcher (`tools/brom_probe/phoenix_status_watcher.py` & `phoenix_watcher_config.example.json`)
- **UIPI / Elevation / Minimized Window Diagnostics:**
  - Added `is_self_elevated()`, `is_pid_elevated(pid)`, `check_uipi_blocked(pid)`, and `_is_blank_png()` with proper Win32 handle cleanup (`CloseHandle`).
  - `fetch_desktop_snapshot()`, `/snap`, `/grid`, and `format_status_message()` now surface explicit, actionable states (`UIPI` mismatch asking for Administrator elevation, minimized window notice, blank `PrintWindow` bitmap warning, or OCR capture error) at `WARNING` log level instead of falling back silently to empty lines.
- **Row-Reconstructed Dark-UI WinRT OCR (`en-US` + `3x` Max-RGB Inversion):**
  - Switched `winrt_ocr_image_bytes()` to prioritize `Windows.Globalization.Language("en-US")` (falling back to profile languages if absent) and emit `[int]` pixel word bounding boxes `(Y, Height, X, Text)`.
  - Added `_group_ocr_words_by_row()` to reassemble tabular Phoenix console lines left-to-right on matching horizontal baselines.
  - Added `_enhance_dark_ui_png_for_ocr()` + `extract_text_from_window_png()` using `ImageChops.lighter` (`max(R, G, B)` preserving red/green/yellow text luminance), inversion, autocontrast, left log-panel crop (`46%` width on full windows), and `3x` Lanczos upscaling, paired with `_build_target_regex()` tolerant of thin-font OCR spacing/glyph slips (`NTK`/`MTK`, `V5`/`VS`, `New`/`Neu`).
- **Graceful Cloudflare Handling & Safe Default Mode:**
  - `fetch_web_snapshot()` detects `403` + `cf-mitigated: challenge` / `"just a moment"` and records `{"cloudflare_blocked": True}` cleanly instead of raising uncaught polling errors.
  - Switched default watcher `mode` from `"both"` to `"desktop"` in [`WatcherConfig`](tools/brom_probe/phoenix_status_watcher.py), [`tools/brom_probe/phoenix_watcher_config.example.json`](tools/brom_probe/phoenix_watcher_config.example.json), and local external config `D:\PortWork\degas_recovery_ready\phoenix_watcher_config.json`.

### 2.2 External Launcher (`D:\PortWork\degas_recovery_ready\RUN_PHOENIX_WATCHER.ps1`, outside git)
- Added automatic self-elevation (`Start-Process powershell.exe -Verb RunAs`) when launched from a non-admin shell so Windows UIPI permits `PrintWindow`, `UIAutomation`, and `/setclick` against the elevated Phoenix process.
- Added automatic cleanup of any previously running `phoenix_status_watcher.py` process before startup to prevent Telegram Bot API `409 Conflict` polling collisions.

---

## 3. Verification Results (Post-Edit)

1. `python -m py_compile tools/brom_probe/phoenix_status_watcher.py` -> **exit `0`**.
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
     "dark_ui_2x_ocr_ok": true,
     "grid_overlay_ok": true,
     "token_elevation_api_ok": true
   }
   ```
3. Real `Phoenix Service Tool` screenshot OCR validation (`extract_text_from_window_png` + `parse_desktop_text_for_targets` on captured `v10.6.0` frame) -> **extracted cleanly**:
   - `{'Xiaomi MTK V6 New Sec': 'OFFLINE', 'Xiaomi MTK V6 Old Sec': 'ONLINE', 'Xiaomi MTK V5 Auth': 'OFFLINE', 'Xiaomi QC Auth': 'ONLINE'}`
   - `FAIL_BANNER: True`, `DEGAS: True`, `LINES: 30`.
4. `prepare_recovery_kit.py --self-test` & `--verify` -> **`rc=0`**, `all_ok: true`.
5. Repository redaction & leak scan clean (`Forbidden binary hits: []`, zero exposed tokens/UIDs/`chat_id`s).
