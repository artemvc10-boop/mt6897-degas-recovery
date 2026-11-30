# mt6897-degas-recovery — Xiaomi 14T (degas / MT6897) Recovery Research

Research workspace and reproducible diagnostic log for recovering a hard-bricked **Xiaomi 14T** (codename **`degas`**, MediaTek **Dimensity 8300-Ultra / `MT6897`**, BROM `hw_code = 0x1203`), stuck in hardware **BootROM (`VID_0E8D&PID_0003`)** without Preloader or Fastboot enumeration.

Inspired by and cross-referenced with [`k4lp/mt6897-unlock-attempt`](https://github.com/k4lp/mt6897-unlock-attempt) (POCO X6 Pro `duchamp`, same `MT6897` `0x1203` silicon).

> **Canonical status document:** [`MASTERPROGRESS.md`](MASTERPROGRESS.md)
> **Agent / contributor checklist:** [`INSTRUCTIONS_FOR_AI.md`](INSTRUCTIONS_FOR_AI.md)

---

## Target & Current State

| Field | Measured Value |
| --- | --- |
| **Device / Codename** | Xiaomi 14T / `degas` |
| **SoC** | MediaTek `MT6897` (Dimensity 8300-Ultra) |
| **BROM IDs** | `hw_code=0x1203`, `hw_sub_code=0x8a00`, `hw_ver=0xca00` |
| **Security Config (`0xD8`)** | `0x000000E7` (`SBC=True`, `SLA=True`, `DAA=True`) |
| **BROM Log (`0xDF`)** | `F0: 102B 0000`, `F7: 0000 0000`, `V0: 0000 0000 [0001]` |
| **USB Interface** | `MediaTek USB Port` (`VID_0E8D&PID_0003`) — no Preloader (`2000/2001`), no Fastboot |
| **SOC_ID** | `<SOC_ID>` (redacted) |

---

## Progress Overview

```text
GOAL:     BROM (0xE2 + 0xE3 SLA) -> ENG DA_BR (no Stage-2 sla_ex_cmd) -> Flash Stock/ENG Preloader + OS
DONE:     BROM handshake, ENG vs Stock DA diff, RSA-PSS verification, SPFT V6 & account_auth.exe RE,
          live COM8 verification of 0xE2 (accepted) -> 0xD7 (0x1D0D), cross-audit of k4lp/mt6897-unlock-attempt
BLOCKED:  Hardware BROM 0xE3 SLA (256-byte RSA-2048 signature gated on Xiaomi certifiedUser HSM)
AVOID:    DA brute-force, mtkclient pre-DA Heapbait, old auth_sv5 as SLA bypass, CVE-2026-20435 as BROM flash
```

| Phase | Scope | Status | Summary |
| --- | --- | --- | --- |
| **0** | Firmware & `.auth` RSA-PSS audit | **DONE** | ENG `DA_BR.bin` (`2024-04-24`) lacks `sla_ex_cmd` and is verified by SPFT V6 `auth_sv5.auth @ 0x6d0` |
| **1** | `SP_Flash_Tool_V6` + `account_auth.exe` RE | **DONE** | Confirmed `IDS_36` (`certifiedUser=false`) + server enforcement inside `/api/v1/mtk/flash/ahaFlash` -> `"SLA\0"` -> `0x701E` |
| **2** | Live `COM8` BROM verification | **DONE** | `0xE2` with `auth_sv5.auth` accepted (`chk=0x30da`, `st2=0x0`); `0xD7` blocked at `0x1D0D` and halts BROM USB loop |
| **3** | Cross-audit with `k4lp/mt6897-unlock-attempt` | **DONE** | Mapped 8 already-closed dead ends + `mtkclient` `0/44` key matches + open research boundary |
| **4** | DA upload / GPT / Partition recovery | **BLOCKED** | Requires valid `0xE3` SLA signature or legitimate Preloader/BROM entry vector |

---

## Key Findings Beyond Prior Public Notes

1. **`0xE2` (`SEND_AUTH`) with SPFT V6 `auth_sv5.auth` succeeds live on `degas` BROM (`0x30DA` XOR-16 / `st2=0x0`):**
   Earlier confusion treated `30 DA` in host logs as an error; Python XOR-16 calculation and live `COM8` testing confirmed `0x30DA` is the payload checksum followed by `STATUS_OK (0x0000)`. Moreover, RSA-PSS SHA-256 checks prove `auth_sv5.auth @ 0x6d0` signs the `FACTORY-DEGAS-0801` engineering `DA_BR.bin`, whereas HyperOS 3 `STOCK DA_BR.bin` (`2025-07-14`) uses `new_auth_sv5.auth @ 0x6d0`.
2. **Why `您的账号没有刷机权限` (`IDS_36`) has no client-side bypass (`account_auth.exe` disassembly):**
   `account_auth.exe` (`0x451908..0x4519d8`) maps `certifiedUser == false` from `ru-unlock.update.intl.miui.com/api/v2/flash/userStatus` to UI status `5` (`IDS_36`). Critically, pipe handler `QueryAuthSignature` (`0x413b50`) **does not block on `IDS_36` locally** — it still forwards the 48-byte `flashToken` to `/api/v1/mtk/flash/ahaFlash`, where Xiaomi's backend refuses to sign for non-service-center accounts. When `SLA_Challenge` returns non-zero, `flash.dll` (`0x100085b8`) substitutes 4 bytes (`"SLA\0"`), triggering BROM `0x701E`.
3. **Post-`0x1D0D` BROM USB hang (`Write timeout`):**
   On `MT6897`, sending `0xD7` (`SEND_DA` header) prior to satisfying `0xE3` SLA returns `0x1D0D` and stops BootROM's VCOM command loop until physical USB reset (`0xE3` immediately afterward fails with `echo_fail`, and subsequent `0xFD` probes time out on write).
4. **ENG Preloader (`usbdl_vfy_da:disabled`) cannot run from BootROM:**
   `degas` ENG `preloader_degas.bin` (`774,284` B) disables USB-DL DA signature checks, **but** live `0xDF` BROM log (`F0: 102B 0000`) and `0xFE` (`brom connection. not preloader`) prove Preloader is never executing on the bricked device.

---

## Repository Layout

| Path | Purpose |
| --- | --- |
| [`MASTERPROGRESS.md`](MASTERPROGRESS.md) | Live status, confirmed facts, dead-end table, resume checklist |
| [`INSTRUCTIONS_FOR_AI.md`](INSTRUCTIONS_FOR_AI.md) | Standing rules, redaction policy, and reporting discipline |
| [`security/`](security/) | Evidence split by layer: `BROM`, `DAA`, `SLA`, `PRELOADER`, `SBC` |
| [`tools/brom_probe/`](tools/brom_probe/) | Reproducible offline cryptographic/binary verifier and live `COM8` BROM probe |
| `mm-hh-DD-MM-YYYY-*.md` | Chronological action/finding reports |

---

## Privacy & Responsible Research

- Device identifiers (`<SOC_ID>`), Xiaomi account IDs (`<XIAOMI_UID>`), session cookies, challenge nonces (`<SLA_CHALLENGE_16_BYTES>`), firmware binaries, and proprietary `.auth`/`.exe`/`.dll` files are **excluded or redacted** in this public repository.
- Research is strictly limited to hardware diagnostics, firmware binary analysis, and cryptographic/protocol verification on hardware owned by the maintainer.
