# Strict Pre-Flight Verification of Staged `full_ab_os305` Bundle in `Phoenix v10.6.0`

**Timestamp (local):** `16-21-01-12-2026` (`2026-12-01 21:16 +07:00`)  
**Scope:** End-to-end 1-attempt pre-flight verification of operator-loaded paths in `Phoenix Service Tool v10.6.0`:
- `Loader / DA`: `D:\PortWork\degas_recovery_ready\full_ab_os305\images\download_agent\DA_BR.bin`
- `Firmware`: `D:\PortWork\degas_recovery_ready\full_ab_os305\images`

---

## 1. `Phoenix v10.6.0` UI State Verification (`3` Operator Screenshots)

1. **`Reading Firmware Information... OK`** logged cleanly in Phoenix left console without XML/CRC warnings.
2. **All `64` expected UFS partitions populated and checked (`Select All = ON`):**
   - Top frame: `preloader_a` (`preloader_degas.bin`), `preloader_b` (`preloader_degas.bin`), `vbmeta_a/b`, `vbmeta_system_a/b`, `vbmeta_vendor_a/b`, `modem_a`..`mvpu_algo_a`.
   - Middle frame: `gz_a`..`logo_a`, `efuse`, `modem_b`..`vcp_b`.
   - Bottom frame: `sspm_b`..`tee_b`, **`logo_b -> logo.bin` (`48,0 MB`)**, `super` (`9,00 GB`), `countrycode_a`, `countrycode_b`, `rescue`, `userdata` (`45,00 GB`).
3. **Settings checked:** `Model = Xiaomi 14T (degas)`, `Flash Mode = Download Only`, `Default Slot = ON`, `USB -> Auto = ON`, `Credit = 10` intact, `Xiaomi MTK V6 New Sec` still `OFFLINE`.

---

## 2. Cryptographic, Geometry, Certificate & Sparse Pre-Flight Checks

Running `preflight_verify_full_ab.py` + Android sparse header validation against `stock` `OS3.0.305.0`:

1. **Critical binary parity (hardlinked `SHA-256` exact match with `OS3.0.305.0`):**
   - `DA_BR.bin`: `1,240,020` B, `sha256: 8a3ea1c154fae38b...` (genuine `MTK_DA_v6_2025-07-14`, NOT ENG DA)
   - `preloader_degas.bin`: `750,516` B, `sha256: aa54ab2b6b3d8c98...`
   - `logo.bin`: `3,469,376` B, `sha256: 039f784c174a2b29...`
   - `lk.img`, `tee.img`, `dtbo.img`, `flash.xml`, `flash.xsd`, `PGPT_UFS`, `sparsecrclist.txt`: all exact SHA-256 matches; `44/44` image files present (`scatter_checksum.xml`: `64` entries exact order match; `crclist.txt`: `55` lines).
2. **GPT/XML geometry parity (`97/97` UFS `<partition_index>` rows):**
   - `0` changes to `linear_start_addr`, `physical_start_addr`, `partition_size`, `region`, `storage`, `type`, `boundary_check`, `is_reserved`, `reserve`, `combo_partsize_check`.
   - Strictly `28` `*_b` partitions newly enabled; `misc`, `pgpt`, `sgpt`, `nvram`, `nvdata`, `nvcfg`, `protect1`, `protect2`, `proinfo`, `persist`, `seccfg`, `sec1`, `frp` remain untouched/excluded.
3. **`DA_BR.bin` security policy & cert verification (`64/64` partitions):**
   - All `auth=0` partitions (`boot*`, `vendor_boot*`, `init_boot*`, `vbmeta*`, `super`, `mcf_ota*`, `countrycode*`, `rescue`, `userdata`, `efuse`) bypass DA entity cert checks.
   - `dtbo_a/b` (`0x1eabb7d7` + embedded `cert1`/`cert2`) and all `auth=1` MTK `0x58881688` partitions (`modem*`, `spmfw*`, `audio_dsp*`, `pi_img*`, `dpm*`, `scp*`, `ccu*`, `vcp*`, `sspm*`, `mcupm*`, `gpueb*`, `apusys*`, `mvpu_algo*`, `gz*`, `lk*`, `tee*`, `connsys_*`, `logo*`) embed valid `cert1`/`cert2` + slot-agnostic headers and `<= partition_size`.
4. **Android sparse (`0xed26ff3a` v1.0, `blk=4096`) unsparsed bounds check:**
   - `super.img`: `2,359,296 * 4096 = 9,663,676,416` B (`9.000 GiB`) `<= 9,663,676,416` B (`ok=True`).
   - `rescue.img`: `32,768 * 4096 = 134,217,728` B (`0.125 GiB`) `<= 134,217,728` B (`ok=True`).
   - `userdata.img`: `11,796,480 * 4096 = 48,318,382,080` B (`45.000 GiB`) `<= 48,318,382,080` B (`ok=True`).
5. **`Download Only` safety on previously customized device:** Disassembly of `0x400163b4` confirmed `CMD:WRITE-PARTITIONS` looks up partitions by name against the live device GPT instead of forcing `compare_scatter_file` (`GPT/PMT Changed` error in `Firmware Upgrade`), while leaving `nvram`/`persist`/`proinfo`/`misc` intact.

---

## 3. Mandatory 1-Attempt Launch Guards Before Pressing `FLASH`

1. **Wait for `Xiaomi MTK V6 New Sec : ONLINE`** in Telegram watcher / Phoenix console.
2. **Pause Telegram watcher (`Пауза` in bot or stop `RUN_PHOENIX_WATCHER.ps1`) BEFORE clicking `FLASH`:** prevents background `120s` `SendInput` auto-clicks on `Account` `(985, 36)` from stealing focus or re-querying Phoenix server state mid-flash.
3. **Ensure exclusive `COM8` access:** no `watch_degas_usb.py`, `probe_brom_readonly.py`, or `SP Flash Tool` running; use the verified rear motherboard USB port (`Port_#0008.Hub_#0004`, `USBPcap4`).
4. **Optional passive capture:** start `D:\PortWork\degas_recovery_ready\CAPTURE_USB_FOR_PHOENIX.ps1` as Administrator -> press `Enter` (`USBPcap4`), click `FLASH`, plug powered-off phone cleanly once, and press `Ctrl+C` in `USBPcap4` only after Phoenix finishes.
