# Live Recovery Cable Verification & `USBPcap` Multi-Hub Capture Upgrade

**Timestamp:** `2026-12-01 19:57 +07:00` (`57-19-01-12-2026`)  
**Status:** **Verified on Live Hardware (`COM8`) + Offline Checks PASS** (`0E8D:0003` enumerated cleanly over `@oem63.inf` on motherboard `Hub_#0004` without `libusb0` filter; `USBPcap1..4` multi-hub capture staged outside git).  
**Safety State:** Read-only SetupAPI + Registry watch (`0` bytes written to device); `10` Phoenix credits untouched.

---

## 1. Live Hardware Test on Target Cable (`watch_degas_usb.py`)

Updated [`tools/brom_probe/watch_degas_usb.py`](tools/brom_probe/watch_degas_usb.py) with `inspect_usb_instance_details()` (SetupAPI + Registry + `cfgmgr32.dll` `CM_Get_Parent`) and `--settle-after-arrive` and observed live hardware arrival on the user's motherboard cable:

```text
[19:56:30.345] ARRIVE   USB  [MediaTek BootROM (BROM)] MediaTek USB Port (COM8) | USB\VID_0E8D&PID_0003\8&F2CB6FA&0&8
[19:56:30.346] DETAILS  {'FriendlyName': 'MediaTek USB Port (COM8)', 'LocationInformation': 'Port_#0008.Hub_#0004', 'Mfg': '@oem63.inf,%mediatek%;MediaTek Inc.', 'Service': 'wdm_usb', 'PortName': 'COM8', 'ParentHub': 'USB\\ROOT_HUB30\\7&DACBA&0&0', 'ParentController': 'PCI\\VEN_1022&DEV_43F7&SUBSYS_11421B21&REV_01\\6&2766D23F&0&00600011'}
[19:56:30.346] ARRIVE   COM:COM8 [MediaTek BootROM (BROM)] MediaTek USB Port (COM8) | USB VID:PID=0E8D:0003 SER= LOCATION=1-8
[19:56:35.040] REMOVE   USB  [MediaTek BootROM (BROM)] MediaTek USB Port (COM8) | USB\VID_0E8D&PID_0003\8&F2CB6FA&0&8
[19:56:35.041] REMOVE   COM:COM8 [MediaTek BootROM (BROM)] MediaTek USB Port (COM8) | USB VID:PID=0E8D:0003 SER= LOCATION=1-8
```

### Observed Conclusions
1. **Clean driver binding on chosen port:** Enumerated cleanly as **`COM8`** via `@oem63.inf` (`MediaTek Inc.`, `wdm_usb` -> `usb2ser.sys`) with **no** `libusb0` upper filter (unlike legacy `Port_#0001.Hub_#0003` / `COM3`).
2. **Exact controller & hub lineage:** Port sits on `Port_#0008.Hub_#0004`, parent `USB\ROOT_HUB30\7&DACBA&0&0` (`PCI\VEN_1022&DEV_43F7\...`).
3. **USBPcap kernel correlation:** `HKLM\SYSTEM\CurrentControlSet\Services\USBPcap\Enum` lists `USBPcap` running across all four controllers (`USBPcap1..4` via `QueryDosDeviceW`, with `DEV_43F7` / `7&DACBA&0&0` appearing at controller/hub index 4 -> `Hub_#0004`). Non-admin `CreateFileW(\\.\USBPcap4)` returned `err=5` (`ACCESS_DENIED`), confirming Administrator elevation is required to record `.pcap` files.
4. **Connection duration:** Device remained present for `~4.70 s` (`19:56:30.345 -> 19:56:35.040`) with no transient `2000`/`2001` transition during the unplug cycle.

---

## 2. `USBPcap` Capture Helper Upgrade (`prepare_recovery_kit.py`)

Updated [`tools/brom_probe/prepare_recovery_kit.py`](tools/brom_probe/prepare_recovery_kit.py) and re-staged `D:\PortWork\degas_recovery_ready\CAPTURE_USB_FOR_PHOENIX.ps1`:
- Enumerates all live `USBPcap*` DOS devices (`USBPcap1..USBPcap4`) via `QueryDosDeviceW` (`-b 33554432` = `32 MiB` ring buffer).
- Adds automatic UAC elevation (`Start-Process -Verb RunAs`) and PowerShell `Parser::ParseFile` verification (`PS1_PARSE_ERRORS=0`).
- Supports either choosing a single hub (`4` for `Hub_#0004`) or pressing `Enter` (`all`) to capture `USBPcap1..4` in parallel into timestamped `D:\PortWork\degas_cap_<ts>_hub<N>.pcap` files without guessing.

---

## 3. Verification Results

- `python -m py_compile tools/brom_probe/prepare_recovery_kit.py tools/brom_probe/watch_degas_usb.py` -> **exit `0`**.
- `prepare_recovery_kit.py --self-test` (`expected_asset_count: 8`), `--verify` (`all_ok: true`), and `--stage D:\PortWork\degas_recovery_ready` -> **exit `0`**, `PS1_PARSE_ERRORS=0`.
- `watch_degas_usb.py` live `180s` wait with `--settle-after-arrive 10` -> cleanly captured `COM8` (`0E8D:0003`) arrival, driver, and removal.
- `test_xiaomi_auth_and_da_offline.py` (`rc=0`), `usbpcap_urb_audit.py --self-test` (`rc=0`), and repository leak/binary scan (`Forbidden binary hits: []`) all passed (`usbdk_raw_audit.py --self-test` unsupported -> expected `rc=2`).
