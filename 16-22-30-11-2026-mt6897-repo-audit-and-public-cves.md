# Cross-Audit of `k4lp/mt6897-unlock-attempt` & Public MT6897 Security Bulletins

**Timestamp:** `2026-11-30 22:16 (+07:00)`
**Scope:** Comprehensive audit of `k4lp/mt6897-unlock-attempt` (`POCO X6 Pro` / `duchamp`, same `MT6897` `0x1203` silicon), `mtkclient` RSA key comparison, and 2024–2026 MediaTek security bulletins.

---

## 1. Upstream Repository Provenance (`Observed`)

- Git remote: `https://github.com/k4lp/mt6897-unlock-attempt.git`
- Snapshot commit: `152fabe7eab3e370cf4c16e039ae6c462e914b1f` (`2026-07-28`, `k4lp`)
- Identical hardware locks measured: `hw=0x1203`, `sub=0x8a00`, `ver=0xca00`, `target_config=0xe7` (`SBC+SLA+DAA`), BROM-only `0E8D:0003`.

---

## 2. Paths Already Tested & Closed by `k4lp` (`Observed`)

1. **DA / `.auth` brute-force (`brute_da_sla.py`, `brute_results.log`):** `82` DAs x `4` `.auth` candidates including `duchamp` ENG `DA_BR` -> `SLA_BLOCK` (`0x1D0D`) / `DA_SEND_FAIL`.
2. **`mtkclient` `Heapbait` and `KamakiriPl`:** `Heapbait` executes post-`upload_da1()` in `xml_lib.py` (blocked upstream by `0x1D0D`); `KamakiriPl` is commented out in `xflash_lib.py` (`L69-70`) with no `MT6897` support.
3. **Full RE of `SPFT V6` (`account_auth.exe` / `LoginPro.exe` / `flash.dll` / `SLA_Challenge1.dll`):** exact Python implementation of Xiaomi flash HTTP crypto (`tools/xiaomi_mtk_auth`), `48`-byte `[32B identity || 16B nonce]` structure, and confirmation that bootloader fixed HMAC key (`10f29ff4...`) only applies to `/v1/unlock/*`. (Open CN `HTTP 401` question from `k4lp`'s `MASTERPROGRESS §5` is now resolved by our RU trace showing `certifiedUser=false`.)
4. **Preloader `CVE-2026-20435` (`ALPS10607099` / `MSV-6118`, March 2026):** Ghidra recovery of `duchamp` ENG preloader (`0x02001000`, dispatcher `0x02009054..0x020097C4`) proved `0xE1`/`0xE7` leak IDs unauthenticated while `0xD7 SEND_DA` still checks signatures, production 2026 builds drop the `A0 0A 50 05` loop, and Preloader never boots on BROM-bricked units.
5. **Transient USB enumeration (`ReadOnlyMtkUsbWatch.cs`):** high-frequency SetupAPI capture confirmed neither Preloader (`2000/2001`) nor Fastboot (`18D1:D00D`) enumerates on normal cable plug.
6. **Third-party packed binaries (`AAA-NEWFILES/Mediatek V6`, Needrom `MetaCore` pack):** `auth.exe` wraps VMProtect + external paid gateways (`matauthtool.com`, `xiaomiauth.net`) with no local keygen.

---

## 3. RSA Key Pool & Recent MediaTek Bulletin Checks

- **Public `mtkclient` modulus check (`Executed`):** compared SHA-256 of all public moduli (`0x2b8`, `0x4c4`, `0x6d0`) in `spft6_auth_sv5.auth`, `cf_auth_sv5.auth`, and `cf_new_auth_sv5.auth` against `mtkclient` `brom_sla_keys` (`36`) and `da_sla_keys` (`8`) -> **`0` matches (`[]`)**.
- **Legacy `BYPASS/` blobs (`Observed`):** `bypass`, `bypass1`, `bypass2` (`256` B each) are static dumps; `test.bin.bak` (`11,248` B) starts with ARM32 branch `00 00 00 EA` (incompatible with AArch64 `MT6897`).
- **`CVE-2026-20553` (MediaTek November 2026 Bulletin, `ALPS11468968` / `MSV-10166`):** `CWE-787` Out-of-bounds Write in **DA (`Download Agent`)** affecting `MT6897`. Because DA runs only after BootROM `0xE3` SLA clearance, this advisory does not cross the pre-DA `0x1D0D` wall. No public zero-click `MT6897` BootROM PoC was found as of `2026-11-30`.

---

## 4. Open Technical Surface Not Tested by `k4lp`

- **USB stack diagnostics outside Windows `usb2ser.sys`:** `k4lp` explicitly stopped Windows raw-USB checks after `usb2ser.sys 3.0.1504.0` + `HVCI` (`0xC000026C`) conflict without running Linux/`libusb` BROM USB descriptor/CDC diagnostics.
- **`degas`-specific firmware diff:** `degas` `FACTORY-DEGAS-0801` preloader/DA vs `OS3.0.305.0` stock has not yet been imported into Ghidra for side-by-side comparison against `duchamp`.
