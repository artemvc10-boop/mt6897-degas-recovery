# DAA — Blocked & Broken Artifacts

## 1. `0xD7` Blocked by Pre-DA SLA (`Executed`)
On live `COM8`, even after `SendAuth (0xE2)` succeeded (`st2=0x0`), calling `0xD7` (`SEND_DA` header for ENG `DA_BR.bin` at `0x2000000`, `785,144` B, `sig_len=0x100`) returned `status: 0x1d0d`.
BootROM requires `0xE3` SLA clearance before accepting any DA payload.

## 2. Broken / Incomplete Local ROM Archives (`Executed`)
- `degas_eea_global_images_OS1.0.12.0.UNEEUXM_20241115.0000.00_14.0_eea_1ac4b87319.tgz` (`900,599,264` B): corrupted/truncated gzip (`tarfile` raises `Error -3 while decompressing data: invalid stored block lengths`).
- `degas_eng/degas_eng_parts/000.part..053.part`: 54-part split ZIP missing `PK\x05\x06` EOCD; its extracted contents already reside in `D:\PortWork\stock\degas305\`.
- `DA FILES MTK 2025 v13.rar` (`1,975,710,372` B): encrypted RAR5 headers requiring uploader password (cannot pass pre-DA `0xE3` `0x1D0D` regardless); `AuthFlashTool v1.3` (`MetaCore.dll`, `VMProtectSDK32.dll`) contains `0` plaintext references to `degas`/`MT6897`/`sla_ex`.
