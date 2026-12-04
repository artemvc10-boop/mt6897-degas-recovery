# Xiaomi 14T (`degas`) Verified Alive & Booted on USB (`OPLUS` Port / ADB)

**Date/Time:** `2026-12-04 22:07–22:08 +07:00`  
**Target:** Xiaomi 14T (`degas`, `2406APNFAG`, `MT6897`)

---

## 1. Observed Windows USB & ADB State

1. **Windows PnP (`Get-PnpDevice -PresentOnly`):**
   - Composite USB device `USB\VID_2717&PID_FF48\<DEVICE_USB_SERIAL>` (`Status: OK`):
     - `MI_00`: `WPD` — `OPLUS MTP Device`
     - `MI_01`: `AndroidUsbDeviceClass` — `Android Composite ADB Interface`
   - `HKLM:\HARDWARE\DEVICEMAP\SERIALCOMM`: `None` (no BROM `VID_0E8D&PID_0003` or `COM` port active — device booted cleanly into Android).
2. **ADB Verification (`adb devices -l` & read-only `getprop`):**
   - Device entry: `<DEVICE_USB_SERIAL> device product:degas_global model:2406APNFAG device:degas transport_id:1`
   - `ro.product.device`: `degas`
   - `ro.product.model`: `2406APNFAG`
   - `ro.product.brand`: `OPPO`
   - `ro.hardware` / `ro.board.platform`: `mt6897` / `mt6897`
   - `ro.build.display.id`: `PLG110_17.0.0.105(CN01)_<BUILDER_TAG>`
   - `ro.boot.slot_suffix`: `_b`
   - `ro.boot.vbmeta.device_state`: `locked`
   - `ro.boot.flash.locked`: `1`
   - `ro.build.version.release`: `17`

---

## 2. Assessment

- The previously `0E8D:0003`-locked `degas` (`F0: 102B 0000` on slot `_b`) is **booted and live over USB ADB** (`2406APNFAG` on `mt6897`, active slot `_b`), running an `OPLUS`/`ColorOS` Android 17 port (`PLG110_17.0.0.105(CN01)`) while presenting Xiaomi USB `VID_2717&PID_FF48`.
- `ro.boot.vbmeta.device_state=locked` / `ro.boot.flash.locked=1` in Android userspace `getprop` on a custom `OPPO`/`degas` port typically reflects props spoofing (`resetprop`/Integrity hide) or MTK userspace reporting; physical lock state can be checked separately if needed.
