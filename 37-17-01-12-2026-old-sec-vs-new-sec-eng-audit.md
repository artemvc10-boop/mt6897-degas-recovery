# Detailed Audit: Can Engineering (`ENG`) Firmware Flash Bricked `degas` (`MT6897`) via `Xiaomi MTK V6 Old Sec` (`4` Credits)?

- **Date:** 2026-12-01 (17:37 local time)
- **Device:** Xiaomi 14T (`degas`, MediaTek `MT6897` / `0x1203`, `hw_sub=0x8a00`, `hw_ver=0xca00`, `0xD8=0xE7`)
- **Current Device State:** Hard-bricked in Mask BootROM (`VID_0E8D&PID_0003` only, `F0: 102B 0000`, `0` Preloader enumerations)
- **Question Audited:** Whether possessing `FACTORY-DEGAS-0801` ENG firmware (`ENG preloader_degas.bin` + `ENG DA_BR.bin`) enables recovery using **`Xiaomi MTK V6 Old Sec` (`4` credits, `ONLINE`)** instead of **`Xiaomi MTK V6 New Sec` (`10` credits, `OFFLINE`)**, without risking loss of `4` credits (`10 -> 6`).

---

## Verdict: **DO NOT SPEND `4` CREDITS ON `Old Sec`**

Attempting `Xiaomi MTK V6 Old Sec` (`4` credits) with `FACTORY-DEGAS-0801` ENG firmware on a device stuck in `0E8D:0003` Mask BootROM is **high risk and unviable**, and can permanently drop the account balance from `10` credits to `6` credits (locking out `New Sec` which requires `10` credits).

---

## 1. Where the "ENG Firmware = Old Sec" Rumor Comes From vs `degas` Reality (`Observed` + `Executed`)

1. **Case A — Flashed `ENG Preloader` (`0E8D:2000`) vs Dead `0E8D:0003` Mask BROM:**
   - Verified in `FACTORY-DEGAS-0801/images/preloader_degas.bin` (`774,284` B): ENG Preloader sets `usbdl_vfy_da:disabled` and keeps USB CDC Preloader download commands active (`0x2000`).
   - On live working phones where **`New Sec` was already used once** to flash `ENG Preloader` into `UFS_LU0`/`LU1`, subsequent servicing runs inside **Preloader (`0E8D:2000`)** rather than Mask BROM, bypassing Stage-2/New-Sec constraints.
   - **Why it does NOT apply here:** This `degas` is stuck in **Mask BootROM (`0E8D:0003`)** (`0xFE` = `brom connection. not preloader`, `watch_degas_usb.py` = zero `PID_2000` events). Mask BROM runs from immutable SoC silicon before any bytes of `ENG preloader_degas.bin` or `ENG DA_BR.bin` ever reach the chip.

2. **Case B — Stage-2 DA Difference (`ENG DA_BR.bin` vs `OS3.0.305.0 DA_BR.bin`):**
   - **Cryptographic SV5 `.auth` Structure (`Executed` across `spft6_auth`, `spft5_auth`, `cf_auth`, `cf_old_auth`, `cf_new_auth`, `doc_da_auth`):**

| File / Path | Size | SHA-256[:16] | `0x2b8` Root Key | `0x4c4` Key Slot | `0x6d0` DAA Key Slot | Extra GFH Tag |
| :--- | :---: | :--- | :--- | :--- | :--- | :--- |
| `SP_Flash_Tool_V6/auth_sv5.auth` | `2256` B | `f75f4387b279e272` | `feb9ea7663bfb677` | `bf9d869b4cf7d992` | `07ac65a4b324a12b` (**signs `ENG DA_BR.bin`**) | None |
| `CF-Tools/.../old_auth_sv5.auth` | `2256` B | `3894f084001b1331` | `feb9ea7663bfb677` | `bf9d869b4cf7d992` | `07ac65a4b324a12b` (**signs `ENG DA_BR.bin`**) | None |
| `CF-Tools/.../new_auth_sv5.auth` | `2272` B | `f09ea54fefe9bb02` | `feb9ea7663bfb677` | `e2f9543a29662458` | `9a106376945f6b30` (**signs `OS305 DA_BR.bin`**) | `16` B (`GFH type=0x60`) |
| `CF-Tools/.../auth_sv5.auth` | `2256` B | `19d5a1d3e3d6e976` | `feb9ea7663bfb677` | `bf9d869b4cf7d992` | `feb9ea7663bfb677` (copy of `0x2b8`) | None |

   - **RSA-PSS SHA-256 self/cross-signing check (`Executed`):** The modulus at `0x2b8` (`feb9ea7663bfb677`) verifies the trailing RSA-PSS SHA-256 signature (`0x7d0` / `0x7e0`) of **all four** Xiaomi `.auth` files (`spft6`, `cf_auth`, `cf_old`, `cf_new`), and the same `0x2b8` modulus is embedded inside `ENG Preloader`, `OS305 Preloader`, `ENG DA_BR.bin` (`0x10f9dc`), `OS305 DA_BR.bin` (`0x114c4c`), `ENG/OS305 LK`, and `CF-Tools MTK_DA_V6.bin`.
   - **What `ENG DA_BR.bin` eliminates (`Executed`):** Because `0xE2` accepts `spft6 auth_sv5.auth` (`accepted=True`) and `0x6d0 = 07ac65a4b324a12b` signs `ENG DA_BR.bin` (`2024-04-24`), using `ENG DA_BR.bin` avoids **Stage-2 DA SLA** (`CMD:SECURITY-SET-FLASH-POLICY`, `DA_SLA_Challenge`, `sla_ex_cmd`).

---

## 2. Why `Phoenix Service Tool v10.6.0` `Old Sec` (`4` Credits) Still Fails / Burns Credits (`Observed` + `Reasoned`)

1. **Stage-1 Mask BROM `0xE3` Runs *Before* Any `ENG DA_BR.bin` Uploads:**
   - Live `COM8` telemetry already proved that even immediately after `0xE2(auth_sv5.auth)` returned `accepted=True`, `0xD7` (`SEND_DA` for **`ENG DA_BR.bin`**) returned **`0x1D0D` (`SLA_ERROR`)** before a single byte of `ENG DA_BR.bin` was transferred.
   - Therefore `ENG DA_BR.bin` cannot disable or weaken Stage-1 BROM `0xE3` / `0xE8` SLA.
2. **Model Routing & `Old Sec` Backend Constraints (`Phoenix` + Xiaomi HSM):**
   - Selecting `Xiaomi 14T (degas)` in `Phoenix Service Tool v10.6.0` automatically binds the operation to **`Xiaomi MTK V6 New Sec` (`10` credits, `OFFLINE`)**.
   - Meanwhile, on **`https://phoenixservicetool.com/`** (`Server Status`, captured `16:24:18` `2026-12-01`), `9 of 15 services online`: `Xiaomi MTK V6 New Sec` is **not listed at all** in the web status table (only `Xiaomi MTK V6 Old Sec` `4.00 credits ONLINE` and `Xiaomi MTK V5 Auth` `6.00 credits OFFLINE` appear), and prices differ from desktop `v10.6.0` (`Assistant FRP`: `10.00` web vs `8` app; `UBL India`: `5.00` web vs `4` app).
   - **Critical Gap:** Xiaomi migrated 2024+ `New Sec` MediaTek devices (`MT6897` `degas`/`duchamp`, `u-cert-enhance`, `sla_ex_cmd` / `rnd_socid`) to `new_auth_sv5.auth` (`0x4c4 = e2f9543a29662458`) and `SLA_ChallengeEx` / `DA_SLA_Challenge`. Whether an external `Old Sec` server endpoint would even accept `hw=0x1203` (`MT6897` `SOC_ID`) or sign `0xE3` for `old_4c4` cannot be proven without server-side access — and `Phoenix Old Sec` carries no `degas` / custom-DA support guarantee.
   - **Financial Irreversibility:** Calling `Xiaomi MTK V6 Old Sec` (`4` credits) with a wrong model or mismatched DA risks deducting `4` credits on the server auth call *before* BROM/DA fails (`0x701E` / DA mismatch), leaving **`6` credits** — insufficient for the `10`-credit `Xiaomi MTK V6 New Sec` path.

---

## 3. Safe Policy Until `New Sec` / Verified Alternative Is Available

- **Keep all `10` credits intact** — do not test `Xiaomi MTK V6 Old Sec` (`4` cr), `Fastboot to EDL` (`1` cr), or `Premium Checker` (`0.5` cr).
- Wait for `Xiaomi MTK V6 New Sec` (`10` cr) or verify whether another authorized tool (`Chimera Tool`, `UnlockTool`, `AMT`) has live **`MT6897` (`Xiaomi 14T / degas`, `New Sec`)** online *before* paying a remote technician.
- Once Stage-1 `0xE3` is cleared on an authorized server session, either write **`logo_b.img` (`50,331,648` B, `sha256: 6547a3076f44c258e85aded5dae49a0740a0d180c3574ceb85ff58e94eaa604c`)** to `logo_b` (`sdc78`) alone (preserving existing `super`/data) or flash stock `OS3.0.305.0.WNEMIXM` cleanly.
