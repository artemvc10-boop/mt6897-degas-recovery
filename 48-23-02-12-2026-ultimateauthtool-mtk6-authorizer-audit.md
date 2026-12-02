# `Ultimate Auth Tool` (`ultimateauthtool.com` / `MTK6 Authorizer`) Technical & Pricing Audit

- **Date:** 2026-12-02 (`23:39–23:48 +07:00`)
- **Target:** Xiaomi 14T (`degas` / `MT6897`, requires `New Sec` `new_auth_sv5.auth` + Stage-1 `0xE3` BROM SLA + Stage-2 `DA_SLA_Challenge` for `OS3.0.305.0 DA_BR.bin`)
- **Files Inspected:** `<LOCAL_APPDATA>\Temp\RarSFX1\{Auth.exe, Auth.pdb, SPFlashToolV6.exe, flash.dll, SLA_Challenge.dll, encrpyt, decode}`, Plati.Market `[6472913]`, `ultimateauthtool.com`

---

## 1. Internal Architecture of `MTK6 Authorizer` (`Observed` + `Executed`)

1. **Wrapper around 2022 `SPFlashToolV6` (`v6.2216.00`, Build `2022/04/10`):**
   - `RarSFX1\flash.dll` (`1,139,712` B, `SHA-256[:16]: 345c393429f5a138`) and `RarSFX1\SLA_Challenge.dll` (`7,019,520` B, `5c76704af2ca0ea5`) are **byte-for-byte identical** to the public patched `SP_Flash_Tool_V6` `encrpyt`/`decode` wrapper DLLs archived in `k4lp`'s `AAA-NEWFILES/Mediatek V6/`.
   - When `SPFlashToolV6.exe` (`400785a625c409d6`) entered BROM on `COM9` (`MT6897`) with `full_ab_os305\images\download_agent\flash.xml` and `new_auth_sv5.auth`, it wrote `<LOCAL_APPDATA>\Temp\RarSFX1\encrpyt` (`192` B Base64 `Configblob` -> `144` B decoded payload) at `23:36:55` and paused in `conn_brom()` waiting for `decode` (`704` B).
2. **`Auth.exe` (`MTK6Authorizer`, `.NET Framework v4.7.2`, `mtime: 2025-04-02`):**
   - Authenticates to `https://ultimateauthtool.com/login/includes/login.php` (`{"status":"user","auth":0,"account_status":"active"}`).
   - Clicking `Authorize MTK6` sends `{ username, password, configblob, soc = "mtk6" }` to **`https://ultimateauthtool.com/login/api/apiv5.php`**. At `0` credits it returned `Operation failed: Not enough credit`.
   - Clicking `Paste&DO JOB` writes the returned `Sign Key` into `decode` (`704` B).

---

## 2. Why `Ultimate Auth Tool` Is High-Risk & Over Budget (`2026-12-02`)

1. **Over `$10` budget + unclear per-device cost:** User reports `$15` cost, while Plati.Market `[6472913]` (`Ultimate Auth Tool — Кредиты`, `FENIX-GSM`, **`0` sales**) prices `1` credit at **`98 RUB`** (`min 6 = 588 RUB`), putting `$15` (~`15` cr) at **`~1,470 RUB` + fee** — and `Auth.exe` does not disclose before funding whether `degas` `New Sec` / `2-Auth` charges `15` or `2x`.
2. **Unverified live status:** `https://ultimateauthtool.com/*` returns `HTTP 403` (`cf=challenge`) and `@UltimateAuthTool` / `@ultimateauthadmin` have `0` public Telegram messages (`t.me/s/...`), leaving no live status proof for `MTK V6 New Sec` on `2026-12-02`.
3. **Stage-2 `DA_SLA_Challenge` & `apiv5.php` risk:** `Auth.exe` (`2025-04-02`) posts a single `configblob` to `apiv5.php` and receives a single `decode` (`Sign Key`) via manual button clicks while `SPFlashToolV6` (`v6.2216.00`, `2022`) holds `COM9` BROM open. Because `OS3.0.305.0` `flash.xml` enforces both Stage-1 `0xE3` (`new_auth_sv5.auth`) and Stage-2 `DA_SLA_Challenge` (`sla_ex_cmd` / `rnd_socid`), an `apiv5.php` `Old Sec` or single-stage signer risks deducting `$15` and failing at `0x701E` or Stage-2 DA verification.
