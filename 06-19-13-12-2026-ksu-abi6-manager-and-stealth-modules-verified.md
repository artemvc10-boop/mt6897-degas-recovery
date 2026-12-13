# 2026-12-13 — KernelSU Next ABI-6 Manager Match & Active Stealth Module Stack on `degas`

**Date:** 2026-12-13 19:06 (+07:00)  
**Target:** Xiaomi 14T (`degas` / `2406APNFAG`, active slot `_b`, Android 17 port)  
**Evidence classification:** Observed & Executed live via ADB (`<ADB_SERIAL>`).

---

## 1. Root Cause of Manager Error Code 1 (Observed)

- WildKernels `r23` GKI kernel shipped KernelSU Next driver `v3.4.2 (33553-6)` (**UAPI/ABI 6**).
- Stable `KernelSU_Next_v3.4.2-spoofed_33355-release.apk` used **ABI 5** (`33355-5`, rejected by kernel as too old).
- Latest `dev` CI build `33764-7` used **ABI 7** (`Kernel update required`).
- Matching CI run `47655699097` (`KernelSU_Next_v3.4.2-405-gb810f4c6-spoofed_33760-release.apk`, **ABI 6**, `33760-6`) resolved the mismatch completely — Superuser and Modules tabs activated with zero warnings.

---

## 2. Module Installation, SuSFS Stealth Config & Verification (Executed)

1. Granted `com.android.shell` root access via KernelSU Next Manager (`ksud 3.4.2-405-gb810f4c6 (uapi: 6)`).
2. Installed all 4 stealth modules via `/data/adb/ksud module install`:
   - `susfs4ksu` (`v2.4.0-R28`) — auto-fetched matching `ksu_susfs` binary for kernel `33553` + `susfs v2.4.0`.
   - `zygisksu` (`Zygisk Next 1.5.3`, `880-22a1bf5-release`).
   - `tricky_store` (`Tricky Store v1.4.1`, `245-72b2e84-release`).
   - `playintegrityfix` (`Play Integrity Fork v19`).
3. Configured `/data/adb/susfs4ksu/config.sh` for stealth:
   - `susfs_log=0`, `spoof_cmdline=1`, `hide_loops=1`, `spoof_uname=1`, `hide_sus_mnts_for_all_or_non_su_procs=1`, `umount_for_zygote_iso_service=1`, `auto_try_umount=1`, `avc_log_spoofing=1`.
   - Spoofed `uname` to exact stock GKI banner: `6.1.138-android14-11-g44bda9e8f6e9-ab13792638` / `#1 SMP PREEMPT Wed Jul 16 16:56:31 UTC 2025`.
4. Rebooted and verified live post-boot state:
   - `uname -a`: `Linux localhost 6.1.138-android14-11-g44bda9e8f6e9-ab13792638 #1 SMP PREEMPT Wed Jul 16 16:56:31 UTC 2025 aarch64 Toybox`
   - `ksu_susfs show version`: `v2.4.0`
   - `susfs4ksu`: `status: ✅ SuS ඞ`
   - `zygisksu`: `[✅zygote, Root: ✅KernelSU (33553), ZL]`
   - Active daemons: `TrickyStore` and `zn-zygisk-companion64 playintegrityfix`.
