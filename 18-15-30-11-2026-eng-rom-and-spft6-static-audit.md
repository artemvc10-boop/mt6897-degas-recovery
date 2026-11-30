# ENG ROM (`FACTORY-DEGAS-0801`) vs Stock HyperOS 3 & `SP_Flash_Tool_V6` Static Audit

**Timestamp:** `2026-11-30 15:18 (+07:00)`
**Scope:** Local static inspection and cryptographic RSA-PSS SHA-256 verification across `D:\PortWork\stock\` and `D:\MiFlashPro\SP_Flash_Tool_V6\`.

---

## 1. Firmware Inventory (`Observed`)

| Artifact | Path (local) | Size | Key Characteristics |
| --- | --- | --- | --- |
| `degas` ENG ROM (`misc.txt`) | `degas305\misc.txt` | — | `device=degas`, `build_number=FACTORY-DEGAS-0801`, `userdata_version=20240801.0000.00` |
| `ENG DA_BR.bin` | `degas305\images\download_agent\DA_BR.bin` | `1,216,244` B | Tag `MTK_DA_v6_2024-04-24 18:16:16`; `reg[0]` `785,144` B (`0x2000000`), `reg[2]` (`0x40000000`); **no** `SECURITY-SET-FLASH-POLICY` / `SLA signature invalid` / `RND key mismatch` |
| `ENG flash.xml` | `degas305\images\download_agent\flash.xml` | — | `build_time: 2024-08-01 02:40:10`; lacks `<sla_cmd_type>sla_ex_cmd</sla_cmd_type>` |
| `ENG preloader_degas.bin` | `degas305\images\preloader_degas.bin` | `774,284` B | Contains `usbdl_vfy_da:disabled`, `ARM_MTE_DEBUG`, `FASTBOOT`, `USB CDC ACM for preloader` |
| `STOCK DA_BR.bin` | `OS3.0.305.0\images\download_agent\DA_BR.bin` | `1,240,020` B | Tag `MTK_DA_v6_2025-07-14 14:04:57`; `reg[0]` `789,752` B (`0x2000000`); contains full Stage-2 DA SLA strings |
| `STOCK flash.xml` | `OS3.0.305.0\images\download_agent\flash.xml` | — | `build_time: 2026-09-16 13:53:29`; defines `<sla_cmd_type>sla_ex_cmd</sla_cmd_type>` and `<sla_pattern_type>rnd_socid</sla_pattern_type>` |
| `OS1.0.12.0 EEA .tgz` | `degas_eea_global...tgz` | `900,599,264` B | **Corrupt:** `tarfile` fails with `Error -3 while decompressing data: invalid stored block lengths` |
| `degas_eng_parts` | `degas_eng\degas_eng_parts\000..053` | 54 files | Incomplete split ZIP (no `PK\x05\x06` EOCD); already unpacked under `degas305\` |

---

## 2. Cryptographic Verification (`Executed`)

Using `verify_pss_sha256` (`e = 65537`, trailer `0xBC`, salt length `32`) against `.auth` public key slots (`0x2b8`, `0x4c4`, `0x6d0`):

- **`spft6_auth_sv5.auth` (`2256` B, `xor16 = 0x30da`, `sha256[:16] = f75f4387b279e272`):**
  Slot `0x6d0` (`sha256[:16] = 07ac65a4b324a12b`) **verifies both `reg[0]` (`0x2000000`) and `reg[2]` (`0x40000000`) of `ENG DA_BR.bin`**.
- **`new_auth_sv5.auth` (`2272` B, `xor16 = 0x2213`, `sha256[:16] = f09ea54fefe9bb02`):**
  Slot `0x6d0` (`sha256[:16] = 9a106376945f6b30`) **verifies both `reg[0]` and `reg[2]` of `STOCK DA_BR.bin`**.
- Slot `0x2b8` (`sha256[:16] = feb9ea7663bfb677`) is identical across all four inspected `.auth` files.

---

## 3. Initial `SP_Flash_Tool_V6` Log & Disassembly Findings (`Observed`)

In session `20261130T144115/host_0.log`:
1. `0xE2` transmitted `SP_Flash_Tool_V6\auth_sv5.auth` (`0x8D0` = `2256` B).
2. BROM replied `<-Rx: 30 DA` (= exact `xor16_le(auth_sv5.auth)`) and **`<-Rx: 00 00` (`STATUS_OK`)** — proving `.auth` WAS accepted.
3. Immediately after, `0xD8` still returned `0x000000E7` (SLA active) and `0xE3` returned a 16-byte challenge (`<SLA_CHALLENGE_16_BYTES>`).
4. After login failure (`IDS_36`), `flash.dll` (`BootRom::qualify_host` @ `0x100085b2..0x100085cf`, raw `0x79b2`) substituted `"SLA\0"` (`len = 4`, VA `0x100e4724`) and sent `00 00 00 04`, producing `<-Rx: 70 1E` (`BROM_SCMD_SLA error. code 0x701E`).

---

## 4. Verification Output (`Executed`)

- `python tools/brom_probe/test_xiaomi_auth_and_da_offline.py` -> exit code `0`, `ALL OFFLINE VERIFICATION TESTS PASSED`.
