# Live `USBPcap4` Verification & `CAPTURE_USB_FOR_PHOENIX.ps1` Default Hub Pinning

**Timestamp:** `2026-12-01 20:01 +07:00` (`01-20-01-12-2026`)  
**Status:** **Verified on Live `.pcap` (`2730` URBs decoded cleanly)** — `USBPcap4` (`bus=4, dev=8`) confirmed as the exact capture hub for the `degas` `0E8D:0003` (`COM8`) cable.  
**Safety State:** Zero `.pcap` binaries committed to git (stored outside repo under `D:\PortWork\`); phone unplugged cleanly; `10` Phoenix credits untouched.

---

## 1. Live Multi-Hub Capture Results (`degas_cap_20261201_195850_hub1..4.pcap`)

Running the elevated `USBPcap1..4` multi-hub capture while entering BROM with the user's motherboard cable yielded:
- `hub1.pcap`: `24` bytes (header only)
- `hub2.pcap`: `24` bytes (header only)
- `hub3.pcap`: `314` bytes (no `0E8D:0003`)
- `hub4.pcap` (`USBPcap4`): **`541,783` bytes** (`2,730` URB records parsed cleanly by [`tools/brom_probe/usbpcap_urb_audit.py`](tools/brom_probe/usbpcap_urb_audit.py))

Filtering `--dev 8` (`bus_dev_ep = 4:8:...`) reconstructed the full live `0E8D:0003` BootROM USB arrival and driver attachment sequence:
- `3.345–5.571 ms`: `GET_DESCRIPTOR(DEV[0])` -> `12011001020000408d0e0300000100000001` (`VID 0x0E8D`, `PID 0x0003`)
- `5.765–12.568 ms`: `GET_DESCRIPTOR(CFG[0])` (`67` B CDC ACM descriptor `090243000201008000...`)
- `12.768–17.731 ms`: `SET_CONFIGURATION (1)`
- `17.935–22.561 ms`: `GET_LINE_CODING` (`00c20100000008` = `115200 8N1`) & `SET_CONTROL_LINE_STATE (0x0000)`
- `534.362–547.752 ms`: `usb2ser.sys` queued `8` IN Bulk URBs (`EP 0x81`) + `1` IN Interrupt URB (`EP 0x83`), cleanly cancelled (`0xc0010000`) upon cable removal.
- Also identified `bus 4, dev 4` (`4:4:0x02`, `1920`-byte periodic ISO audio stream) sharing `USBPcap4` — harmless during capture and trivially ignored via `--dev <N>` when decoding.

---

## 2. Updated Default Hub in `prepare_recovery_kit.py`

Updated [`tools/brom_probe/prepare_recovery_kit.py`](tools/brom_probe/prepare_recovery_kit.py) and re-staged `D:\PortWork\degas_recovery_ready\CAPTURE_USB_FOR_PHOENIX.ps1` (`PS1_PARSE_ERRORS=0`):
- Pressing `Enter` now defaults straight to **hub `4` (`USBPcap4`)** in foreground mode (so stopping with `Ctrl+C` after Phoenix finishes flushes the `.pcap` trailer cleanly without extra audio/other-hub files), while typing `all` remains available if switching USB ports later.

---

## 3. Verification Results

- `usbpcap_urb_audit.py --decode ...\degas_cap_20261201_195850_hub4.pcap --dev 8` -> decoded `2730` total URBs (`30` shown for `dev 8`), zero parser errors.
- `prepare_recovery_kit.py --self-test` (`expected_asset_count: 8`), `--verify` (`all_ok: true`), and `PS1_PARSE_ERRORS=0`.
- `test_xiaomi_auth_and_da_offline.py` (`rc=0`), `usbpcap_urb_audit.py --self-test` (`rc=0`), and repository leak/binary scan clean (`Forbidden binary hits: []`, `SECRET_CHAT_HITS: []`; `usbdk_raw_audit.py --self-test` unsupported -> expected `rc=2`).
