# SLA — Working Findings (`MT6897` / `degas`)

## Authorized `MTK V6 New Sec` Recovery (`Phoenix Service Tool` Support Window)

- **Mechanism:** `MT6897` (`hw_code=0x1203`, `0xD8 = 0xE7`) enforces Stage-1 BootROM `0xE3` `SLA` (`clen=16`) + Stage-2 `DA_BR.bin` (`SLA_ChallengeEx` / `DA_SLA_Challenge`) via authorized server HSM signatures.
- **Working execution path (`Observed` `2026-12-04`):**
  1. When `Phoenix Service Tool` automated status shows `OFFLINE` for `Xiaomi MTK V6 New Sec` (`10` credits), contacting Phoenix support directly can obtain a brief manual server-online window.
  2. Flash with verified local stock `OS3.0.305.0` `DA_BR.bin` (`SHA-256: 8a3ea1c1...`) / `new_auth_sv5.auth` in `Download Only` mode over a clean Windows `usb2ser.sys` (`VID_0E8D&PID_0003`) port (without extra USB capture filter drivers during the single-shot flash).
  3. Boot logo and normal boot chain on active slot `_b` restored on the single attempt (verified live over ADB as `degas` / `2406APNFAG`).
- **Details:** See `10-22-04-12-2026-phoenix-support-recovery-verified.md` and `08-22-04-12-2026-degas-alive-adb-oplus-port.md`.
