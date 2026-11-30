# Preloader — Status on `degas` (MT6897)

## Observed State on Device
- Live `watch_degas_usb.py --seconds 60` (`40ms` step) across normal plug, `Vol-`, `Vol+`, and `Vol+ + Vol-` produced **exclusively** `USB\VID_0E8D&PID_0003` (`COM8`) — **zero** transient `0E8D:2000` (PreLoader), `0E8D:2001` (DA), or `18D1:D00D` (Fastboot) enumerations.
- `0xFE` confirms `brom connection. not preloader`.
- `0xDF` (`BROM_LOG`) shows `F0: 102B 0000`, `V0: 0000 0000 [0001]` (BROM wakes up cleanly and traps into USB download without handoff to Preloader/BL).
- Because Preloader never boots on the bricked device (`VID_0E8D&PID_0003` only), the local `FACTORY-DEGAS-0801` `preloader_degas.bin` (`774,284` B, `load=0x2000f10`, `0x2009678`: `usbdl_vfy_da:disabled`) never runs.

## `ENG` vs `OS3.0.305.0` Preloader Comparison (`Executed`)
- `ENG preloader_degas.bin` (`774,284` B) preserves the `A0 0A 50 05` table (`0x9bb68`), `usbdl_vfy_da:disabled`, `ARM_MTE_DEBUG`, `FASTBOOT`, and `USB CDC ACM for preloader`.
- `OS3.0.305.0 preloader_degas.bin` (`750,516` B) strips `A0 0A 50 05` and `usbdl_*`, checks download GPIO keys (`0x11`/`0`/`8` at `0x204d2ac..0x204d308` -> `"download keys are pressed"`), and forces fallback to BootROM (`"Force brom download recovery success"`).
- `D:\PortWork\stock\preloader_raw.img` (`753,664` B) is `OS3.0.305.0 preloader_degas.bin` zero-padded by `3,148` bytes.

## `CVE-2026-20435` Boundary (`Reasoned` + `k4lp` Ghidra Proof)
- MediaTek March 2026 Bulletin (`ALPS10607099` / `MSV-6118`, CWE-522, CVSS 4.6) affects **Preloader**, allowing unauthenticated read of `GET_ME_ID` (`0xE1`) and `GET_SOC_ID` (`0xE7`).
- `SEND_DA` (`0x20096c4` in `degas` ENG / `0x02009480` in `duchamp`) independently checks signatures (`0x1D10`/`0x1D18`/`0x7024` unless fused/disabled), and Preloader is completely bypassed when stuck in mask BROM `0003`.

