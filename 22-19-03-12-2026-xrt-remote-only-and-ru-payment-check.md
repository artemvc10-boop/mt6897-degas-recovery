# XRT (`Xiaomi Repair Tool`) `Remote Only` Audit & RU Payment Inquiry Prep

**Date/Time:** `2026-12-03 19:21–19:22 +07:00`  
**Target:** Xiaomi 14T (`degas`, `MT6897`, Mask BROM `0E8D:0003`, `0xD8 = 0xE7`)

---

## 1. Observed XRT Website & Channel State (`2026-12-03`)

- **Telegram (`@XiaomiRepairToolofficial`):**
  - `2026-12-02T22:36:43+00:00` / `2026-12-03` feed: `Xiaomi V6 New Auth Flash Online — Remote Only — Inbox Now @XRTSupportOfficial`.
  - Earlier `2026-12-01` & `2026-12-02` promo posts list **`FRP -> 10 Credits`** and **`Flash V6 Old -> 10 Credits`** only, plus a partnership post with **`GSMBrand.com`** (`Binance USDT Automatic Funds Addition`).
- **Website (`https://xiaomirepairtool.com/server-status.php`):**
  - Public `Server 1..N` monitor displays **`0` `Online` entries** (`QC Service: Offline`, `MTK V6: Offline`, `MTK V5: Offline`, `Rodin: Offline`, `Malachite: Offline`).
- **Resellers & Payment (`https://xiaomirepairtool.com/reseller.php` & `/buy-credits.php`):**
  - `reseller.php` contains **zero** explicit Russia / CIS resellers.
  - `/buy-credits.php` redirects to user/reseller portal login (`support.php` returned `HTTP 404`).

---

## 2. Pre-Contact Requirements & Guardrails Prepared

Because self-serve XRT desktop servers read `Offline` and `New Auth` is routed manually via `@XRTSupportOfficial`:
1. Do **not** buy standard XRT account credits (e.g., third-party marketplace listings) before confirming whether `@XRTSupportOfficial` accepts account credits, direct USDT/crypto, or a RU-compatible payment rail for the `Remote Only` queue.
2. Confirm explicitly before paying:
   - Exact availability and total price for **`degas` (`MT6897`, `MTK V6 New Security` / `0xE3 SLA`)**.
   - Refund / non-deduction policy if Stage-1 `0xE3` or Stage-2 `DA_SLA_Challenge` fails.
   - Support for **`Download Only`** flashing using locally staged stock `OS3.0.305.0` (`full_ab_os305`, preserving unlocked `seccfg`) rather than `Format All`.
