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
7. `0xE7` (`GET_SOC_ID`) -> `st=0x0`, 32-byte value (`<SOC_ID>`).
8. `0xE2` (`SEND_AUTH`) with SPFT V6 `auth_sv5.auth` (`2256` B) -> `st1=0x0`, `chk=0x30da` (`xor16` match), `st2=0x0` (`accepted=True`).
