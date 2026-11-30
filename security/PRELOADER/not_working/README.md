# Preloader — Status on `degas` (MT6897)

## Observed State on Device
- `0xFE` confirms `brom connection. not preloader`.
- `0xDF` (`BROM_LOG`) shows `F0: 102B 0000`, `V0: 0000 0000 [0001]`.
- Because Preloader never boots on the bricked device (`VID_0E8D&PID_0003` only), the local `FACTORY-DEGAS-0801` `preloader_degas.bin` (`774,284` B vs stock `750,516` B) containing `usbdl_vfy_da:disabled`, `ARM_MTE_DEBUG`, `FASTBOOT`, and `USB CDC ACM for preloader` never runs.

## `CVE-2026-20435` Boundary (`Reasoned` + `k4lp` Ghidra Proof)
- MediaTek March 2026 Bulletin (`ALPS10607099` / `MSV-6118`, CWE-522, CVSS 4.6) affects **Preloader**, allowing unauthenticated read of `GET_ME_ID` (`0xE1`) and `GET_SOC_ID` (`0xE7`).
- As verified by `k4lp`'s AArch64 disassembly (`0x02009054..0x020097C4`), `SEND_DA` (`0x02009480`) independently checks signatures (`0x1D10`/`0x1D18`/`0x7024`), production 2026 preloaders strip the `A0 0A 50 05` download loop, and Preloader is completely bypassed when stuck in mask BROM `0003`.
