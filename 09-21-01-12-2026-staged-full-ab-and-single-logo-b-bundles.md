# Staged Hardlinked `full_ab_os305` Both-Slots Bundle & Fixed `single_logo_b` Scatter

**Timestamp (local):** `09-21-01-12-2026` (`2026-12-01 21:09 +07:00`)  
**Tool Updated:** [`tools/brom_probe/prepare_recovery_kit.py`](tools/brom_probe/prepare_recovery_kit.py)  
**External Staged Output (outside git):** `D:\PortWork\degas_recovery_ready\`

---

## 1. Key Discovery in Stock `OS3.0.305.0` Directory: Official `scatter_full_ab.txt`

Inspecting `OS3.0.305.0/images/scatter_full_ab.txt` (`62` `<is_download>true</is_download>` rows) confirmed Xiaomi's own build scripts already support symmetric `_a` + `_b` flashing (`logo_b -> logo.bin`, `lk_b -> lk.img`, `boot_b -> boot.img`, `tee_b -> tee.img`, etc., while leaving `misc` `file_name: NONE / is_download: false`). However, `scatter_full_ab.txt` marked `_b` rows `operation_type: INVISIBLE` and omitted `efuse`/`userdata`, and `Phoenix v10.6.0` parses `MT6897_Android_scatter.xml`.

Size validation across all `28` `*_b` partitions in `MT6897_Android_scatter.xml` (`UFS`) confirmed `0` oversize mismatches (`Oversize errors: []`, including `logo.bin` `3,469,376` B inside `logo_b` `0x3000000` / `48 MiB`).

---

## 2. Changes in [`tools/brom_probe/prepare_recovery_kit.py`](tools/brom_probe/prepare_recovery_kit.py)

Added XML/TXT/metadata builders and zero-copy NTFS hardlink staging inside `stage_bundle`:

1. **`build_single_logo_b_scatter_xml`** (fixes `single_logo_b/MT6897_Android_scatter.xml`): sets **only** `logo_b` (`SYS80`, `UFS_LU2 @ 0x77400000`) to `file_name=logo_b.img`, `is_download=true`, `operation_type=UPDATE`, `is_upgradable=true`, disabling all other partitions (`NONE / false / INVISIBLE`).
2. **`build_full_ab_scatter_xml`, `build_full_ab_scatter_txt`, and `build_full_ab_metadata`**: creates `D:\PortWork\degas_recovery_ready\full_ab_os305\images\` using `os.link` NTFS hardlinks (`43` hardlinks, `0` copies -> `0` extra disk bytes over the `~10.8 GiB` stock ROM, leaving `D:\PortWork\stock` untouched).
   - Enables **`64`** UFS partitions (`preloader_a/b`, all `28` `*_a` and all `28` `*_b` pairs using stock `OS3.0.305.0` images with `operation_type=UPDATE` / `is_upgradable=true`, `efuse`, `super`, `countrycode_a/b`, `rescue`, `userdata`).
   - Leaves `misc` untouched (`NONE / false / INVISIBLE`), preserving stock `preloader_degas.bin`.
   - Synchronizes `scatter_checksum.xml` (`64` `<file>` tags matching UFS download order) and `crclist.txt` (`55` lines including `logo_b`, `lk_b`, etc.).
3. Updated `RECOVERY_CHECKLIST.txt` and expanded `run_self_test()` to assert `build_single_logo_b_scatter_xml`, `build_full_ab_scatter_xml`, and `build_full_ab_scatter_txt`.

---

## 3. Verification Results

- `python tools/brom_probe/prepare_recovery_kit.py --self-test`: `rc=0` (`SELF_TEST PASS: {'expected_asset_count': 8, 'single_dl': ['logo_b'], 'ab_enabled': 2}`).
- `python tools/brom_probe/prepare_recovery_kit.py --stage D:\PortWork\degas_recovery_ready`: `rc=0`, staged `single_logo_b` (`5` verified files, `logo_b.img` `sha256: 6547a307...`) + `full_ab_os305/images` (`64` UFS partitions, `43` hardlinks, `0` copies).
- XML/CRC cross-check: `single_logo_b` enables strictly `[('logo_b', 'logo_b.img', 'UPDATE')]`; `full_ab_os305/images` enables `64` existing images matching `scatter_checksum.xml` order `1:1`, `crclist.txt` (`55` lines), and `misc = ('misc', 'NONE', 'false', 'INVISIBLE')`.
- **Unverified in `Phoenix v10.6.0` GUI:** operator offline load test (`0` credits, phone unplugged) picking `D:\PortWork\degas_recovery_ready\full_ab_os305\images` in `Firmware` (or `single_logo_b\MT6897_Android_scatter.xml` in `Partition Manager -> Load`).
