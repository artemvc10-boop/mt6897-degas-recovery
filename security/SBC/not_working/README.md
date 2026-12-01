# SBC & Pre-DA Exploit Boundaries (`MT6897`)

- `GET_TARGET_CONFIG` (`0xD8`) returns `0x000000E7` (`SBC=True`, `SLA=True`, `DAA=True`).
- **`Carbonara` (`DA1 -> DA2`):** Both `degas` `ENG DA_BR.bin` (`2024-04-24`) and `STOCK DA_BR.bin` (`2025-07-14`) contain patched `DA1` signatures (`0800a852ff0208eb` and `"2nd DA address is invalid"`), and `Carbonara` only runs after `upload_da1()`.
- **`heapb8` / `Heapbait` (`DA2`):** Executes strictly **after** Stage-1 and Stage-2 DA upload (`xml_lib.py:626-640`), so it cannot cross the pre-DA `0x1D0D` BROM SLA gate. Statically (`Heapbait.is_vulnerable()`): `ENG DA` (`2024-04-24`) matches `True` (though it already lacks `sla_ex_cmd`), while `STOCK DA` (`2025-07-14`) is explicitly **patched** (`False`).
- `R0rt1z2/fenrir` (`seccfg`-unlocked `Preloader -> bl2_ext`) and `R0rt1z2/kaeru` (ARMv7 `LK`) do not execute in `MT6897` BootROM (`0E8D:0003`).
- `CVE-2026-20553` (MediaTek November 2026 Bulletin, CWE-787 Out-of-bounds Write in **DA**, `ALPS11468968` / `MSV-10166`) is also post-`DA` and unreachable while BROM blocks `0xD7` at `0x1D0D`.
- `CVE-2025-20730` (`Nov 2025`, `MSV-4141`, `ALPS10068463`, `Preloader`, `MT6897`..`MT6991`, requires existing `System` privilege), `CVE-2025-20696` (`Aug 2025`, `DA`), `CVE-2026-20448` (`TrustZone/GenieZone`), and `CVE-2026-20466` (`Aug 2026`, `sec boot`, `MT6897` not listed) likewise do not expose an unauthenticated pre-`0xE3` `0E8D:0003` BROM path.
- Dormant `KamakiriPl` in `mtkclient` (`xflash_lib.py` lines 69-70) is commented out and untested/unsupported on `MT6897`.

## Why Hardware `SBC` Cannot Be Software-Disabled (`Observed` + `Reasoned`)
- `0xD8 = 0xE7` reflects factory-blown OTP hardware `[EFUSE]` bits (`sbc_en`, `sla_en`, `daa_en`, `0x20` root cert, `0x40` memread lock, `0x80` memwrite lock — confirmed in `MT6897` Preloader `FUN_02085b38`).
- Blown OTP eFuse bits (`1`) are physically irreversible from software/USB/`efuse.img` (confirmed by inspecting `ENG` & `OS305` `efuse.img` `4,784` B: an MKIMAGE `0x58881688` container `dsize=512` flashing placeholder bytes to UFS `sdc50`, completely separate from hardware OTP `CMD:WRITE-EFUSE` / `write_efuse.xml`).
- Disabling downstream `Preloader -> LK` verification does not help while `degas` fails at mask BootROM (`F0: 102B 0000`, `0E8D:0003`-only, `0` `PID_2000`) and BootROM blocks `0xD7` at `0x1D0D`.

