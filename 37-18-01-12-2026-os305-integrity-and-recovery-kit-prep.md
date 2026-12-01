# Full `OS3.0.305.0` & `ENG` Integrity Verification, Archive Audit & Staged Recovery Kit

- **Date:** 2026-12-01 (18:37 local time)
- **Device:** Xiaomi 14T (`degas`, MediaTek `MT6897` / `0x1203`, `0xD8=0xE7`)
- **Stage:** Unplugged preparation & integrity validation while awaiting `Phoenix Service Tool v10.6.0` `Xiaomi MTK V6 New Sec` (`10` credits)

---

## 1. Complete `OS3.0.305.0.WNEMIXM` & `FACTORY-DEGAS-0801` Checksum Verification (`Executed`)

Verified every factory image in `D:\PortWork\stock\degas305\degas_global_images_OS3.0.305.0.WNEMIXM_16.0\images\` and `D:\PortWork\stock\degas305\images\` against Xiaomi's own `scatter_checksum.xml` (`ADD u32` dword-sum), `crclist.txt` (`zlib.crc32`), and `sparsecrclist.txt` (exact sparse-split CRC32 matching `flash_gen_crc_list.py` / `128 MiB` `MAX_DOWNLOAD_SIZE`):

| Package / Manifest | Algorithm | Scope Verified | Result |
| :--- | :--- | :--- | :--- |
| **`OS3.0.305.0` `scatter_checksum.xml`** | `ADD` (`uint32` LE sum mod `2^32`) | All `36` entries (`preloader_degas.bin`, `vbmeta*`, `lk`, `tee`, `logo.bin`, `efuse.img`, `modem`, `super.img` `8.85` GB, `userdata.img` `1.70` GB, etc.) | **`PASS 36/36, FAIL 0`** |
| **`OS3.0.305.0` `crclist.txt`** | `zlib.crc32` | All `28` non-sparse entries (`preloader1/2`, `lk_a`, `tee_a`, `logo_a`, `boot_a`, `vendor_boot_a`, etc.) | **`PASS 28/28, FAIL 0`** |
| **`OS3.0.305.0` `sparsecrclist.txt`** | `flash_gen_crc_list.py` sparse `128 MiB` split (`0xCAC1`/`0xCAC2`/`0xCAC3`) | `super.img` (`67` chunks) + `userdata.img` (`13` chunks) | **`super 67/67`, `userdata 13/13` EXACT** |
| **`ENG` (`FACTORY-DEGAS-0801`) `scatter_checksum.xml`** | `ADD` (`uint32` LE sum mod `2^32`) | All `36` entries (`preloader_degas.bin`, `lk.img`, `tee.img`, `super.img`, etc.) | **`PASS 36/36, FAIL 0`** |

- **`OS3.0.305.0` `misc.txt` metadata:** `device=degas`, `build_number=OS3.0.305.0.WNEMIXM`, `userdata_version=20260916.0000.00`, `custom_bulid_number=degas.mi.1.1.0125`.
- **`Downloads` duplicate `OS3.0.305.0` `DA_BR.bin`:** Verified byte-for-byte identical to `D:\PortWork\stock\degas305\...\DA_BR.bin` (`8a3ea1c154fae38b...`).

---

## 2. Remaining Download Tools & Archive Audit (`Executed`)

- **`AuthFlashTool_v1.3_release` (`C:\AuthFlash\AuthFlashTool.exe` & `Downloads\AuthFlashTool_v1.3_release\`):**
  - Both copies are identical (`30,669,824` B, `sha256[:16]: 4d3e48d2666612b7`, `VMProtectSDK32.dll` + `MetaCore.dll` `14,207,488` B `31efb06ff9f404c2` + `QMSL_MSVC10R.dll` + `libcurl.dll`).
  - Plain ASCII inspection of `MetaCore.dll` shows **`0` matches** for `degas`, `MT6897`, `sla_ex`, `rnd_socid`, `New Sec`, or `Xiaomi` (server/account-backed auth remains required regardless).
- **`DA FILES MTK 2025 v13.rar` (`1,975,710,372` B, `sha256: e0800c4d093836175af7601d6d5ea9cf97585dd30156264cc9f052b48d1cb753`):**
  - Encrypted RAR5 file headers (`7z l -p-` -> `Cannot open encrypted archive`). Common generic archive passwords (`123`, `softwarecrackguru`, `bypassfrpfiles.com`) did not unlock it; requires the original uploader password. Even if unpacked later, no unsigned/unauthenticated DA binary inside a third-party DA pack can clear `MT6897` pre-DA `0xE3` SLA (`0x1D0D`).

---

## 3. Staged Recovery Bundle & `USBPcap` Capture Preparation (`Executed`)

Added [`tools/brom_probe/prepare_recovery_kit.py`](tools/brom_probe/prepare_recovery_kit.py) with built-in `--self-test`, `--verify`, `--usbpcap-plan`, and `--stage`:

1. **`--verify` (`PASS`):** Validated sizes and SHA-256 checksums across all `8` core recovery artifacts plus `logo_b.img` prefix alignment against `OS3.0.305.0/images/logo.bin` (`true`).
2. **`--stage D:\PortWork\degas_recovery_ready` (`PASS`, outside git repo):** Created a compact `~52 MiB` single-partition staging folder (`single_logo_b\`) with verified copies of:
   - `logo_b.img` (`50,331,648` B, `sha256: 6547a3076f44c258e85aded5dae49a0740a0d180c3574ceb85ff58e94eaa604c`)
   - `MT6897_Android_scatter.xml` (`147,785` B, `sha256: e82b31926b84e17971efd5464e955cb1778c932fc2adc2f6b690fb4ff4aab871`)
   - `download_agent\{DA_BR.bin, flash.xml, flash.xsd}` (`OS3.0.305.0`)
   - `RECOVERY_CHECKLIST.txt` and `CAPTURE_USB_FOR_PHOENIX.ps1` (targeting `C:\Program Files\USBPcap\USBPcapCMD.exe` across detected `ROOT_HUB30` instances `USBPcap1..4` for `usbpcap_urb_audit.py --decode`).

> **Note:** Live Phoenix server availability monitoring / Telegram notification watcher is intentionally deferred per user request until after offline prep.
