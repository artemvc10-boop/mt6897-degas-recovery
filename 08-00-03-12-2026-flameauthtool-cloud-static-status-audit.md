# `Flame Auth Tool` (`flameauthtool.cloud`) Static Status & Risk Audit

- **Date:** 2026-12-03 (`00:05–00:08 +07:00`)
- **URL Audited:** `https://flameauthtool.cloud/` (`services.php`, `reseller.php`, `dashboard/login.php`, `assets/js/main.js`), Plati.Market `[6472895]`

---

## 1. Technical Findings (`Observed`)

1. **100% Hardcoded Static Server Status (`0` Live Health Polling):**
   - `flameauthtool.cloud/assets/js/main.js` (`5,151` B) contains **`0` occurrences (`[]`)** of `fetch`, `ajax`, `xmlhttp`, `status`, `online`, `ready`, or `api`.
   - Both homepage capsules (`SERVER QCOM STATUS: ON`, `SERVER MTK STATUS: ON`, `SERVER FRP STATUS: ON`, `SERVER FDL STATUS: ON`) and all `11` cards on `services.php` (`class="tool-status online"` -> `READY`) are static HTML markup.
2. **Unfinished Placeholder Template Indicators:**
   - `services.php` prices `ubl` at **`$29,999`** and `unlock server` at **`$99,999,000`**, alongside `$3` `MTK v6 NEW` / `MTK 6 NEW AUTH 2` and `$6` `device Two Auth`.
   - Top-nav targets `stats.php` and `login.php` return **`HTTP 404`**.
   - `dashboard/login.php` displays hardcoded vanity metrics (`TOTAL USERS: 2,799+`, `SERVERS ONLINE: 24/24`, `99.98%` success rate), while `index` explicitly notes under `SP FLASHTOOL v6`: *"SP FLASH TOOL v6 OLD, PLEASE USE FOR OLD DEVICES ONLY"*.
   - Public Telegram previews (`@flameauth`, `@aryserveradmin`) return **`0` messages** (`t.me/s/...`); `Plati [6472895]` (`Flame Auth Tool — Кредиты`, `FENIX-GSM`, `110 RUB`/unit) has **`0` sales**.

---

## 2. Verdict

- Treat `READY` / `ON` badges on `flameauthtool.cloud` as **non-authoritative static HTML** (same class as `authflash.com`).
- Do **not** purchase credits on Plati `[6472895]` without independent live proof inside an active verified account at `0` credits (and never disable Defender when scanning third-party `.7z` archives).
