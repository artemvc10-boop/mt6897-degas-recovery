# Phoenix Flash Screenshot Sequence & Persistent Log Audit (`2026-12-04`)

**Date/Time:** `2026-12-04 22:15–22:17 +07:00`  
**Target:** Xiaomi 14T (`degas`, `MT6897`)

---

## 1. Local Persistent Log Search (`Executed`)

Searched `<LOCAL_APPDATA>\PhoenixTool`, `<LOCAL_APPDATA>\Temp`, `<APPDATA>`, `<PROGRAMDATA>\SP_FT_Logs`, `<PROGRAMDATA>\SP_FT_V6_Logs`, `<USER_DOWNLOADS>`, and `<USER_DOCUMENTS>` for logs created `2026-12-03 19:00` – `2026-12-04 22:17`:
- `<LOCAL_APPDATA>\PhoenixTool` contains only static `ssl\` runtime DLLs (`libssl-3.dll`, `libcrypto-3.dll`, `vcruntime140.dll`, modified `2026-11-14`) — zero flash logs.
- `<PROGRAMDATA>\SP_FT_Logs` (`last write: 2026-11-30`) and `<PROGRAMDATA>\SP_FT_V6_Logs` (`last write: 2026-12-02 23:34`) contain no entries from the `2026-12-04` Phoenix flash session.
- **Conclusion:** Phoenix prints its flash console live in-memory without writing persistent `.log` files to `SP_FT_V6_Logs` or `%LOCALAPPDATA%\PhoenixTool`.

---

## 2. Verified Partition Sequence from Owner Screenshot (`Observed`)

From the live Phoenix UI capture (`MediaTek USB Port (COM9)`, `Auto` enabled, `FUNCTION : Flash Firmware`, progress `2%`):
- Successfully completed (`... OK`) on slot `_b` before writing `super`:
  - `spmfw_b`, `mcf_ota_b`, `audio_dsp_b`, `pi_img_b`, `dpm_b`, `scp_b`, `ccu_b`, `vcp_b`, `sspm_b`, `mcupm_b`, `gpueb_b`, `apusys_b`, `mvpu_algo_b`, `gz_b`, `lk_b`, `boot_b`, `vendor_boot_b`, `init_boot_b`, `connsys_bt_b`, `connsys_wifi_b`, `connsys_gnss_b`, `dtbo_b`, **`logo_b`**, `tee_b`.
- Followed immediately by `Flashing super ...` (`2%`), after which the device restored boot logo and booted cleanly.
