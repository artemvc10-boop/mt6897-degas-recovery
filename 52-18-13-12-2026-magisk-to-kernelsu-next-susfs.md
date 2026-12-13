# 2026-12-13 — Migration from Magisk 31.1 to KernelSU Next + SuSFS (`6.1.138-android14-Wild`) on `degas`

**Date:** 2026-12-13 18:52 (+07:00)  
**Target:** Xiaomi 14T (`degas` / `2406APNFAG`, active slot `_b`, unlocked bootloader `orange`, `ro.boot.flash.locked=0`)  
**Evidence classification:** Observed & Executed live via ADB (`<ADB_SERIAL>`).

---

## 1. Initial Device State (Observed)

- **ROM / Build:** `vivo/degas_global/degas:17/CP2A.260605.016/260919185055:user/release-keys` (Android 17 port)
- **Active slot:** `_b`
- **Stock GKI kernel (`boot_b`, 64 MiB, `HEADER_VER=4`, `KERNEL_FMT=lz4_legacy`, `RAMDISK_SZ=0`):**
  `Linux localhost 6.1.138-android14-11-g44bda9e8f6e9-ab13792638 #1 SMP PREEMPT Wed Jul 16 16:56:31 UTC 2025 aarch64`
- **Existing root (`init_boot_b`, 8 MiB, `HEADER_VER=4`, `RAMDISK_FMT=lz4_legacy`):**
  Magisk `31.1:MAGISKSU` (`com.topjohnwu.magisk`, `magiskboot cpio ramdisk.cpio test` -> `rc=1`).
- **AVB / `vbmeta_b`:** `AVB0` header flags `0x00000003` (`HASHTREE_DISABLED | VERIFICATION_DISABLED`).
- **Custom boot script preserved:** `/data/adb/service.d/degas-doubletap.sh` (`1,286` bytes).

---

## 2. Backup & Image Preparation (Executed)

1. Pulled full backups of `boot_b`, `init_boot_b`, `vbmeta_b`, and `degas-doubletap.sh` to `<LOCAL_BACKUP_DIR>` (never committed).
2. Restored stock `init_boot_b` using `magiskboot cpio ramdisk.cpio restore` (`Restore [.backup/init.xz] -> [init]`, removed `.backup` and `overlay.d`, verified `cpio test rc=0`):
   - `init_boot_b_stock.img` (`8,388,608` B) — SHA-256: `934bc1526a81edce9713622b776c3ee883856a3273b5c11849bb74556fb18fdd`
3. Downloaded WildKernels `r23` GKI 2.0 `6.1.138-android14-2025-06-KernelSU-Next-AnyKernel3.zip` (`Image` `37,755,392` B, banner `Linux version 6.1.138-android14-Wild`, SuSFS built in) and repacked into stock `boot_b` header via `magiskboot`:
   - `boot_b_ksu_susfs.img` (`67,108,864` B, `KERNEL_SZ=17510081`, `KERNEL_FMT=lz4_legacy`) — SHA-256: `69e5ea26f4ca13a5e64ce7ad5ca8771e97f13ca9b5e2555f0c3b166d95beed6d`

---

## 3. Flash, Cleanup & Verification (Executed)

1. Installed `KernelSU_Next_v3.4.2-spoofed_33355-release.apk` (spoofed package name) and uninstalled `com.topjohnwu.magisk`.
2. Flashed both partitions on slot `_b` (`dd ... bs=4M conv=fsync`) and verified exact SHA-256 readback:
   - `/dev/block/by-name/init_boot_b` = `934bc1526a81edce9713622b776c3ee883856a3273b5c11849bb74556fb18fdd` (MATCH)
   - `/dev/block/by-name/boot_b` = `69e5ea26f4ca13a5e64ce7ad5ca8771e97f13ca9b5e2555f0c3b166d95beed6d` (MATCH)
3. Removed `/data/adb/magisk` and `/data/adb/magisk.db*` while preserving `/data/adb/service.d/degas-doubletap.sh`.
4. Staged stealth module ZIPs in `/sdcard/Download/ksu_modules/`:
   - `ksu_module_susfs.zip` (`sidex15/susfs4ksu-module` `v1.5.2+_R28`)
   - `Zygisk-Next-1.5.3.zip` (`Dr-TSNG/ZygiskNext` `v1.5.3`)
   - `Tricky-Store-v1.4.1.zip` (`5ec1cff/TrickyStore` `v1.4.1`)
   - `PlayIntegrityFork-v19.zip` (`osm0sis/PlayIntegrityFork` `v19`)
5. Rebooted cleanly (`sys.boot_completed=1`):
   - `uname -a`: `Linux localhost 6.1.138-android14-Wild #1 SMP PREEMPT Thu Jun  5 04:20:00 UTC 2025 aarch64 Toybox`
   - Unprivileged shell check: `which su` / `which magisk` empty; `/data/adb/ksud` returns `Permission denied` (zero default root exposure).
   - KernelSU Next Manager UI: `Working` / `BUILT-IN (GKI2)` / `v3.4.2 (33553-6)` / `Hybrid` hooks / `SuSFS Supported | v2.4.0 (GKI)`.
