# 2024 Production Year vs `MT6897` (`degas`) Security Revision Check

**Date / Time:** 2026-12-01 13:51 (local time, `51-13-01-12-2026`)
**Scope:** Checking whether the 2024 hardware/release timeframe of Xiaomi 14T (`degas`, launched Sept 2024) exposes an earlier unpatched BootROM, `Carbonara`, `heapb8`, or `Penumbra` path bypassing `0xE3` SLA.

---

## 1. Hardware Silicon Revision (`Observed`)

- Live `COM8` telemetry confirms `hw_code=0x1203`, `hw_sub_code=0x8a00`, `hw_ver=0xca00`, `target_config=0xE7` (`SBC=True`, `SLA=True`, `DAA=True`).
- This is the identical `MT6897` mask BootROM revision shared across `Redmi K70E` / `POCO X6 Pro` (`duchamp`) and `Xiaomi 14T` (`degas`), with legacy BROM read primitives already gated (`0xD0`/`0xD1 -> 0x1D08`, `0xDA -> 0x1D1A` on non-zero addresses).

---

## 2. 2024 vs 2025/2026 Exploit & Patch Boundary (`Observed` + `Reasoned`)

1. **Public V6 Chains (`Carbonara`, `heapb8` / `Penumbra`):**
   - `Carbonara` (`DA1`) is patched in both 2024 `ENG DA_BR.bin` (`2024-04-24`) and 2025 `STOCK DA_BR.bin` (`2025-07-14`).
   - `heapb8` (`DA2` chunk-download overflow, implemented in `mtkclient` / `Penumbra`) matches statically in 2024 `ENG DA_BR.bin`, and is patched in 2025 `STOCK DA_BR.bin`. **However**, `heapb8` can only run *after* `DA1 + DA2` upload — which `MT6897` mask BROM blocks beforehand at `0xD7 -> 0x1D0D` (`0xE3` SLA required).
2. **Preloader / Firmware Era (`OS3.0.305.0` vs 2024 HyperOS 1):**
   - On `degas`, `D:\PortWork\stock\preloader_raw.img` matches `OS3.0.305.0` `preloader_degas.bin`, where `A0 0A 50 05` `Preloader VCOM` (`PID_2000`) is stripped and cold boot enumerates solely as `0E8D:0003`.
   - Public 2026 advisories (`CVE-2026-20435` Preloader ID leak; `CVE-2026-20553` post-DA OOB write) do not unlock `0E8D:0003` BROM prior to `0xE3` SLA.
   - Conclusion: The 2024 production year of `degas` does not yield a pre-SLA public USB vector; waiting for authorized `Xiaomi MTK V6 New Sec` SLA remains the reliable non-hardware path.
