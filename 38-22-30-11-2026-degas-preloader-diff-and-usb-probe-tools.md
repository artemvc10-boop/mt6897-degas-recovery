# `degas` Preloader Disassembly Diff, Root Image Check & USB/BROM Probe Tools

**Timestamp:** `2026-11-30 22:38 (+07:00)`
**Scope:** Static comparison of `D:\PortWork\stock` root images vs `ENG` vs `OS3.0.305.0`, AArch64 disassembly of `ENG` vs `OS3.0.305.0` `preloader_degas.bin`, Windows USB driver check, and implementation of non-halting live probe tools.

---

## 1. Root Stock Image Audit (`Executed`)

| Image | `D:\PortWork\stock\` (`sha256[:12]`) | `ENG degas305` (`sha256[:12]`) | `OS3.0.305.0` (`sha256[:12]`) | Match |
| --- | --- | --- | --- | --- |
| `boot.img` | `f4728c0d7106` | `46d61dbfd60b` | `f4728c0d7106` | Matches `OS3.0.305.0` |
| `vbmeta.img` | `e54f4eaf29ab` | `a71a4080b133` | `e54f4eaf29ab` | Matches `OS3.0.305.0` |
| `lk.img` | `299f73867e22` | `c904d9a626d2` | `8282370b7889` | Different build in root |
| `tee.img` | `a188183e9d38` | `6e76096c2692` | `31e520319d55` | Different build in root |
| Preloader | `preloader_raw.img` (`753,664` B, `82854aa471ed`) | `preloader_degas.bin` (`774,284` B, `776f51b2f4a8`) | `preloader_degas.bin` (`750,516` B, `aa54ab2b6b3d`) | `preloader_raw.img` = `OS305` preloader + `3,148` trailing `0x00` bytes |

---

## 2. AArch64 `preloader_degas.bin` Diff (`Executed`)

Both preloaders share `FILE_INFO load=0x2000f10`, `hdr_len=0xf0` (AArch64 base `0x2001000`), `sig_len=0x66c`:

- **`ENG preloader_degas.bin` (`774,284` B):**
  - Preserves the `A0 0A 50 05` handshake table (`file 0x9bb68`) and full USB download handler strings (`usbdl_verify_da`, `usbdl_send_da`, `USB CDC ACM for preloader`, `platform/mt6897/src/core/download.c`).
  - `0x2009668..0x2009734` checks `usbdl_verify_enabled()`: when disabled, `0x2009678` logs `"usbdl_vfy_da:disabled\n"` (`va=0x2089ca3`), clears `w27`, and sets `da_verified = 1` (`0x20e7128`); otherwise verifies signature at `0x2069824` (`0x1D10` / `0x1D18` / `0x7024`).
- **`OS3.0.305.0 preloader_degas.bin` (`750,516` B):**
  - Drops `A0 0A 50 05` and all `usbdl_verify_da` / `usbdl_send_da` strings.
  - Key check at `0x204d2ac..0x204d308` probes hardware GPIO/key IDs (`0x11`, `0x0`, `0x8`, `0x11`), logging `"download keys are pressed"` (`0x204d2ec`), alongside `"before bldr_handshake"` (`0x204f188`) and `"Force brom download recovery success"` — forcing fallback into BootROM when download keys are pressed.

---

## 3. Driver, `BROM_LOG` (`F0: 102B 0000`) & USB Stack Status (`Observed`)

- `Win32_PnPSignedDriver` confirms `MediaTek USB Port (COM8)` (`USB\VID_0E8D&PID_0003\8&F2CB6FA&0&8`) uses `oem63.inf` driver version **`3.0.1512.0`** (`01.04.2023`, no HVCI error `0xC000026C`).
- `pyusb` with `libusb0` sees `backend=True` (`0` devices, since `oem63.inf` owns `PID_0003`); `libusb1` is absent.
- Windows PnP history also records phantom entries `PID_2000` (`COM5`, PreLoader) and `PID_2001` (`COM6`, DA) on an alternate hub port, motivating a live millisecond-level enumeration test on `degas` across no-button / single-button boots.
- Live `0xFF` quick probe on still-enumerated `COM8` returned `SerialTimeoutException: Write timeout`, confirming BROM remains halted post-`0x1D0D` until physical USB replug.

---

## 4. New Tools Delivered & Tested (`Executed`)

- [`tools/brom_probe/watch_degas_usb.py`](tools/brom_probe/watch_degas_usb.py): `40ms` SetupAPI + COM arrival watcher for `0E8D:0003`, `0E8D:2000`, `0E8D:2001`, and `18D1:D00D`.
- [`tools/brom_probe/probe_brom_readonly.py`](tools/brom_probe/probe_brom_readonly.py): non-halting BROM query sweep (`0xFE`, `0xFF`, `0xFD`, `0xFC`, `0xDF`, `0xD8`, `0xE1`, `0xE7`, optional `0xE2` & `0xE3`, optional terminal `0xD1`).
- Verification: `python -m py_compile` exit `0`; `watch_degas_usb.py --history` and `--seconds 1` enumerated `COM8` in `4ms`; `probe_brom_readonly.py --help` exit `0`.
