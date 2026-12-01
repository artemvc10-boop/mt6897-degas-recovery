# A/B Slot Behaviour Audit: `OS3.0.305.0` Scatter, `DA_BR.bin` (`CMD:FLASH-ALL` / `FLASH-UPDATE`) & `misc.img`

**Timestamp:** `2026-12-01 20:18 +07:00` (`18-20-01-12-2026`)  
**Status:** **Completed (`Observed` + `Executed`)** — Disassembly of `DA_BR.bin` and XML/script audit completed; `Default Slot` OFF behaviour inside desktop `Phoenix Service Tool` flagged for safe `0`-credit UI verification before flashing.  
**Safety State:** Phone USB disconnected; `10` Phoenix credits intact.

---

## 1. Key Risk Audited

This `degas` device bricked while **`slot _b`** was active (`logo_b` corrupted, `successful_boot = 1` preventing auto-fallback to `_a`). During a full stock restock (`OS3.0.305.0.WNEMIXM`), failing to either flash `_b`, flash both `_a`/`_b`, or clear/switch `misc` (`boot_ctrl`) back to `_a` would leave the phone trying to boot the un-flashed corrupted `_b` slot.

---

## 2. Observed Evidence (`MT6897_Android_scatter.xml`, `DA_BR.bin`, `flash_all.bat`, `lk.img`, `preloader_degas.bin`)

1. **Scatter A/B Layout (`OS3.0.305.0` & `ENG`):**
   - `preloader_a`, `preloader_b` -> `preloader_degas.bin` (`is_download=true`, `BOOTLOADERS`)
   - `countrycode_a`, `countrycode_b` -> `countrycode.img` (`is_download=true`, `UPDATE`)
   - All other `_a` partitions (`vbmeta_a`, `vbmeta_system_a`, `vbmeta_vendor_a`, `lk_a`, `boot_a`, `vendor_boot_a`, `init_boot_a`, `tee_a`, `logo_a`, `modem_a`, `scp_a`, etc.), plus `super` (`UPDATE`) and `userdata` (`NEEDRESIZE`) -> `is_download=true`.
   - All other **`_b`** partitions (`vbmeta_b`, `lk_b`, `boot_b`, `vendor_boot_b`, `init_boot_b`, `tee_b`, `logo_b`, etc.), plus **`misc`**, **`para`**, and **`boot_para`** -> `file_name=NONE`, `is_download=false`, `operation_type=INVISIBLE`.
   - Protected calibration/identity partitions (`nvcfg`, `persist`, `protect1`, `protect2`, `proinfo`, `nvdata`, `seccfg`, `nvram`, `factory_nv`) -> `is_download=false`.

2. **Contrast with Fastboot `flash_all.bat` & `misc.img`:**
   - `OS3.0.305.0\flash_all.bat` explicitly flashes `_ab` (both slots: `logo_ab`, `lk_ab`, `tee_ab`, `boot_ab`, `init_boot_ab`, etc.), writes **`images\misc.img`** (`4,096` bytes, verified **all `0x00`**), and runs `fastboot set_active a`.
   - `OS3.0.305.0\images\lk.img` (`[LK_AB] boot_ctrl magic number is not match ...`) and `preloader_degas.bin` (`ab_suffix: %s, ab_retry: %d`) rely on `misc` (`boot_ctrl`) to pick `_a` vs `_b`.

3. **`DA_BR.bin` AArch64 Disassembly (`capstone 5.0.7`, `reg2 @ 0x40000000`, `file 0xc0db4`):**
   - Located `cmd_flash_all` string xref at VA `0x400053a0` (`file 0xc6154`) and `cmd_flash_update` xref at VA `0x40005e40` (`file 0xc6bf4`).
   - Auditing all resolved strings and control flow across `0x40005370..0x40006ea0`: `DA_BR.bin` writes **only** the `flash_list` partitions supplied by the host tool (`SPFT`/`Phoenix`) plus `PGPT`/`SGPT` if layout changed. **`DA_BR.bin` contains zero internal writes/resets to `misc` or `boot_ctrl` inside `cmd_flash_all` / `cmd_flash_update`**.

---

## 3. Practical Priority for Restock

1. **Best (`#1`):** Flash **both slots (`_a` + `_b`)** if `Phoenix Service Tool` (`Default Slot` OFF) exposes `_a` + `_b` / `Both` or manual partition mapping, OR clear/flash `misc` (`misc.img`, `4,096` B `0x00`) alongside `_a` so `boot_ctrl` resets cleanly to `_a`.
2. **Next Best (`#2`):** If `Phoenix` lets `Default Slot` OFF target **Slot `_b`**, flash the active **`_b`** slot (`+ preloader_a/b`, `super`, `userdata`) so existing `boot_ctrl -> _b` immediately boots clean `OS3.0.305.0`.
3. **Worst / Avoid (`#3`):** Flashing `_a` only *without* knowing whether Phoenix resets `misc` / switches slot when `Default Slot` is ON — must be visually checked in Phoenix UI (`Default Slot` OFF + `Service`/`Utility` tabs) with phone disconnected (`0` credits) before flashing.
