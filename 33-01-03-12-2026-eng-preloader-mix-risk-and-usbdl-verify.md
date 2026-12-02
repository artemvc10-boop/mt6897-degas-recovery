# Risk Audit: Mixing `ENG preloader_degas.bin` (`2024`) Into Stock `OS3.0.305.0` (`2026`) Recovery

- **Date:** 2026-12-03 (`01:29–01:33 +07:00`)
- **Binaries Compared:**
  - `ENG`: `FACTORY-DEGAS-0801/images/preloader_degas.bin` (`774,284` B, `SHA-256[:16]: 776f51b2f4a86442`, build `20240801-024042`)
  - `OS3.0.305.0`: `degas_global_images_OS3.0.305.0.WNEMIXM_16.0/images/preloader_degas.bin` (`750,516` B, `SHA-256[:16]: aa54ab2b6b3d8c98`, build `20260916-135353`)

---

## 1. Disassembly & Header Findings (`Executed`)

1. **`usbdl_verify_enabled` (`0x207d468` in `ENG preloader_degas.bin`):**
   - `0x2009564` calls `0x207d468`, branching to `0x2009678` (`usbdl_vfy_da:disabled`) **only** when `w0 == 0`.
   - `0x207d468` inspects `[0x20f25b8]`: `0x22` delegates to `0x2082114`, `0x11` forces `1`, `0x00` returns `0`; when non-zero, `0x2009570` calls `0x2069838` (cryptographic DA signature verification, `0x7024` / `0x1D10` / `0x1D18`).
   - `0x2086878`/`0x208688c`/`0x20868a0` read eFuse register `0x11e80060` bits `1`, `2`, `3` (`SBC`, `DAA`, `SLA`).
   - Note also from prior `duchamp` audit (`16-22-30-11-2026`): Preloader `CVE-2026-20435` leaks `0xE1`/`0xE7` IDs unauthenticated, not full `0xD7` unsigned write bypass.
2. **Header & 2-Year Version Gap:**
   - First `0x160` bytes of the `0x66c` cert/sig trailer match between `ENG` (`@0xbca20`) and `OS3.0.305.0` (`@0xb6d48`), and both share `GFH` `0x0000..0x0008` structure.
   - However, `ENG` (`2024-08-01`, Android 14 era) predates `OS3.0.305.0` (`2026-09-16`, Android 16) by >2 years, and Preloader initializes `LPDDR5X` DRAM, UFS, `[SEC] ARB Fail`, `tee`, `gz`, and `lk`.

---

## 2. Recovery Decision (`1`-Attempt Rule)

- **Do NOT substitute `ENG preloader_degas.bin` during the paid single-attempt `full_ab_os305` recovery flash.** Mixing a 2024 ENG Preloader with 2026 `OS3.0.305.0` `tee`/`gz`/`lk` risks boot/TEE/ARB failure while burning the `10`/`20` credits.
- Flash pure homogeneous `OS3.0.305.0` (`full_ab_os305`, `Download Only` preserves unlocked `seccfg`/bootloader). Once the device boots normally and Fastboot (`Vol-`) is accessible again for `$0`, any future experiments can be done via Fastboot safely.
