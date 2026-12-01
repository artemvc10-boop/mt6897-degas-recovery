# Phoenix Watcher: Fixing `TscButton` Click Handling with Guarded Win32 `SendInput`

**Timestamp:** `2026-12-01 19:37 +07:00` (`37-19-01-12-2026`)  
**Status:** **Fixed & Verified Offline** (`py_compile`, `--self-test` with `sendinput_struct_bytes: 40`, and repo leak scan `PASS`; live desktop `Account` click check ready upon watcher relaunch).  
**Safety State:** Phone USB disconnected (`0` active `0E8D` ports); `10` credits untouched; `WindowFromPoint` PID/title lock strictly verified prior to every hardware input event.

---

## 1. Live Diagnostic Result

Running the click confirmation update against `Phoenix Service Tool` (`PID 2108`) returned:
- `Авто-клик 985, 36 (TscButton): отправлен`
- `Loading User Information...OK видна, но консоль не обновилась (Δ 0.0%)`

That pinpointed two facts cleanly:
1. Client coordinates `(985, 36)` landed on the exact right VCL control (`TscButton`, i.e., `Account`).
2. `TscButton` (Delphi VCL StyleControls button) ignores background `PostMessageW(WM_MOUSEMOVE / WM_LBUTTONDOWN / WM_LBUTTONUP)` because VCL custom controls inspect real cursor / focus state during click dispatch.

---

## 2. Implemented `SendInput` Click Solution

Updated [`tools/brom_probe/phoenix_status_watcher.py`](tools/brom_probe/phoenix_status_watcher.py) and [`tools/brom_probe/phoenix_watcher_config.example.json`](tools/brom_probe/phoenix_watcher_config.example.json):

- **Default `safe_click_method: "sendinput"` (`WatcherConfig` & `send_safe_click`):**
  1. **Brief user idle check (`_wait_brief_user_idle`):** Checks Win32 `GetLastInputInfo` so the cursor is not grabbed mid-drag while the user is actively moving the mouse/typing (waits up to `2.0s` for `>= 600ms` idle, skipping safely with `aborted_reason: "user_active"` if continuously busy).
  2. **Safe foreground activation & restoration (`_switch_foreground_safe`):** Saves previous foreground HWND (`GetForegroundWindow`) and cursor position (`GetCursorPos`), brings `"Phoenix Service Tool"` to front via `AttachThreadInput` + `BringWindowToTop` + `SetForegroundWindow`, and always restores both cursor and previous window inside `finally:`.
  3. **Strict `WindowFromPoint` target verification:** Immediately after activation, resolves `sx, sy = ClientToScreen(hwnd, (rel_x, rel_y))` and verifies `WindowFromPoint((sx, sy))` belongs to the exact Phoenix PID and `"phoenix"` root window (`GA_ROOT = 2`). If covered or screen-locked, aborts cleanly without clicking (`dispatched: False`, `aborted_reason: "covered_or_locked"`).
  4. **x64-verified `SendInput` pulse (`_WIN_INPUT`, `40` bytes):** Moves cursor via `SetCursorPos(sx, sy)`, pauses `50ms` for VCL hover state, emits `MOUSEEVENTF_LEFTDOWN` -> `70ms` -> `MOUSEEVENTF_LEFTUP` -> `80ms`.
- Retains `"postmessage"` as selectable `safe_click_method` option if silent background messaging is desired on compatible controls.
- Telegram dashboard displays click method (`sendinput`), `dispatched` / `skipped` status, and resulting `Loading User Information...OK` reload proof (`Δ %`).

---

## 3. Verification Results (Post-Final-Edit)

1. `python -m py_compile tools/brom_probe/phoenix_status_watcher.py` -> **exit `0`**.
2. `python tools/brom_probe/phoenix_status_watcher.py --self-test` -> **exit `0`**:
   - Verified `sizeof(_WIN_INPUT) == 40` on 64-bit Windows (`sizeof(_MOUSEINPUT) == 32`).
   - Verified `"sendinput"` default `safe_click_method`, `TscButton` `click_verify` rendering, and `"covered_or_locked"` abort notice formatting.
   - All existing OCR (`winrt_ocr_e2e_ok`, `dark_ui_2x_ocr_ok`), `console_diff_ok`, `grid_overlay_ok`, and `token_elevation_api_ok` assertions passed.
3. `prepare_recovery_kit.py --verify` (`all_ok: true`), `test_xiaomi_auth_and_da_offline.py` (`rc=0`), `usbpcap_urb_audit.py --self-test` (`rc=0`), and leak scan (`Forbidden binary hits: []`, zero exposed tokens/`chat_id`s) all passed.
