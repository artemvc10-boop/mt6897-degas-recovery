# BROM — Blocked / Non-Working States

## 1. Post-`0x1D0D` USB Command Loop Halt (`Observed`)
After `0xD7` (`SEND_DA` header) is rejected with status `0x1d0d` (SLA required), MT6897 BootROM stops replying on the VCOM command loop:
- Calling `0xE3` immediately afterward yields `echo_fail`.
- Follow-up probe with `0xFD` returned `None` and raised `SerialTimeoutException: Write timeout`, even while Windows kept `USB\VID_0E8D&PID_0003` enumerated.
- Requires physical USB unplug / power-cycle (`Vol+` + `Vol-` + USB plug) before starting a fresh BROM session.
- **Avoidance rule:** run `0xE3` challenge reads in a dedicated `--probe-sla` run without calling `0xD7` first.

## 2. Prior `ACK 0x5F != 0xA0` Stale State
In SPFT V6 session trace (`14:41:39`), connecting to an already-halted BROM instance echoed `0xA0` back instead of `0x5F` (`BRom protocol error`), matching `k4lp`'s `stuck_brom_echo_mismatch.txt`.
