# BROM — Working Findings (MT6897 / degas)

## Enumerated USB Device
- Port: `MediaTek USB Port` (`USB\VID_0E8D&PID_0003`)
- Baud rate: `115200` (CDC VCOM over Windows `COM8`)

## Verified BROM Commands (`Executed`)
1. Four-byte handshake (`A0/5F`, `0A/F5`, `50/AF`, `05/FA`) -> `True`.
2. `0xFD` (`GET_HW_CODE`) -> `0x1203`.
3. `0xFC` (`GET_HW_SW_VER`) -> `sub=0x8a00`, `ver=0xca00`, `sw=0x0`.
4. `0xFE` (stage check) -> `brom connection. not preloader`.
5. `0xDF` (`BROM_LOG`) -> `st=0x0`:
   ```text
   F0: 102B 0000
   F7: 0000 0000
   V0: 0000 0000 [0001]
   DC: 0000 0000
   ```
6. `0xD8` (`GET_TARGET_CONFIG`) -> `0x000000E7` (`SBC=True`, `SLA=True`, `DAA=True`).
7. `0xE1` (`GET_ME_ID`) -> `st=0x0`, 16-byte value (`<ME_ID_REDACTED>`).
8. `0xE7` (`GET_SOC_ID`) -> `st=0x0`, 32-byte value (`<SOC_ID>`).
9. `0xE2` (`SEND_AUTH`) with SPFT V6 `auth_sv5.auth` (`2256` B) -> `st1=0x0`, `chk=0x30da` (`xor16` match), `st2=0x0` (`accepted=True`). Re-sending `0xE2` later in the same BROM session returns `st1=0x1d0c` (`NO_AUTH_NEEDED`).
10. `0xE3` (`BROM_SCMD_SLA`, when run before `0xD7`) -> `st1=0x0`, `clen=16` (`<SLA_CHALLENGE_16_BYTES>`).
11. `0xFB` (`GET_PL_CAP`) -> echoes `0xfb`, `0` extra bytes (non-halting).
12. `0xDD` (`BROM_DEBUGLOG`) -> echoes `0xdd`, `len=0` (non-halting).
13. `0xDA` (`brom_register_access`, `mode=0` read at `0x0`) -> `st1=0x0`, zeroed bytes (`00000000` for `len=4`), `st2=0x0` (zero-stub; non-zero addresses return `0x1D1A`).
14. **All above queries + `0xD0`/`0xD1` (`0x1D08`) leave BROM VCOM synced** (`0xFD` returns `0x1203` cleanly afterward).
