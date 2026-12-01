# Forensics of `ZZZ_BAD_do_not_flash.img` (`/dev/block/sdc78` / `logo_b`) vs BROM `0E8D:0003` (`degas`)

**Date / Time:** 2026-12-01 13:36 (local time, `36-13-01-12-2026`)
**Scope:** Cross-checking the archived Nov 13, 2026 `logo_b` incident artifacts (`logo_b.img`, `ZZZ_BAD_do_not_flash.img`, `logo_b.safe.img`, `degas_logo_only_scatter.txt`, `mtk_target*.log`) against `MT6897_Android_scatter.xml`, `preloader_degas.bin`, and `lk.img`.

---

## 1. Scatter & File Forensics (`Observed`)

1. **`/dev/block/sdc78` = `logo_b` Exact Match:**
   Counting non-header `UFS_LU2` entries in `OS3.0.305.0` `MT6897_Android_scatter.xml` confirms `sdc78` maps directly to **`logo_b`** (`start=0x77400000`, `size=0x3000000` = `50,331,648` B, between `sdc77: pvmfw_b` and `sdc79: tee_b`).
2. **Comparison of Archived `logo-backup` Artifacts (`2026-11-13`):**

| File | Timestamp | Size (B) | `MTK` `dsize` | Entry `[0]` / `[1]` Len | `cert1`/`cert2` (`0x58881688`) |
| --- | --- | --- | --- | --- | --- |
| `logo_b.img` (stock dump) | `13:01:15` | `50,331,648` | `0x34df8c` (`3,465,100`) | `40,050` / `41,079` | **Present** (`0x34e18c..0x34f035`) |
| `ZZZ_BAD_do_not_flash.img` | `13:02:01` | `50,331,648` | `0x3613c3` (`3,544,003`) | `80,016` / `80,016` | **WIPED (all `0x00`)** |
| `logo_b.safe.img` | `14:00:14` | `50,331,648` | `0x34df8c` (`3,465,100`) | `40,050` / `41,079` | **Present** (`0x34e18c..0x34f035`) |

- In `ZZZ_BAD_do_not_flash.img`, all 61 zlib streams are structurally ordered and valid zlib headers (`0x78`), so the structural break is specifically: (a) **`cert1`/`cert2` MTK Verified Boot footer was zeroed out**, and (b) `entry[0]`/`entry[1]` expanded (`40050/41079` -> `80016` B, `+78,903` B total).
- Immediately afterward (`2026-11-13`), `mtk_target3.log` shows the bricked phone already enumerating at `0xe8d:0x3` (`COM4`), while `degas_logo_only_scatter.txt` (`13:47:13`) and `logo_b.safe.img` (`14:00:14`) were generated for recovery.

---

## 2. How Writing Only `/dev/block/sdc78` (`logo_b`) Left Only `BROM` (`Reasoned`)

1. **`dd` to `/dev/block/sdc78` did NOT overwrite `GPT` or `UFS_LU0/LU1`:**
   A size-exact (`50,331,648` B) write to `sdc78` stays strictly inside `0x77400000..0x7a400000` on `UFS_LU2`, leaving `PGPT`/`SGPT`, `preloader_a` (`UFS_LU0`), and `preloader_b` (`UFS_LU1`) untouched by the write itself.
2. **Why `Preloader` (`PID_2000`) is Not Seen & Why Device Drops to `BROM` (`0E8D:0003`, `F0: 102B 0000`):**
   - **Pre-USB crash / WDT / `ab_bootcheck` -> `Force brom` or Boot LUN mismatch:**
     In normal boots without download trap, `Preloader` hands off to `LK` in milliseconds without enumerating `PID_2000`. In `lk.img` (`LK_AUTH_IMG_AUTH_FAIL`, `cert1`/`cert2`, `mt_lk_set_logo_offset`), missing `cert1` or oversized splash entry (`80016` B) on active slot `_b` triggers boot failure before display/fastboot comes up.
   - Repeated crash/WDT resets or `avb bootcontrol` retry exhaustion (`no valid slot!` / `rollback_slot` in `preloader_degas.bin`) can either switch the active boot slot / UFS Boot LUN (`UFS_LU0` <-> `UFS_LU1` where `preloader_b` may fail validation or be empty/mismatched) or leave a persistent download/PMIC fault state trapping cold boot inside hardware mask BROM (`F0: 102B 0000`).
3. **Practical Takeaway:**
   Because the brick originated deterministically from `ZZZ_BAD_do_not_flash.img` on `sdc78` rather than physical damage or erasing `UFS_LU0`, UFS hardware health is strongly favored, and restoring stock `OS3.0.305.0` (including `preloader_a`/`b` and `logo_a`/`b`) once `Xiaomi MTK V6 New Sec` returns online should recover the device cleanly.
