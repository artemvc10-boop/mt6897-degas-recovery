# Verified Chronicle of the 2026-11-13 Hardbrick & Partition Preservation Plan (`degas` / `MT6897`)

**Date / Time:** 2026-12-01 13:39 (local time, `39-13-01-12-2026`)
**Scope:** Reconciling the user's archived session screenshots from November 13, 2026 with disk artifacts (`OriginOS7-project/outputs/logo-backup/`) and updating the recovery strategy for `Phoenix Service Tool` (`Xiaomi MTK V6 New Sec`).

---

## 1. Confirmed Nov 13, 2026 Brick Timeline (`Observed`)

Cross-referencing the archived session screenshots against `OriginOS7-project/outputs/logo-backup/` and `tools/mtk_target*.log`:

1. **Initial device state before brick:**
   - Unlocked bootloader, active slot **`_b`** marked `successful` (preventing automatic A/B rollback to `_a`).
   - Running an `OriginOS 7 v28` port (`super` / DSU workspace on host).
2. **Pre-flash dump (`13:01:14–13:01:15`):**
   - `logo_a.img` (`57,671,680` B) and **`logo_b.img`** (`50,331,648` B) were backed up cleanly.
   - Full verified SHA-256 of [`logo_b.img`](file:///D:/PortWork/OriginOS7-project/outputs/logo-backup/logo_b.img): `6547a3076f44c258e85aded5dae49a0740a0d180c3574ceb85ff58e94eaa604c` (matches screenshot reference `6547a307...eaa604c` and `0x3000000` `/dev/block/sdc78` in `MT6897_Android_scatter.xml`).
3. **Flashed bad image (`13:02:01`):**
   - Custom splash build [`ZZZ_BAD_do_not_flash.img`](file:///D:/PortWork/OriginOS7-project/outputs/logo-backup/ZZZ_BAD_do_not_flash.img) (`50,331,648` B, SHA-256 `f6f3c447...60d220c9`, `entry[0]`/`entry[1]` = `80,016` B, **`cert1`/`cert2` footer stripped/zeroed**) was written via `dd` exclusively to **`/dev/block/sdc78` (`logo_b`)** with readback SHA-256 verification.
4. **Immediate post-reboot behavior (`2026-11-13`):**
   - Black screen; no `ADB`, no `Fastboot` (`18D1:D00D`), and no automatic slot fallback to `_a`.
   - Holding Power produced a ~5s USB connect/disconnect cycle on Windows (`COM4`, `VID_0E8D&PID_0003` captured in `mtk_target3.log`).
   - Subsequent attempts with `Preloader` mode ("Power only, no volume keys") never enumerated `PID_2000`, consistent with our `OS3.0.305.0` `preloader_degas.bin` disassembly showing retail HyperOS Preloader strips `A0 0A 50 05` `Preloader VCOM` and routes download mode straight to hardware BootROM (`0E8D:0003`).

---

## 2. Diagnostic Reconciliation (`Reasoned`)

- **Why `GPT`, `Preloader`, `super`, and `userdata` are likely still intact:**
  `dd` targeted only `/dev/block/sdc78` (`50,331,648` B = exact partition size of `logo_b`). Neither `UFS_LU0` (`preloader_a`), `UFS_LU1` (`preloader_b`), nor `PGPT`/`SGPT` was overwritten by `dd`.
- **Why `watch_degas_usb.py` (`2026-11-30`) shows permanent `0E8D:0003` (`F0: 102B 0000`) even on no-button plug:**
  After ~17 days in black-screen boot-fail state, battery deep discharge (`boot_voltage` / `VBAT` low -> `BROM` fallback), persistent WDT/PMIC boot fault trap, or an `LK` crash before USB init leaves cold-plug enumeration directly in mask BROM `0E8D:0003` (`F0: 102B 0000`).

---

## 3. Critical Recovery Strategy Update for `Phoenix Service Tool` (`MTK V6 New Sec`)

1. **WARNING against `Select All` + `Firmware Upgrade` (`OS3.0.305.0`) if preserving `OriginOS 7` / user data:**
   Full `Firmware Upgrade` overwrites `super`, boot images, and user data.
2. **Single-partition surgical recovery (preferred if preserving system/data):**
   When `Xiaomi MTK V6 New Sec` (`10` credits) returns `ONLINE`:
   - Check Phoenix's **`Partition Manager`** tab first to read live GPT over authorized `DA` and inspect `logo_b`, `preloader`, `super`, and `userdata`.
   - Flash **only `logo_b`** using the verified backup `logo_b.img` (`50,331,648` B, SHA-256 `6547a307...eaa604c`).
   - **Credit warning:** Confirm whether `Partition Manager` consumes all `10` credits per authorized DA session before starting, so credits are not spent on a partial step without writing `logo_b` in the same open DA session.
   - **Do NOT use `degas_logo_only_scatter.txt` unmodified in V6 tools:** it uses legacy V5 YAML syntax (`region: EMMC_USER`, `partition_name: logo`) instead of V6 XML (`region: UFS_LU2`, `partition_name: logo_b`).
3. **Fallback full restore:**
   If system/data preservation is not required or `GPT`/`super` fails to boot after restoring `logo_b.img`, flash stock `OS3.0.305.0` via `MT6897_Android_scatter.xml` (never `Format All`).
