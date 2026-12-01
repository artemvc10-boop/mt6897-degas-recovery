# DAA — Verified Signatures & DA Comparison

## Offline RSA-PSS SHA-256 Matrix (`Executed`)

| DA Binary | Build Tag | Size | `flash.xml` Stage-2 SLA | Verified By Key Slot (`salt=32`) |
| --- | --- | --- | --- | --- |
| `degas` ENG `DA_BR.bin` (`FACTORY-DEGAS-0801`) | `MTK_DA_v6_2024-04-24 18:16:16` | `1,216,244` B (`reg[0]=785,144` B @ `0x2000000`) | **Absent** (no `sla_ex_cmd`, no `SECURITY-SET-FLASH-POLICY`) | `SPFT V6 auth_sv5.auth @ 0x6d0` (`sha256[:16]=07ac65a4b324a12b`) |
| `degas` Stock `DA_BR.bin` (`OS3.0.305.0.WNEMIXM`) | `MTK_DA_v6_2025-07-14 14:04:57` | `1,240,020` B (`reg[0]=789,752` B @ `0x2000000`) | **Present** (`sla_ex_cmd`, `rnd_socid`, `SECURITY-SET-FLASH-POLICY`) | `new_auth_sv5.auth @ 0x6d0` (`sha256[:16]=9a106376945f6b30`) |

## Key Slot Structure in `.auth` Files (`Observed` + `Executed`)
- `0x2b8` (`sha256[:16]=feb9ea7663bfb677`): identical across all four inspected Xiaomi `.auth` files (`spft6_auth_sv5`, `cf_auth_sv5`, `cf_old_auth_sv5`, `cf_new_auth_sv5`), verifies the RSA-PSS SHA-256 signature of all four `.auth` files (`0x7d0` / `0x7e0`), and is embedded in `ENG/OS305` `Preloader`, `LK`, and `DA_BR.bin`.
- `0x4c4`: differs between legacy `auth_sv5`/`old_auth_sv5` (`bf9d869b4cf7d992`) and `new_auth_sv5` (`e2f9543a29662458`, which also appends a 16-byte `GFH type=0x60` header before `0x7e0`).
- `0x6d0`: DAA verification key signing both `reg[0]` (`0x2000000`) and `reg[2]` (`0x40000000`) of the matched `DA_BR.bin` (`07ac65a4b324a12b` -> `ENG DA_BR.bin`; `9a106376945f6b30` -> `Stock OS305 DA_BR.bin`).

## Practical Meaning
Pairing `SPFT V6 auth_sv5.auth` with `degas` ENG `DA_BR.bin` eliminates Stage-2 DA SLA once BROM `0xE3` is satisfied, because `0xE2` accepts `auth_sv5.auth` (`0x0000`) and `auth_sv5.auth @ 0x6d0` cryptographically verifies ENG `DA_BR.bin`.

## XML v6 Command & SLA Stack Delta (`Observed`)
- Both `ENG DA_BR.bin` (`MTK_DA_v6_2024-04-24`) and `Stock DA_BR.bin` (`MTK_DA_v6_2025-07-14`, `alps-mp-u0.mp1--2025_06_25_13_00/u-cert-enhance`) implement `38` `CMD:*` verbs and `DA.{HRID,SEG_CODE,SLA}` properties.
- **Exact delta:** `Stock DA_BR.bin` strips `CMD:READ-REGISTER` & `CMD:WRITE-REGISTER`, adds **`CMD:SECURITY-GET-DEV-FW-INFO`** & **`CMD:SECURITY-SET-FLASH-POLICY`** plus `"Server is not authenticated. Locked."`, and pairs with `OS3.0.305.0/download_agent/flash.xml` (`<sla_cmd_type>sla_ex_cmd</sla_cmd_type>`, `<sla_pattern_type>rnd_socid</sla_pattern_type>`) and `SLA_Challenge.dll` exports `SLA_Feature_Config`, `SLA_ChallengeEx`, and `DA_SLA_Challenge` (`SPFlashToolV6.exe` `DASLACmdHandler.cpp`).
