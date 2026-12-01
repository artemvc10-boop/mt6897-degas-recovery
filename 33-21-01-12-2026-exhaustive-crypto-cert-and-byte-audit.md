# Exhaustive Cryptographic Certificate, `AVB2`, `PGPT_UFS`, and Byte-Parity Audit of `full_ab_os305`

**Timestamp (local):** `33-21-01-12-2026` (`2026-12-01 21:33 +07:00`)  
**Target Audited:** `D:\PortWork\degas_recovery_ready\full_ab_os305\images` (and `single_logo_b`) vs stock `degas_global_images_OS3.0.305.0.WNEMIXM_16.0/images`  
**Audit Scripts:** `exhaustive_preflight_audit.py` / `exhaustive_preflight_stages3_6.py` / `deep_crypto_cert_check.py` (scratch)

---

## 1. Full Byte-Parity, NTFS Inode, `ADD32`, and `CRC32` Verification (`43/43` + `4/4` Metadata)

1. **NTFS hardlink inode & cryptographic hash parity:** All `43/43` binary/reference files (`DA_BR.bin`, `flash.xml`, `flash.xsd`, `PGPT_UFS`, `anti_version.txt`, `sparsecrclist.txt`, `preloader_degas.bin`, `logo.bin`, `lk.img`, `tee.img`, `dtbo.img`, `modem.img`, `super.img` `8,848,218,284` B, `userdata.img` `1,697,190,596` B, etc.) share identical `(st_dev, st_ino, st_size)` with `stock` and passed full-file `SHA-256`, `zlib.crc32`, and 32-bit little-endian word-sum (`ADD32`) computation (`super.img` `sha256: 1e8cf2764c745f0e...` `add32: 0x6ce4c75a`; `userdata.img` `sha256: 0094608308cb1bc7...` `add32: 0x15a2f5bf`; `DA_BR.bin` `sha256: 8a3ea1c154fae38b...` `add32: 0xa90f19bc`).
2. **Generated metadata files (`4/4`):**
   - `MT6897_Android_scatter.xml` vs `stock`: diffing all `194` `<partition_index>` elements (`EMMC` + `UFS`) confirmed strictly the `28` newly enabled `*_b` slots (`186` tag edits across `file_name`, `is_download`, `operation_type`, `is_upgradable`, `empty_boot_needed`), with `0` stray modifications anywhere else.
   - `scatter_checksum.xml`: all `64/64` entries match the actual computed `uint32_t` LE `ADD32` sums (`preloader_degas.bin = 0x371811b4`, `logo.bin = 0xbb9241f9`, etc.) and `stock`.
   - `crclist.txt`: all `54/54` partition lines (`CRC-LIST` excluded) match `zlib.crc32` (`preloader1/2 = 0xe696b373`, `logo_a/b = 0xf5f0c42e`, etc.) with `_a == _b`.
   - `sparsecrclist.txt`: exact hardlink to `stock` (`sha256: 53e3185f2cadd7d8...`, `super` `67` + `userdata` `13` CRCs).

---

## 2. Binary `PGPT_UFS` Alignment & Zero-Overlap Audit

Parsed `PGPT_UFS` (`20,480` B, `EFI PART` at `0x0`, `cur_lba = 1`, `entries_lba = 2`, `128` entries x `128` B at `0x1000`, `4096`-byte UFS sectors -> `93` `UFS_LU2` partitions):
- All `64/64` downloaded partitions in `full_ab_os305/images/MT6897_Android_scatter.xml` match binary `PGPT_UFS` start offsets and sizes `100%` (`userdata` dynamic placeholder `(0, 0)` verified immediately after `blackbox` ending at `0x2e97ff`, i.e. `0x2e9800000`).
- Partition range overlap sweep across `UFS_LU0`, `UFS_LU1`, and `UFS_LU2`: **zero** overlaps.

---

## 3. End-to-End Cryptographic Signature Chain Verification (`43` MTK Triples + `8` `AVB2` + `Preloader`)

1. **MediaTek `cert1` -> `cert2` -> Header & Payload `RSA-PSS-2048 + SHA-256` (`43/43` triples):**
   - Verified every ASN.1 DER `cert1` self-signature (`RSA-PSS`, `MGF1-SHA256`, `saltlen=32`) across all `21` `0x58881688` images (`apusys`, `audio_dsp` `6`, `ccu`, `connsys_bt/gnss/wifi`, `dpm` `3`, `efuse`, `gpueb` `2`, `gz` `3`, `lk` `5`, `logo`, `mcupm` `2`, `modem` `3`, `mvpu_algo`, `pi_img`, `scp` `2`, `spmfw`, `sspm`, `tee` `3`, `vcp` `2`) plus `dtbo.img` (`1`).
   - All `43/43` triples share **one** consistent Xiaomi root public key (`sha256: 0035546f887cdf92...`).
   - Verified `cert1.pk2 == cert2.pubkey`, verified every `cert2` `RSA-PSS-2048` signature under `pk2`, and verified both `OID .2.4` (`hdr_sha256`) and `OID .2.1` (`aligned body_sha256` / `dtbo` `0x20..0x159e0`) for every triple (`0` mismatches, `0` non-zero trailing garbage).
2. **`AVB2` Root-of-Trust RSA-2048 (`PKCS#1 v1.5 + SHA-256`) & Descriptor Hashes (`8/8`):**
   - `vbmeta.img`, `vbmeta_system.img`, `vbmeta_vendor.img`, `boot.img`: `RSA-2048` signatures verified cleanly under consistent public key (`pk_sha256: c5d3c71bc70d...`).
   - `vendor_boot.img`, `init_boot.img`, `dtbo.img`, `countrycode.img`: `AVBf` footers (`algo=0`) + payload SHA-256 digests match the signed `vbmeta.img` descriptors (`0` mismatches).
3. **`single_logo_b` fallback bundle & `DA_BR.bin`/`preloader_degas.bin`:**
   - `single_logo_b/MT6897_Android_scatter.xml` enables strictly `logo_b -> logo_b.img` (`0x77400000`, `0x3000000`, `sha256: 6547a307...604c`, exact `logo.bin` prefix + zero pad).
   - `DA_BR.bin` (`MTK_DA_v6_2025-07-14`) and `preloader_degas.bin` (`MMM\x01` GFH) match `stock` 1:1.

---

## 4. Go / No-Go Verdict

**GO (all offline checks passed, `0` errors).** Only live device execution (`Phoenix` BROM SLA/DA session once `Xiaomi MTK V6 New Sec` turns `ONLINE`) remains unexecuted until server availability; pause `RUN_PHOENIX_WATCHER.ps1` / Telegram auto-clicker before clicking `FLASH`.
