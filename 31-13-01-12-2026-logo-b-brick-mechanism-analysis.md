# How Failed `logo_b` Flashing Leaves `degas` (`MT6897`) in Mask BROM (`0E8D:0003`)

**Date / Time:** 2026-12-01 13:31 (local time, `31-13-01-12-2026`)
**Scope:** Architectural root-cause analysis using `OS3.0.305.0` `MT6897_Android_scatter.xml`, `preloader_degas.bin`, and `lk.img` explaining why an unsuccessful `logo_b` flash resulted in `BROM`-only (`F0: 102B 0000`) and why this indicates software/boot-chain corruption rather than dead UFS silicon.

---

## 1. Scatter & Boot Partition Layout (`Observed`)

From `degas_global_images_OS3.0.305.0.WNEMIXM_16.0/images/MT6897_Android_scatter.xml`:

| Entry | Partition | Region | Start | Size | Neighbor / Notes |
| --- | --- | --- | --- | --- | --- |
| `97` | `preloader_a` | `UFS_LU0` | `0x0` | `0x100000` | Primary UFS Boot LUN (`BOOT1`) |
| `98` | `preloader_b` | `UFS_LU1` | `0x0` | `0x100000` | Secondary UFS Boot LUN (`BOOT2`) |
| `146` | `logo_a` | `UFS_LU2` | `0x4a900000` | `0x3700000` (`55 MiB`) | `logo.bin` |
| `176` | `pvmfw_b` | `UFS_LU2` | `0x77000000` | `0x400000` | Immediately precedes `logo_b` |
| `177` | `logo_b` | `UFS_LU2` | `0x77400000` | `0x3000000` (`48 MiB`) | **7 MiB smaller than `logo_a`**; `file=NONE` |
| `178` | `tee_b` | `UFS_LU2` | `0x7a400000` | `0xc00000` (`12 MiB`) | TrustZone / ATF TEE immediately after `logo_b` |

Additional `OS3.0.305.0` `preloader_degas.bin` & `lk.img` strings observed:
- `preloader_degas.bin`: `platform/common/bootctrl/ab_bootcheck.c` (`0x0832f3`), `Clear UFS_LU_BOOT1 write protect fail` (`0x089c27`), `Clear UFS_LU_BOOT2 write protect fail` (`0x090b2f`), `avb bootcontrol slots: priority = %d,%d, retry = %d, %d` (`0x087199`), `rollback_slot fail` (`0x0842ba`), `no valid slot! boot_mode: %d` (`0x0827d6`), `platform/mt6897/src/security/sec.c` -> `"logo"` (`0x089af5`), `security_tee_sig` (`0x083eb8`).
- `lk.img`: `[Run-Time] first time blow Disable_BROM_CMD` (`0x0b1df0`) — confirming `0E8D:0003` was *not* permanently disabled on this board.

---

## 2. Mechanisms Explaining `logo_b` Flash -> BROM-Only (`Reasoned`)

1. **Active Slot / UFS Boot LUN Mismatch (`UFS_LU0` vs `UFS_LU1`):**
   Switching active slots or failing boot tries (`ab_bootcheck.c` / UFS Boot LUN selection between `BOOT1`/`LU0` and `BOOT2`/`LU1`) can point BootROM to `preloader_b` (`UFS_LU1`), which if empty, outdated, or corrupted causes cold-boot `F0: 102B 0000` directly into `0E8D:0003`.
2. **Wrong LUN / Offset / Interrupted Write:**
   Flashing with a mismatched scatter/LUN or interrupted transfer can corrupt `GPT`, `boot_para`/`misc`, or `preloader_a`/`preloader_b` at `0x0`, or overrun `logo_b`'s `48 MiB` boundary (`0x77400000`) into **`tee_b`** (`0x7a400000`), causing pre-USB early Preloader/TEE boot failure or slot exhaustion (`no valid slot!`).
3. **Why This Points to Recoverable Logic Corruption (Healthy UFS):**
   A hard brick triggered immediately during software flashing (without drops, liquid, or spontaneous freeze) strongly suggests the UFS silicon is physically healthy and ready for `DA_BR.bin` re-provisioning once `0xE3` SLA (`Xiaomi MTK V6 New Sec`) is available.
