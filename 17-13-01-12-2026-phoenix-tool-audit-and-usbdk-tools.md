# Phoenix Service Tool v10.6.0 Service Audit & Windows USB/UsbDk Driver Stack Audit (`degas` / `MT6897`)

**Date / Time:** 2026-12-01 13:17 (local time, `17-13-01-12-2026`)
**Scope:** Evaluation of all online vs offline services in `Phoenix Service Tool v10.6.0` against `degas` (`MT6897`) hardware/ENG-ROM findings, plus host Windows 11 HVCI / `UsbDk` / `USBPcap` / `usb2ser.sys` driver audit and tooling (`usbdk_raw_audit.py`, `usbpcap_urb_audit.py`).

---

## 1. Phoenix Service Tool v10.6.0 — Compatibility Audit for `degas` (`Observed` + `Reasoned`)

Account state observed at test time: `<USERNAME_REDACTED>`, **`Credit: 10`**.
Selected target: **`Xiaomi 14T (degas)`**, loaded with `OS3.0.305.0` DA (`DA_BR.bin`) & scatter.

Attempting `FLASH` failed before USB communication with:
```text
Checking server... FAIL ( Server Offline )
```
Because `degas` (`MT6897`, `hw=0x1203`, `0xD8=0xE7`) maps to **`Xiaomi MTK V6 New Sec` (`Credit: 10`, `OFFLINE`)**.

### 1.1 Audit of Every Currently `ONLINE` Service in the Tool

| Service Name | Cost | Status | Usability for Bricked `degas` (`VID_0E8D&PID_0003`) |
| --- | --- | --- | --- |
| **`Xiaomi MTK V6 New Sec`** | **10** | **OFFLINE** | **Required path** for `degas` BROM `0xE3` + Stock Stage-2 `sla_ex_cmd`. Keep all `10` credits intact for when this server returns online. |
| `Xiaomi MTK V6 Old Sec` | 4 | ONLINE | **Incompatible / high credit-loss risk.** Targets earlier MTK V6 models/keysets (`old_auth_sv5` tier). Even though local `FACTORY-DEGAS-0801` ENG `DA_BR.bin` uses `auth_sv5.auth @ 0x6d0` and lacks Stage-2 `sla_ex_cmd`, `MT6897` hardware BootROM enforces `0xE3` RSA-2048 SLA **before** DA upload (`0xD7 -> 0x1D0D`), and Phoenix routes `degas` to `New Sec`. Sending `0xE3` from an `Old Sec` model key risks `0x701E` + losing `4` credits (`10 -> 6`, blocking `New Sec`). |
| `Xiaomi Fastboot to EDL` | 1 | ONLINE | **Not usable.** Requires live Fastboot (`18D1:D00D`, proven absent on `degas`) and Qualcomm EDL (`9008`), not MediaTek. |
| `Xiaomi Assistant FRP` | 8 | ONLINE | **Not usable.** Requires Android Recovery Mi Assistant sideload mode; dead in `0003` BROM. |
| `Xiaomi QC Auth` | 6 | ONLINE | **Not usable.** Qualcomm Firehose EDL (`9008`) only; `degas` is MediaTek `MT6897`. |
| `Xiaomi UBL Unlock ( India )` | 4 | ONLINE | **Not usable.** Bootloader unlock server/Fastboot workflow; cannot flash dead `0003` BROM. |
| `Xiaomi Premium Checker` | 0.5 | ONLINE | **Diagnostics only (IMEI/SN cloud check).** Useful only to check Find-My-Device (`FMD`) / region from box IMEI — **do not run**, because spending `0.5` leaves `9.5` credits (< `10` required for `MTK V6 New Sec`). |
| `Oplus Premium Checker` / `T - MTK Auth` / `T - SPRD Auth` / `Transsion FW Download` | 0.5–10 | ONLINE | **Wrong OEMs** (Oppo/OnePlus/Transsion Tecno/Infinix/Itel); incompatible keys/endpoints. |

### 1.2 UI Tabs & ENG vs Stock Firmware Guidance When `New Sec` Returns Online

- **UI Tabs (`Flash`, `Service`, `Fastboot`, `Mi Assistant`, `EFS`, `Partition Manager`, `Utility`):**
  - `Fastboot`, `Mi Assistant`, and `EFS` require booted modes or Qualcomm hardware.
  - `Flash`, `Service`, `Partition Manager`, and MTK `Utility` operations on `degas` all depend on the exact same `Xiaomi MTK V6 New Sec` BROM/DA server handshake.
- **ENG ROM (`FACTORY-DEGAS-0801`) vs Stock (`OS3.0.305.0`):**
  - Do **not** blindly substitute `FACTORY-DEGAS-0801` ENG firmware when `MTK V6 New Sec` comes online unless explicitly needed for factory diagnosis: `OS3.0.305.0` `MT6897_Android_scatter.xml` (`Executed` check) already protects calibration/identity partitions (`nvcfg`, `persist`, `protect1`, `protect2`, `proinfo` = `PROTECTED, is_download=false`; `nvdata`, `seccfg` = `INVISIBLE, dl=false`; `nvram` = `BINREGION, dl=false`), while `preloader_a`, `preloader_b`, and `efuse` (`efuse.img`, `UPDATE`) have `is_download=true`. Never use `Format All`.
  - Why ENG `DA_BR.bin` doesn't rescue `MTK V6 Old Sec`: BootROM `0xE3` executes **on-chip before any external `DA_BR.bin` reaches SRAM** (`0xD7` is rejected with `0x1D0D`).

---

## 2. Host Windows 11 Driver Stack & USB Audit Tooling (`Observed` + `Executed`)

- **HVCI / VBS Status:** `VirtualizationBasedSecurityStatus=2`, `SecurityServicesRunning={2}`, `CodeIntegrityPolicyEnforcementStatus=2`. Unsigned kernel `.sys` drivers are blocked without disabling HVCI/enabling test signing.
- **Active USB Filter Stack:** `HKLM\SYSTEM\CurrentControlSet\Control\Class\{36fc9e60-...}\UpperFilters` = `{UsbDk, USBPcap}`. Both `UsbDk.sys` (`103,128 B`) and `USBPcap.sys` (`52,872 B`) are signed and `RUNNING`.
- **Installed MTK INFs:** `oem63.inf` (`MediaTek Inc.` `3.0.1512.0` -> `usb2ser.sys`) binds `0E8D:0003`, outranking pre-existing `libwdi` `WinUSB` INFs (`oem59.inf`, `oem60.inf`) and `libusb-win32` INFs (`oem55.inf`..`oem80.inf`).
- **`flash.dll` Imports (`SP_Flash_Tool_V6`):** Uses standard Win32 serial APIs (`CreateFileW`, `SetupComm`, `Get/SetCommState`, `SetCommTimeouts`, `EscapeCommFunction`, `PurgeComm`, `ClearCommError`, `ClearCommBreak`) rather than `WinUSB`/`libusb`.
- **`libusb1` + `UsbDk` Verified:** Using bundled `libusb-1.0.dll` (`LIBUSB_OPTION_USE_USBDK = 1`) works in **non-elevated user mode** (`9` USB devices enumerated live) and temporarily detaches `usb2ser.sys` per open/close without violating HVCI.
- **Compiler Toolchain Available:** MSVC `14.44.35207` (`cl.exe`) + Windows 10 SDK `10.0.26100.0` are installed for future native tooling if needed.

### New Audit Tools Added
1. [`tools/brom_probe/usbdk_raw_audit.py`](tools/brom_probe/usbdk_raw_audit.py) — per-open dynamic `UsbDk` raw USB bridge (`1 ms` arrival poll, `GET_LINE_CODING`, `EP 0x83` interrupt poll, raw Bulk `0x01/0x81`, optional `--test-reset` & `--check-reattach`). Verified with `py_compile` & `--help`.
2. [`tools/brom_probe/usbpcap_urb_audit.py`](tools/brom_probe/usbpcap_urb_audit.py) — `USBPcap` elevated capture command helper (`--capture-cmd`) + pure-Python `LINKTYPE_USBPCAP` (`249`) `.pcap` URB decoder (`--decode`). Built-in `--self-test` **PASS**.
