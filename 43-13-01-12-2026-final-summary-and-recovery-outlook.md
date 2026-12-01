# Consolidated Recovery Summary & Preloader Extraction Assessment (`degas` / `MT6897`)

**Date / Time:** 2026-12-01 13:43 (local time, `43-13-01-12-2026`)
**Scope:** Plain-language engineering summary of root cause, recoverability probability, and why Preloader cannot be dumped or triggered into `PID_2000` / `Fastboot` over USB without `0xE3` SLA.

---

## 1. Root Cause & Device State (`Observed` + `Reasoned`)

- **Trigger:** Writing `ZZZ_BAD_do_not_flash.img` (`entry[0..1]` = `80,016` B, `cert1`/`cert2` wiped) into `/dev/block/sdc78` (`logo_b`) while active slot **`_b`** was marked `successful` (no automatic fallback to `_a`).
- **Symptom:** `LK` hangs/crashes on `logo_b` before display/Fastboot initialization; after ~2 weeks of deep battery discharge / WDT faults, USB cold-plug enumerates exclusively in hardware mask BootROM (`VID_0E8D&PID_0003`, `0xDF`: `F0: 102B 0000`, `0xD8`: `0xE7`).
- **UFS Integrity:** Extremely high probability that UFS NAND is physically healthy (`0E8D:0003` happened deterministically immediately after a software `dd` flash).

---

## 2. Can Preloader Be "Pulled" / Triggered Without `0xE3` SLA? (`Observed` + `Verified`)

1. **Entering Preloader VCOM (`0E8D:2000`) or Fastboot (`18D1:D00D`) via USB/Buttons/Testpoint:**
   - **Not possible without SLA/UFS repair.**
   - Disassembly of retail `OS3.0.305.0` `preloader_degas.bin` proved `A0 0A 50 05` `Preloader VCOM` is stripped (`Force brom` redirects straight to `0E8D:0003`).
   - Live `40ms` USB polling (`watch_degas_usb.py`) across all button combos observed `0E8D:0003` only.
   - `LK` crashes on active `_b` before `Fastboot`, and hardware Test Point (`TP`) only enters the same `0E8D:0003` mask BROM mode.
2. **Dumping Preloader from UFS over USB:**
   - Unauthenticated BROM reads are blocked by hardware fuses (`0xD0`/`0xD1 -> 0x1D08`, `0xDA -> 0x1D1A`). Stock signed `preloader_degas.bin` (`750,516` B) is already present locally in `OS3.0.305.0`. Offline read/write bypassing USB `0xE3` requires board-level UFS ISP / socket programmer (`EasyJTAG`/`UFI`/`Medusa Pro II`).

---

## 3. Recovery Paths (Data & Port Not Required)

1. **Phoenix Service Tool (`Xiaomi MTK V6 New Sec`, `10` credits, currently `OFFLINE`):**
   Keep all `10` credits untouched. When online, flash stock `OS3.0.305.0` (`MT6897_Android_scatter.xml` `Download Only` / `Firmware Upgrade`; never `Format All` to keep calibration/IMEI safe).
2. **Alternative Authorized Services (`Chimera`, `UnlockTool`, `DFT Pro`, Xiaomi ASC):**
   Any service able to clear `0xE3` SLA for `MT6897` (`0x1203`) can flash stock `OS3.0.305.0` (`0E8D:0003` + untouched `Disable_BROM_CMD` fuse means full recoverability as long as UFS is healthy).
