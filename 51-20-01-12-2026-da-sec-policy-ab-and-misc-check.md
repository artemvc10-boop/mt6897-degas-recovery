# `DA_BR.bin` `SEC_POLICY` Disassembly, Image Cert Audit, and `_a`/`_b` vs `misc` Rules (`OS3.0.305.0`)

**Timestamp (local):** `51-20-01-12-2026` (`2026-12-01 20:51 +07:00`)  
**Target Firmware:** `degas_global_images_OS3.0.305.0.WNEMIXM_16.0` (`MT6897` / Xiaomi 14T)  
**Target Binary:** `images/download_agent/DA_BR.bin` (`1,240,020` bytes / `0x12ebd4`, Region 2 file offset `0x0c0db4`, size `0x06de20`, load VA `0x40000000`, AArch64)  
**Goal:** Verify from disassembly and stock images why `Phoenix Service Tool v10.6.0` lists only `_a` partitions (+ `preloader_a/b`), whether stock `DA_BR.bin` accepts flashing genuine signed `OS3.0.305.0` images onto `_b` slots, and whether `misc` can be overwritten or erased to force a slot switch.

---

## 1. Static `g_policy_map` Security Policy Table in `DA_BR.bin`

Capstone disassembly of Region 2 (`0x40035960..0x40035f80`, `/flash/sec_policy_wrapper2.c`) recovered the full policy lookup pipeline:

1. `get_policy_index` (`0x40035a48`) iterates over `52` fixed `0x40`-byte structs (`idx = 0..51`, `cmp x19, #0x34`) starting at VA `0x4006c148`.
2. If no alias matches (`[x21-0x18]`, `[x21-0x10]`, `[x21-0x08]`, `[x21+0x00]`), DA logs `[SEC_POLICY] reached the end, use default policy` (`0x40035ac8`) and falls back to **`idx = 0` (`"default"`)**.
3. `0x40035bd4` queries `sboot_state` (`0x4003dc0c`) and `lock_state` (`0x4003ea7c`), selecting one of four per-row state bytes (`+0x28..+0x2b`). For a fused Secure Boot + locked device (`sboot = 1`, `lock != 3`), byte **`+0x2a`** (`sboot_lk`) is active:
   - Bit `2` (`ubfx w0, w0, #2, #1` at `0x40035bbc`): `hash_binding`
   - Bit `1` (`ubfx w0, w0, #1, #1` at `0x40035d10`): `img_auth_required`
   - Bit `0` (`and w0, w0, #1` at `0x40035d28`): `dl_forbidden`

Verified rows in `g_policy_map` (`0x4006c148`, `sec_num = 0` for all `idx = 0..50`) under `sboot_lk` (`+0x2a`):

| Row | Partition Names in Table | `sboot_lk` Byte | Flags `(hb, auth, forbid)` | Effect on Locked `degas` |
| --- | --- | --- | --- | --- |
| `[0]` | `default` | `0x02` | `(0, 1, 0)` | Signature required for all unlisted partitions (including `misc`, `lk_a/b`, `logo_a/b`, `tee_a/b`, `scp_a/b`, `gz_a/b`, `dpm_a/b`, `spmfw_a/b`, `ccu_a/b`, `vcp_a/b`, `sspm_a/b`, `mcupm_a/b`, `gpueb_a/b`, `apusys_a/b`, `mvpu_algo_a/b`, `audio_dsp_a/b`, `pi_img_a/b`, `connsys_*_a/b`) |
| `[1]` | `preloader` | `0x02` | `(0, 1, 0)` | Special-cased by `is_preloader` helper `0x40035444` (`preloader`, `preloader_a`, `preloader_b`, `preloader_backup`) skipping external `.sig` XML check; also carries `hash=fdd62730afd983f367b267037d1668c164ab51568485ba305621cc28d6268d96` |
| `[2]`, `[3]` | `lk`, `logo` | `0x02` | `(0, 1, 0)` | `_a`/`_b` suffixed variants hit `[0] default` with identical `0x02` (`auth=1`) |
| `[4..6]`, `[8..11]` | `boot`/`_a`/`_b`, `init_boot`/`_a`/`_b`, `vendor_boot`/`_a`/`_b`, `system`/`_a`/`_b`, `vendor`/`_a`/`_b`, `odm`/`_a`/`_b`, `vbmeta`/`_a`/`_b` | `0x00` | `(0, 0, 0)` | DA skips MTK image cert check (verified by AVB at boot) |
| `[19]`, `[20]`, `[38]`, `[39]` | `modem`/`_a`/`_b`, `modem_1`/`_a`/`_b`, `odmdtbo`/`_a`/`_b`, `dtbo`/`_a`/`_b` | `0x02` | `(0, 1, 0)` | Both `_a` and `_b` require embedded MTK signature |
| `[18]`, `[40..48]`, `[50]` | `userdata`, `persistent`/`_a`/`_b`, `vbmeta_system`/`_a`/`_b`, `vbmeta_vendor`/`_a`/`_b`, `super`/`_a`/`_b`, `mcf1`/`_a`/`_b`, `mcf2`/`_a`/`_b`, `mcf_ota`/`_a`/`_b`, `rootfs`/`_a`/`_b`, `countrycode`/`_a`/`_b`, `rescue` | `0x00` | `(0, 0, 0)` | DA skips MTK image cert check; `_a` and `_b` share identical flags |

---

## 2. Why `misc` Cannot Be Flashed Unsigned or Erased Under `DA_BR.bin`

1. **`misc` hits `[0] default` (`img_auth_required = 1`):** `misc` does not appear anywhere in `g_policy_map[0..50]`.
2. **Unsigned `misc.img` write rejected:** Stock `OS3.0.305.0/images/misc.img` is `4,096` all-zero bytes (`0x00000000`) with no MTK header or certificate. In `security_check` (`0x40038450` -> `0x4004104c` -> `0x4004d6a8`), `img_auth_required = 1` requires a recognized signed header (`0x58881688`, `ANDROID`, or `0x1eabb7d7` `dtbo`) + embedded/external `cert1`/`cert2` (`0x400389cc` -> `Security deny [%s] Signature(Entity) invalid[0x%x].`).
3. **`misc` erase also blocked:** Disassembly of `cmd_erase_partition` (`0x40004338..0x40004558`) shows the check loop (`0x40004468..0x40004498`) calls `get_sec_policy` (`0x40035da4`) and branches to `0x40004544` (`Security deny for [%s].`, return `0xc0010001`) if **any** of `dl_forbidden` (`[sp,#0x23]`), `img_auth_required` (`[sp,#0x22]`), or `hash_binding` (`[sp,#0x21]`) equals `1`. Thus `CMD:ERASE-PARTITION` rejects erasing `misc`.
4. **No DA-level slot command exists:** Scanning Region 2 yielded `34` `CMD:*` strings (`CMD:FLASH-ALL`, `CMD:FLASH-UPDATE`, `CMD:WRITE-PARTITION`, `CMD:WRITE-PARTITIONS`, `CMD:ERASE-PARTITION`, `CMD:ERASE-FLASH`, `CMD:WRITE-FLASH`, etc.) and `0` matches anywhere in `DA_BR.bin` for `boot_ctrl`, `set_active`, `active_slot`, `slot_suffix`, `scatter_checksum`, or `crclist`. Meanwhile, `preloader_degas.bin` executes `ab_ota_boot_check @EARLY_PARTITION_ACCESS` (`0x082deb`) and reads `avb bootcontrol slots: priority = %d,%d, retry = %d, %d` (`0x087199`) directly at power-on.

---

## 3. Why Flashing `_b` Partitions with Genuine `OS3.0.305.0` Images Is Accepted by `DA_BR.bin`

1. **Identical policy for `_a` and `_b`:** Every `_b` partition either shares the exact explicit row (`[4..6]`, `[11]`, `[19..20]`, `[38..48]`) or shares `[0] default` (`0x02`) alongside its `_a` counterpart.
2. **Embedded slot-agnostic `cert1`/`cert2` in stock images:** Auditing every `.img`/`.bin` in `OS3.0.305.0/images/` confirmed zero `.sig` files on disk. Instead:
   - All `21` `0x58881688` images (`apusys.img`, `audio_dsp.img`, `ccu.img`, `connsys_*.img`, `dpm.img`, `efuse.img`, `gpueb.img`, `gz.img`, `lk.img`, `logo.bin`, `mcupm.img`, `modem.img`, `mvpu_algo.img`, `pi_img.img`, `scp.img`, `spmfw.img`, `sspm.img`, `tee.img`, `vcp.img`) carry embedded `0x58891689` extended `512`-byte headers + `cert1` (`0x6c5` B) and `cert2` (`0x3d6` B) with slot-agnostic internal image names (`'logo'`, `'lk'`, `'atf'`, `'md1rom'`, `'spmfw'`, etc.).
   - `dtbo.img` (`0xd7b7ab1e`, `total_sz = 0x159d1`) passes `0x4004d774` (`type = 3`, `'dtbo'`) and appends `0x58881688` `cert1` at `0x159e0`, `cert2` at `0x162b0`, plus `AVB0` at `0x17000` (`AVBf` at `0x7fffc0`).
3. **`sw_id_verify` (`0x4003fd7c`) does not bind `_a` vs `_b`:** Disassembly of `0x4004104c` -> `0x4003fd7c` shows `sw_id_verify` looks up `get_policy_index(part_name)` and compares the cert `sw_id` against `g_policy_map[idx].sec_num` (`0` for both `_a` and `_b` rows), while SHA-256 verification (`0x40045e8c` / `0x40045680`) hashes only the image body against `cert1`/`cert2`.

---

## 4. `Phoenix v10.6.0` UI Observation & Next `0`-Credit GUI Checks

When the operator loaded stock `OS3.0.305.0/images/` into `Phoenix Service Tool v10.6.0`:
- `Reading Firmware Information... OK` populated only `preloader_a`, `preloader_b`, `vbmeta_a`, ..., `boot_a`, etc. (reflecting `MT6897_Android_scatter.xml`, `scatter_checksum.xml` [`36` entries], and `crclist.txt` [`28` entries], which all omit `_b` except `preloader_b` / `countrycode_b` and omit `misc`).
- On screen, `Select All` was ON (green), **`Default Slot` toggle was ON (green)**, and `Flash Mode` was `Firmware Upgrade`.
- **Strategy conclusion:** Flashing **BOTH slots (`_a` + `_b`) + `preloader_a/b` + `super` + `userdata`** (while leaving `misc` untouched and keeping stock `OS3.0.305.0` `preloader_degas.bin`) is strictly safest: even if `misc` keeps `slot _b` active (`successful_boot = 1`) after reboot, both slots hold identical genuine `OS3.0.305.0` binaries with zero corrupted `logo_b` and zero OTA mismatch.
- **Unverified on Phoenix client (to check by user with phone UNPLUGGED, `0` credits):**
  1. Toggle `Default Slot` OFF (both in `Firmware Upgrade` and `Download Only` mode) to see whether Phoenix itself switches or exposes `_b` partitions.
  2. Check `Flash Mode` dropdown options and inspect `Service`, `Partition Manager`, and `Utility` tabs for any A/B slot toggle or per-partition flash capability before preparing a cloned `_ab` scatter outside `stock`.
