# `HW-Key Tool` (`hwkey.com` `v2.5.6`) Auth Lines, `degas` Support & Pricing Audit

- **Date:** 2026-12-02 (`23:05–23:08 +07:00`)
- **Target:** Xiaomi 14T (`degas` / `MT6897`, Mask BROM `0E8D:0003`, requires Stage-1 `0xE3` + Stage-2 `sla_ex_cmd` SLA)
- **URL Audited:** `https://www.hwkey.com/` (`v2.5.6`), `/supported-models`, `/operations`, `/resellers`, `/faq`, and Plati.Market `[6472891]`

---

## 1. Live Server Status Split (`3/10` Lines Online — High Caution)

`https://www.hwkey.com/#service-prices` reports `3/10 lines online · Partial outage · refreshed every 5 min`:

| Service Name | Line ID | Live Status | Credits |
| :--- | :--- | :--- | :---: |
| `Xiaomi EDL Auth` | `edl` | `Offline` | `6 cr` |
| `Xiaomi Fastboot to EDL Auth` | `fdl` | `Offline` | `3 cr` |
| `Xiaomi FRP Mi Assistant Auth` | `frp` | `Online` | `9 cr` |
| `Xiaomi MTK V5 Auth` | `mtkv5` | `Offline` | `5 cr` |
| **`Xiaomi MTK V6 Auth`** | **`mtkv6`** | **`Online`** | **`6 cr`** |
| `Xiaomi Unlock Bootloader` | `ubl` | `Offline` | `20 cr` |
| `Realme Mediatek/Qualcomm Auth` | `realme_da` | `Online` | `7 cr` |
| `Oppo Mediatek/Qualcomm Auth` | `oppo_da` | `Offline` | `5 cr` |
| `OnePlus Mediatek/Qualcomm Auth` | `oneplus_da` | `Offline` | `20 cr` |
| **`New SLA MTK V6 Auth`** | **`newslamtkv6`** | **`Offline`** | **`5 cr`** |

### Critical Risk Points
1. **`New SLA MTK V6 Auth` (`newslamtkv6`) is `Offline`:** Although standard `Xiaomi MTK V6 Auth` (`mtkv6`, `6 cr`) is `Online`, `degas` uses `New Sec` / `sla_ex_cmd` + `rnd_socid`, making `newslamtkv6` (`Offline`) the likely backend route just like in `Phoenix` (`New Sec OFFLINE`) and `Typhon` (`New Security 2x`).
2. **Recent `/operations` Evidence:** All `12` featured logs on `hwkey.com/operations` show **`degas` (`2026-11-28`) only for `Remove FRP - Sideload Mode`** (uses `Mi Assistant` `frp` `9 cr`, not MTK BROM), while the latest `Flash Firmware - MTK` logs (`klee`, `charoite`, `tornado`, `dew`) date back to **`2026-11-16`** (16 days old). `/supported-models` lists `degas : Xiaomi Xiaomi 14T | Auth Required` without specifying whether it routes to `mtkv6` or `newslamtkv6`.
3. **RU Pricing (`Plati [6472891]` by `FENIX-GSM`):** Listed at **`120 RUB` per credit**, **`_unit_cnt_min = 10` (`1,200 RUB` minimum checkout)**, `0` sales so far. `hwkey.com/resellers` lists `12` international partners (`Halabtech`, `AdyUnlocker`, `Fast Provision`, `Ra1n Unlocker`, `Punto Digital`, etc.), none dedicated to Russia. Also `hwkey.com/faq` notes optional time-limited **Packages** alongside per-auth credits.

---

## 2. Zero-Spend Verification Protocol Before Buying Credits

- Official installer `HWKey_Setup_v2.5.6.exe` (`hwkey.com/download`) is free to register/log into with `0` credits.
- **Do NOT buy credits upfront.** Register/open `v2.5.6` with `0` credits, check in-app server lines and select `degas` + `full_ab_os305\images` (`Download Only`), and run a `0`-credit test:
  - If `degas` refuses with `New SLA MTK V6 Auth Offline` or requires a paid Package, **stop without spending anything**.
  - Only if the client routes `degas` to `Online` (`6 cr`) and asks exclusively for `6` credits should reseller pricing (`<= 1,000 RUB`) be verified.
