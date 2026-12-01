# Phoenix Watcher: Click Confirmation & Fresh `Loading User Information...OK` Reload Proof

**Timestamp:** `2026-12-01 19:30 +07:00` (`30-19-01-12-2026`)  
**Status:** **Implemented & Verified Offline** (`py_compile`, `--self-test` including `console_diff_ok: true`, real `Phoenix v10.6.0` screenshot verification `True 1 True 1` + `4/4` services `ONLINE`/`OFFLINE`, and repo leak scan `PASS`; live click test on `985, 36` ready upon launcher restart).  
**Safety State:** Phone USB disconnected (`0` active `0E8D` ports); `10` credits untouched; all click safety bounds (`"phoenix"` HWND check, coordinate bounds `0..4095`) enforced.

---

## 1. Requirement & Engineering Problem

Live elevated runs on `Phoenix Service Tool` (`PID 2108`) successfully read all four watched services (`Xiaomi MTK V6 New Sec`, `Old Sec`, `V5 Auth`, `QC Auth`) with `/setclick 985 36` (`Account` icon) configured.

To confirm not only that the click message was posted, but also that Phoenix actually reacted and printed `Loading User Information...OK` **anew** in its console (without mistaking an already-present static line on screen for a fresh refresh), two mechanisms were required:
1. Pre-click vs mid-reload (`t + 0.65s`) vs settled (`t + 2.5s`) left-console bitmap comparison + occurrence count comparison.
2. Accurate OCR line scoping and regex normalization so `"Loading User Information...OK"` / `"Loading Server Information...OK"` are neither missed (`Inforaation` / `0K`) nor double-counted across passes, and downstream lines (`Checking server... FAIL ( Server Offline )`) cannot bleed upward into preceding `ONLINE` services (`Xiaomi QC Auth`).

---

## 2. Changes Applied (`tools/brom_probe/phoenix_status_watcher.py`)

- **Pre/Mid/Post Click Verification (`fetch_desktop_snapshot`, `_console_pane_diff_pct`, `classify_reload_state`):**
  - Captures `pre_png` immediately before clicking and measures `pre_user_ok_count` from `parse_desktop_text_for_targets()`.
  - Upgrades `send_safe_click()` to post `WM_MOUSEMOVE` prior to `WM_LBUTTONDOWN`/`WM_LBUTTONUP` and return target child `HWND` / window class metadata.
  - Captures `mid_png` (`+0.65s`) and settled `png_bytes` (`+2.5s`), calculating maximum C-speed PIL histogram delta (`_console_pane_diff_pct` over `[0..43% W, 18%..90% H]`).
  - Classifies reload proof cleanly via `classify_reload_state()`:
    - `"appended"` if `loading_user_ok_count` strictly increased (`post > pre`),
    - `"reprinted"` if `post >= 1` and console left-pane pixels changed (`Δ >= 0.35%`) during transient clear/redraw,
    - `"unchanged"` if `post >= 1` with `Δ < 0.35%` (explicitly warns if `PostMessageW` was ignored by control),
    - `"not_seen"` if missing after click.
- **Instant `/setclick` Verification & Telegram Dashboard Status (`format_status_message`, `handle_command`):**
  - `/status`, `/check`, and auto-updated messages now display timestamped click confirmation, target window class, fresh `Loading User Information...OK` (+ `Loading Server Information...OK` badge), console pixel delta (`Δ %`), and occurrence counts (`pre → post`).
  - Typing `/setclick X Y` in live bot mode (`self.tg is not None`) immediately executes `run_once()` so confirmation appears right away.
- **OCR Accuracy Fixes Proven Against Live `Phoenix v10.6.0` Frame:**
  - Tolerated thin-font OCR variants (`Loading\s+User\s+Infor[a-z0-9]{1,4}tion[\s.]*(?:OK|0K)` and `Server`).
  - Prevented duplicate counting between raw full-frame OCR and `3x` left-pane enhanced OCR (`extract_text_from_window_png` retains only concise `Model: degas` / `Xiaomi 14T` hint from raw pass on full windows).
  - Scoped `ONLINE`/`OFFLINE` regex matching to the **same OCR line first** (`tight_win = 70` fallback) so `"Server Offline"` below cannot override `"Xiaomi QC Auth ... ONLINE"`.

---

## 3. Verification Results (Post-Final-Edit)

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
     "console_diff_ok": true,
     "grid_overlay_ok": true,
     "token_elevation_api_ok": true
   }
   ```
3. Real `Phoenix v10.6.0` screenshot OCR verification (`extract_text_from_window_png` + `parse_desktop_text_for_targets`):
   - `loading_user_ok=True`, `loading_user_ok_count=1`, `loading_server_ok=True`, `loading_server_ok_count=1`.
   - `{'Xiaomi MTK V6 New Sec': 'OFFLINE', 'Xiaomi MTK V6 Old Sec': 'ONLINE', 'Xiaomi MTK V5 Auth': 'OFFLINE', 'Xiaomi QC Auth': 'ONLINE'}`.
   - `server_fail_banner=True`, `degas_visible=True`.
4. Repo binary/PII/secret scan clean (`Forbidden binary hits: []`, zero leaked tokens/`chat_id`s).
