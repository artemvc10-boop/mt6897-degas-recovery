# Xiaomi 14T (`degas`) Recovery Confirmed — Phoenix Support Brief Activation & Single-Shot Flash

**Date/Time:** `2026-12-04 22:10 +07:00`  
**Target:** Xiaomi 14T (`degas`, `2406APNFAG`, `MT6897`)  
**Status:** **RECOVERED & BOOTING**

---

## 1. Recovery Execution (`Observed` via Owner + Live ADB Confirmation)

1. **Support-assisted server window (`Phoenix Service Tool`):**
   - Although Phoenix public/automated `MTK V6 New Sec` UI checks flipped `ONLINE -> OFFLINE` on live account refresh, contacting Phoenix support directly resulted in support briefly enabling the `MTK V6 New Sec` server window specifically for the flash.
   - Using the already-funded `10` Phoenix credits (zero additional tool spend required beyond the existing Phoenix balance), the staged recovery flash succeeded on the **first and only attempt**.
   - `USBPcap` packet capture was intentionally **omitted** during the live flash to eliminate any filter/buffer latency risk on a single-shot paid auth session.
2. **Post-flash verification (`Observed`):**
   - Boot logo restored on `degas` (clearing the `2026-11-13` `logo_b` `0E8D:0003` `F0: 102B 0000` brick).
   - Device subsequently booted into Android 17 custom `OPLUS`/`ColorOS` (`PLG110_17.0.0.105(CN01)`) on active slot `_b` and verified over `adb devices -l` + `getprop` (`product:degas_global`, `model:2406APNFAG`, `device:degas`, `mt6897`).

---

## 2. Key Takeaways for `mt6897-degas-recovery`

- Confirming `degas` had **no UFS hardware defect** (despite local repair-shop claims): `F0: 102B 0000` was purely `logo_b` corruption blocking Preloader/boot progression under hardware `0xD8 = 0xE7` (`SBC + SLA + DAA`).
- Staging a verified stock `DA_BR.bin` / `flash.xml` (`Download Only`, verified `SHA-256`/RSA-PSS chains) beforehand and contacting support directly when public automated queues appear offline avoided spending extra money on secondary tools (`Typhon` `20` cr / `XRT` remote) and kept the single paid flash clean.
