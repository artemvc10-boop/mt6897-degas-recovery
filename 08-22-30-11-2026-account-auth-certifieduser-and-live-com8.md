# `account_auth.exe` `certifiedUser` Gate & Live `COM8` BROM Probe

**Timestamp:** `2026-11-30 22:08 (+07:00)`
**Scope:** Disassembly of `account_auth.exe` / `SLA_Challenge.dll` permission checks and live `COM8` (`0E8D:0003`) hardware verification on Xiaomi 14T (`degas`).

---

## 1. `account_auth.exe` & `SLA_Challenge.dll` Disassembly (`Observed`)

### `IDS_36` (`您的账号没有刷机权限`) Origin
- `account_auth.exe` (`6.3.706.22`) posts `POST /api/v2/flash/userStatus` to `https://ru-unlock.update.intl.miui.com` for `[RU]` logins.
- At `0x451908..0x4519d8`, the JSON parser extracts `"certifiedUser"` (`0x4df6b0`) and `"bindStatus"` (`0x4df64c`):
  ```asm
  0x4519c1: cmp    byte ptr [esi], 0    ; certifiedUser == false?
  0x4519c4: mov    ecx, 5               ; UI status 5 -> 0x40636f -> IDS_36
  0x4519cd: cmovne ecx, eax             ; else status = bindStatus
  ```
- Therefore `IDS_36` (`非官方授权备案的维修网点小米账号` / `Unauthorized xiaomi account`) means the account lacks official repair-center `certifiedUser` status.

### Why Local Patching Does Not Bypass Signing
- `SLA_Challenge()` (`0x1000a6d0` in `SLA_Challenge.dll`) does **not** check `_can_flash@4` before calling `\\.\pipe\misignserver`.
- Pipe handler `QueryAuthSignature` (`FUN_00413b50` in `account_auth.exe`) does **not** check `certifiedUser` locally either — it still Base64-encodes `flashToken` and calls `FUN_00452e90` -> `POST /api/v1/mtk/flash/ahaFlash`.
- Xiaomi's backend rejects `/api/v1/mtk/flash/ahaFlash` server-side when the account lacks `certifiedUser` / service-center PC binding, causing `QueryAuthSignature` to return a non-zero error -> length `0` -> `flash.dll` `"SLA\0"` fallback -> BROM `0x701E`.

---

## 2. Live `COM8` BROM Test (`Executed`, Sanitized)

Command run on connected `degas` in BootROM mode (`Vol+` + `Vol-`):
```powershell
python test_com8_eng_da.py --wait 60 --auth auth_sv5 --da eng --probe-sla
```

Sanitized hardware output:
```text
Port: COM8 | Auth: auth_sv5 (2256 B) | DA: MTK_DA_v6_2024-04-24 18:16:16 (785144 B)
Handshake: True
Chip: hw=0x1203 sub=0x8a00 ver=0xca00
BROM log (0xDF) st=0x0: F0: 102B 0000
F7: 0000 0000
V0: 0000 0000 [0001]
DC: 0000 0000
TargetConfig (0xD8): val=0xe7 st=0x0
SOC_ID (0xE7): st=0x0 hex=<SOC_ID_32_BYTES>
SendAuth (0xE2): {'st1': '0x0', 'chk': '0x30da', 'xor_expected': '0x30da', 'xor_match': True, 'st2': '0x0', 'accepted': True}
TargetConfig after 0xE2: 0xe7
SendDA header (0xD7): {'status': '0x1d0d'}
SLA challenge (0xE3): {'error': 'echo_fail'}
```

### Post-`0x1D0D` VCOM Behavior (`Executed`)
- Follow-up probe on the still-enumerated `COM8` (`USB\VID_0E8D&PID_0003`) sent `0xFD` and received `None` / `SerialTimeoutException: Write timeout`.
- This confirms rejecting `0xD7` with `0x1d0d` stops BROM's VCOM command loop until physical USB reset; accordingly, `test_com8_eng_da.py` was updated so `--probe-sla` reads `0xE3` **instead of** `0xD7`.
