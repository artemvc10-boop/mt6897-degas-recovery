# SLA — Root Cause & Verification Notes

## 1. SP Flash Tool V6 + `account_auth.exe` Trace (`Observed`)
Disassembly of `D:\MiFlashPro\SP_Flash_Tool_V6` binaries (`SPFlashToolV6.exe` v6.2216.00, `flash.dll`, `SLA_Challenge.dll`, `SLA_Challenge-0.dll`, `mi\account_auth.exe` v6.3.706.22) and `host_0.log`:

1. `SLA_Challenge-0.dll` (`24,576` B) is a stub (`SLA_Challenge` and `SLA_Challenge_END` = `mov eax, 1; ret`).
2. `SLA_Challenge.dll` connects via named pipe `\\.\pipe\misignserver` to `account_auth.exe` and sends the 48-byte token `[32B SOC_ID + 16B swap16(challenge)]`.
3. After passport login (`[RU]`), `account_auth.exe` queries `POST https://ru-unlock.update.intl.miui.com/api/v2/flash/userStatus`.
4. At `0x451908..0x4519d8`, `account_auth.exe` reads `"certifiedUser"` and `"bindStatus"`:
   ```asm
   cmp    byte ptr [esi], 0    ; certifiedUser == false
   mov    ecx, 5
   cmovne ecx, eax             ; else status = bindStatus
   ```
   Status `5` jumps to `0x40636f` (`IDS_36`: `您的账号没有刷机权限` / `Unauthorized xiaomi account`).
5. **Crucial finding:** `SLA_Challenge` (`0x1000a6d0`) and `QueryAuthSignature` (`0x413b50`) **do not enforce `IDS_36` locally** — `QueryAuthSignature` still sends `POST /api/v1/mtk/flash/ahaFlash` (`flashToken`), and Xiaomi's remote HSM rejects non-service-center accounts (`code != 0`).
6. When `SLA_Challenge` returns non-zero (`!= 0`), `flash.dll` (`BootRom::qualify_host`, `0x100085b2..0x100085cf`, raw `0x79b2`) substitutes 4 bytes (`"SLA\0"` at `0x100e4724`) and transmits `00 00 00 04`, causing BROM `0xE3` to reply `0x701E` (`BROM_SCMD_SLA error. code 0x701E`).

## 2. Clean Pre-`0xD7` Challenge Capture on Live `COM8` (`Observed`)
Running `probe_brom_readonly.py --probe-sla` **before** any `0xD7` command returns cleanly:
- `st1=0x0`, `clen=16`, challenge = `<SLA_CHALLENGE_16_BYTES>`.
- Confirms `0xE3` challenge generation operates normally in BROM (`echo_fail` in prior sessions happened strictly because `0xD7 -> 0x1D0D` had already halted the BROM VCOM command loop).

## 3. Public `mtkclient` RSA Key Check (`Executed`)
Comparing SHA-256 of all public RSA moduli (`0x2b8`, `0x4c4`, `0x6d0`) in `spft6_auth_sv5.auth`, `cf_auth_sv5.auth`, and `cf_new_auth_sv5.auth` against `mtkclient`'s `brom_sla_keys` (`36` keys) and `da_sla_keys` (`8` keys) yielded **`0` matches (`[]`)**.
Private exponent extraction from the 2048-bit RSA keys is computationally infeasible.

## 4. Phoenix Service Tool v10.6.0 Server Routing (`Observed`)
- Selecting `Xiaomi 14T (degas)` triggers `Xiaomi MTK V6 New Sec` (`10` credits, `OFFLINE` -> `Checking server... FAIL ( Server Offline )`).
- Online `Xiaomi MTK V6 Old Sec` (`4` credits) cannot clear `0x1203` on-chip BROM `0xE3` before DA upload even if `FACTORY-DEGAS-0801` ENG `DA_BR.bin` (no Stage-2 `sla_ex_cmd`) is loaded.
