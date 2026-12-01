# `Phoenix Service Tool v10.6.0` UI Tabs, `Default Slot`, `Partition Manager`, and `OS3.0.305.0` `_a`/`_b` Scatter Audit

**Timestamp (local):** `58-20-01-12-2026` (`2026-12-01 20:58 +07:00`)  
**Tool Inspected:** `Phoenix Service Tool [ Version 10.6.0 ]` (`9` operator UI screenshots, device disconnected, `10` credits untouched, `Xiaomi MTK V6 New Sec` `OFFLINE`)  
**Firmware Config:** `degas_global_images_OS3.0.305.0.WNEMIXM_16.0/images/MT6897_Android_scatter.xml`

---

## 1. Observed Behavior Across All `Phoenix v10.6.0` UI Tabs

| UI Screen / Control | Observed Controls & Output | A/B Slot / `_b` Support |
| --- | --- | --- |
| `Flash` (`Default Slot = OFF`, `Download Only`) | Top rows: `preloader_a`, `preloader_b`, `vbmeta_a`..`boot_a`. | Toggling `Default Slot` OFF does **not** switch `_a` to `_b` or display `_b` slots. |
| `Flash` (`Default Slot = ON`, `Download Only`) | Bottom rows: `sspm_a`..`logo_a`, `efuse`, `super`, `countrycode_a`, `countrycode_b`, `rescue`, `userdata`. | Only `preloader_b` and `countrycode_b` appear as `_b`; remaining `28` `_b` partitions + `misc` are omitted. |
| `Flash Mode` dropdown | `Download Only`, `Firmware Upgrade`, `Format All + Download`. | No slot selection mode (`Format All + Download` must be avoided). |
| `Service` (`Xiaomi 14T (degas)`) | `Reset FRP [ QCOM / MTK ]`, `Reset Mi Acc [ QCOM / MTK ]`, `Factory Reset [ QCOM / MTK ]`, `Flash ENG Preloader [ MTK ]`, `Fix Dm Verity Corruption`. | No `Set Active Slot` / `Switch A/B` action. |
| `Fastboot` | `Read Info [ Fastboot Mode ]`, `Fastboot To EDL`, `UBL Serenity/Arctic/Klein ( WW )`, `Reset FRP [ SPD ]`. | Requires Fastboot (unused for `0E8D:0003` BROM). `Model` switched to `# Auto Model`. |
| `Mi Assistant` | `Read Info`, `Factory Reset + FRP`, `Factory Reset`. | Requires Mi Assistant Recovery. `Model` = `# Auto Model`. |
| `EFS` | `Backup EFS / NV [ QCOM / MTK ]`, `Restore EFS / NV [ QCOM / MTK ]`, `Reset EFS / NV [ QCOM / MTK ]`. | NV/EFS only (do not touch NV/EFS). `Model` = `# Select Model`. |
| `Partition Manager` | Empty table (`Partition \| File Size \| File Location`), `Select All` toggle, buttons `Read`, `Write`, `Erase`, `Load`. | `Load` accepts offline partition/scatter list (`0` credits); `Read` requires live BROM/DA session. `Model` = `# Select Model`. |
| `Utility` | `Xiaomi Cloud Unlock`, `Xiaomi Premium Checker`, `Find Device Check`. | Account/IMEI checks only. `Model` = `# Auto Model`. |

**Critical UI note:** Switching tabs away from `Flash`/`Service` caused `Setting -> Model` to display `# Auto Model` or `# Select Model`; before any live flash, re-confirm `Model = Xiaomi 14T (degas)`.

---

## 2. `OS3.0.305.0` Scatter `_a`/`_b` Inventory Check

Inspecting `MT6897_Android_scatter.xml` (`storage_type` `EMMC`: `97` partitions; `UFS`: `97` partitions; `72` total `<is_download>true</is_download>` across the two blocks -> `36` per profile):
- Every one of the **`28`** `_a` downloaded partitions (`vbmeta`, `vbmeta_system`, `vbmeta_vendor`, `modem`, `spmfw`, `mcf_ota`, `audio_dsp`, `pi_img`, `dpm`, `scp`, `ccu`, `vcp`, `sspm`, `mcupm`, `gpueb`, `apusys`, `mvpu_algo`, `gz`, `lk`, `boot`, `vendor_boot`, `init_boot`, `dtbo`, `tee`, `connsys_bt`, `connsys_wifi`, `connsys_gnss`, `logo`) already has an exact `_b` sibling row (`missing_b_for_a: 0`) set to `is_download=false / file_name=NONE`.

---

## 3. Practical Paths Forward (`0`-Credit Offline Checks Remaining)

Because `Phoenix v10.6.0` exposes neither a built-in A/B switcher nor `_b` checkboxes from stock `MT6897_Android_scatter.xml`:
1. **`Partition Manager -> Load` check (offline, `0` credits):** Test clicking `Load` on `D:\PortWork\degas_recovery_ready\single_logo_b\MT6897_Android_scatter.xml` (or a generated `_a + _b` scatter) to see whether `Partition Manager` parses custom scatter files offline.
2. **External NTFS-hardlink `_a + _b` ROM folder (if user approves staging):** A cloned `MT6897_Android_scatter.xml` enabling both `_a` and all `28` `_b` partitions (leaving `misc` untouched and keeping stock `preloader_degas.bin`) under `D:\PortWork\degas_recovery_ready\` (with NTFS hardlinks on `D:\` for `0` extra bytes, stock directory untouched) can be tested in `Phoenix -> Firmware` at `0` credits to confirm `Reading Firmware Information... OK` before `Xiaomi MTK V6 New Sec` goes `ONLINE`.
