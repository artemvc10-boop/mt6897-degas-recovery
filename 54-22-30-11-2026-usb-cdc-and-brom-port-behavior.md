# USB/CDC & BootROM Port Behavior Analysis (`MT6897` / `degas` / `COM8`)

**Date / Time:** 2026-11-30 22:54 (local time, `54-22-30-11-2026`)
**Scope:** End-to-end characterization of `degas` BootROM USB hub descriptors (`IOCTL_USB_GET_NODE_CONNECTION_INFORMATION_EX` / `IOCTL_USB_GET_DESCRIPTOR_FROM_NODE_CONNECTION`), Windows `usb2ser.sys` (`wdm_usb` v3.0.1512.0) COM properties, CDC ACM line behavior, latency, sync/echo rules, `0xE3` recovery (`0x701E`), and idle session lifetime, plus new reusable diagnostic tool [`tools/brom_probe/probe_port_behavior.py`](tools/brom_probe/probe_port_behavior.py).

---

## 1. Windows PnP Topology & Driver Stack (`Observed`)

- **Device Instance:** `USB\VID_0E8D&PID_0003\8&F2CB6FA&0&8` (`MediaTek USB Port (COM8)`)
- **Parent Root Hub:** `USB\ROOT_HUB30\7&DACBA&0&0`, port index `8` (`Port_#0008.Hub_#0004`, `\_SB.PCI0.GPP7.UP00.DP60.XH00.RHUB.POT8`, `DevAddr=12`)
- **Driver / Stack:** `oem63.inf` (`MediaTek Inc.`, `3.0.1512.0`, `04.01.2023`), service `wdm_usb` -> `\SystemRoot\system32\DRIVERS\usb2ser.sys`, filter `\Driver\USBPcap` in device stack.
- **Registry (`Device Parameters`):** `PollingPeriod=0`, `SurpriseRemovalOK=1`, `EnumerationRetryCount=0`.
- **Comm Properties (`GetCommProperties`):** `MaxTxQueue=4096`, `MaxRxQueue=4096`, `MaxBaud=0x10000000`, `Caps=0xff`, `SettableBaud=0x1007fffb`.

---

## 2. Raw USB Descriptors & BootROM USB Quirks (`Observed`)

Queried directly from `USB#ROOT_HUB30#7&DACBA&0&0` via `probe_port_behavior.py`:

| Property / Descriptor | Observed Value on `MT6897` BROM | Behavioral Significance |
| --- | --- | --- |
| Negotiated Speed / `bcdUSB` | **High-Speed (`480 Mbps`)** / `bcdUSB=0x0110` | Enumerates at USB 2.0 High-Speed (`512B` Bulk) while still reporting `bcdUSB=0x0110` |
| `EP0MaxPkt` / `bcdDevice` / Class | `64 B` / `0x0100` / `02/00/00` (CDC) | Standard MediaTek BootROM CDC device class |
| String Indices (`iMfg`/`iProd`/`iSN`) | `0` / `0` / `0` | No manufacturer, product, or USB serial string (`serial_number=""`) |
| Config (`bmAttr` / `maxPower`) | `cfgVal=1`, `numIf=2`, `bmAttr=0x80`, `0 mA` | Bus-powered, no self-powered / remote-wakeup flags |
| `Interface 0` (CDC Control) | `02/02/01` (ACM), `EP 0x83` IN INT `64 B`, `interval=1` | CDC CS Descriptors: `0524001001`, `0424020f` (`bmCaps=0x0f`), `0524060001`, `0524010301` |
| `Interface 1` (CDC Data) | `0a/00/00`, `EP 0x81` IN BULK `512 B`, `EP 0x01` OUT BULK `512 B` | Bulk High-Speed transport carrying BROM command/response bytes |
| `String[1]` / `String[2]` | Both declare `bLength=38` (`0x26`) instead of `16` | `"comm_if"` & `"data_if"` overrun into adjacent BROM descriptor/pointer bytes (`26 03 data_if ... 80 5e 02 00...`) |
| `DeviceQualifier` (`0x06`), `OtherSpeedCfg` (`0x07`), `String[3]` | All fail with Win32 `error 31` (`ERROR_GEN_FAILURE` / EP0 `STALL`) | USB 2.0 optional descriptors & extra strings are unimplemented |

---

## 3. Serial / CDC ACM & BROM Protocol Behavior (`Executed`)

Measured live on `COM8` via `probe_port_behavior.py` (`python tools\brom_probe\probe_port_behavior.py --wait 3`):

1. **Modem Control & `Break` Immunity:**
   - Despite `bmCapabilities=0x0f`, toggling `DTR`/`RTS` across all four states kept `CTS=False`, `DSR=False`, `CD=False`, `RI=False` with zero unsolicited bytes.
   - `send_break(0.05)` emitted zero bytes and left `0xFD -> fd12030000` intact.
2. **Baud-Rate Independence & Sub-Millisecond Latency:**
   - Virtual CDC UART ignores host baud rate completely: `9600` (`0.144 ms`), `115200` (`0.130 ms`), and `921600` (`0.126 ms`) all returned `fd12030000` identically.
   - 20-sample `0xFD` round-trip latency: `min=0.057 ms`, `median=0.107 ms`, `max=0.154 ms` (`~9,300 cmd/s` over `512 B` High-Speed bulk pipes).
3. **Post-Handshake Echo Contract (Root Cause of SPFT V6 `BRom protocol error`):**
   - On a fresh plug, `A0 0A 50 05` expects bitwise inverse (`5F F5 AF FA`).
   - Once synced, sending `0xA0`, `0x0A`, `0x50`, `0x05`, or unhandled 1-byte values (e.g., `0x00`, `0x04`, `0x53`, `0x4C`, `0x41`) echoes each byte **verbatim** (`a0`, `0a`, `50`, `05`, `00`) without breaking state (`0xFD` immediately returns `fd12030000`).
   - Cross-check with `C:\ProgramData\SP_FT_V6_Logs` (`11-14-2026` on `COM4` & `11-30-2026` on `COM8`):
     - Re-opening an already-synced port in SPFT V6 yields `Tx-> A0` / `<-Rx A0` -> `BRom protocol error: ACK 0x5F != 0xA0`.
     - Re-opening a post-`0xD7 -> 0x1D0D` halted port yields `Tx timeout in 30000ms`.
4. **Dangling `0xE3` Exit & Single-Attempt SLA Behavior:**
   - In `host_0.log` (`14:42:49`), when `SLA_Challenge.dll` rejects, `flash.dll` transmits `u32 response_len = 4` (`00 00 00 04`); BROM echoes `00 00 00 04` and immediately exits `0xE3` with status `0x701E` (`BROM_SCMD_SLA error`).
   - Replicating a clean `0xE3` abort on live `COM8` exited `0xE3` back to the working command loop (`0xFD -> fd12030000`) **without unplugging USB**. A subsequent `0xE3` call in the same boot session returned `st1=0x1D0C` (`NO_AUTH_NEEDED`), while `0xD1` remained blocked at `st1=0x1D08` (meaning SLA permission stays enforced).
5. **Idle & Session Longevity:**
   - Single continuous USB session (`LastArrivalDate: 22:40:56` -> `22:54:47`, **`>14` minutes**) remained present and responsive across ~75 s pre-handshake idle and >13 min of active probes **with zero WDT reboots**, even though WDT register `0x1c007000` was never written (`k4lp` noted `0x1c007000` returns `0x1D02` on `0x1203`).

---

## 4. Verification Summary

- `python -m py_compile tools\brom_probe\probe_port_behavior.py`: **PASS**
- `python tools\brom_probe\probe_port_behavior.py --help`: **PASS**
- `python tools\brom_probe\probe_port_behavior.py --wait 3`: **PASS** (full live `COM8` USB descriptor + CDC/BROM behavior capture)
- `python tools\brom_probe\probe_port_behavior.py --watch-idle 1`: **PASS**
- `python tools\brom_probe\test_xiaomi_auth_and_da_offline.py`: **Re-verified before push**
