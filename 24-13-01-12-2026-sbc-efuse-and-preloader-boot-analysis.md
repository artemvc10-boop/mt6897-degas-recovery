# SBC (`Secure Boot Control`), OTP eFuse & Preloader Boot Block Analysis (`degas` / `MT6897`)

**Date / Time:** 2026-12-01 13:24 (local time, `24-13-01-12-2026`)
**Scope:** Analysis of whether MediaTek `SBC` (`Secure Boot Control`) can be disabled via software or USB/port methods to boot Preloader or bypass `0xE3` SLA on `degas` (`MT6897`, `hw=0x1203`, `0xD8=0xE7`).

---

## 1. Bit-Level Proof of `0xD8 = 0xE7` & Preloader `[EFUSE]` Layout (`Observed`)

From `mtkclient` (`mtk_preloader.py::get_target_config`) and `k4lp` `printgpt_new_auth.log` + Ghidra Preloader string extraction (`duchamp_preloader_2024_payload.bin`, `FUN_02085b38` / `FUN_0207b490`):

1. **`GET_TARGET_CONFIG` (`0xD8`) = `0x000000E7` (`0b1110_0111`):**
   - `0x01`: `SBC` enabled (`True`) — BootROM cryptographically verifies Preloader signature before jumping to Preloader.
   - `0x02`: `SLA` enabled (`True`) — BootROM enforces `0xE3` RSA-2048 signature before accepting `0xD7` (`SEND_DA`).
   - `0x04`: `DAA` enabled (`True`) — BootROM enforces Download Agent signature verification.
   - `0x20`: `Root cert required` (`0x20` bit set).
   - `0x40`: `Mem read auth` (`True`) — blocks unauthenticated legacy memory reads (`0xD0`/`0xD1 -> 0x1D08`).
   - `0x80`: `Mem write auth` (`True`) — blocks unauthenticated legacy memory writes.
2. **OTP Hardware Backing (`[EFUSE]`):**
   In `MT6897` Preloader (`FUN_02085b38`), all security locks map directly to One-Time-Programmable (OTP) eFuses:
   - `[EFUSE] sbc_en`
   - `[EFUSE] sla_en`
   - `[EFUSE] daa_en`
   - `[EFUSE] md1_sbc_en`, `[EFUSE] c2k_sbc_en`

---

## 2. Why `SBC` Cannot Be Disabled to Bypass `0xE3` SLA (`Reasoned` + `Observed`)

1. **Irreversible Physical OTP Fuses:** Once `sbc_en`, `sla_en`, `daa_en`, and the OEM root public key hash are blown at the factory (`0xE7`), eFuse bits (`1`) **cannot** be cleared back to `0` via USB commands, `efuse.img`, scatter edits, or Preloader patches (`efuse` provisioning can only blow unblown `0 -> 1` bits).
2. **Why Preloader Fails to Boot (`F0: 102B 0000`):**
   - BootROM (`0E8D:0003`) attempts to read/verify Preloader from UFS (`F0: 102B 0000`, `V0: 0000 0000 [0001]`).
   - When the UFS boot LUN lacks a valid Xiaomi-signed Preloader (or UFS init/verification fails, or a hardware force-BROM condition exists), `degas` halts inside mask BootROM before Preloader ever executes (`0` `PID_2000` / `PID_D00D` across 60s `40ms` button-combo watch).
3. **Why Disabling Downstream `SBC` Still Requires BROM `0xE3` First:**
   - Downstream `Preloader -> LK / bl2_ext` tools (such as `R0rt1z2/fenrir`, which patches/targets `Preloader` when `seccfg` or Preloader execution is already available) only apply **after** Preloader runs in SRAM.
   - Here, mask BootROM runs **before** Preloader and **before** any DA upload (`0xD7 -> 0x1D0D`). All known unauthenticated BootROM read primitives (`0xD0`/`0xD1 -> 0x1D08`, `0xDA -> 0x1D1A` non-zero) are already locked in `0x1203` silicon, and no public `MT6897` BootROM code-execution exploit exists.

---

## 3. Legitimate Non-Exploit Paths Remaining (`Reasoned`)

1. **Authorized Server SLA (`0xE3`):** Official ASC account or `Phoenix Service Tool` (`Xiaomi MTK V6 New Sec` once back online) to flash stock `OS3.0.305.0` (which already carries Xiaomi's valid `SBC`-signed `preloader_degas.bin`).
2. **Hardware UFS / Board-Level Recovery (Offline / Bench):** Physical inspection of UFS power/lines or direct UFS chip-off / ISP programmer (`EasyJTAG` / `UFI` / `Medusa Pro II`) to inspect/restore UFS boot LUN (`preloader_degas.bin` from `OS3.0.305.0`) if UFS storage or boot partition corruption caused `F0: 102B 0000` — note that stock `OS3.0.305.0` Preloader itself still enforces OEM signing for flashing/booting unless the rest of LUN0/A-B firmware is intact.
