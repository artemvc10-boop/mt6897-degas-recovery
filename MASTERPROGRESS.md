# MASTER PROGRESS — Xiaomi 14T (degas / MT6897) Recovery

**Last updated:** 2026-12-04
**Target:** Xiaomi 14T (`degas`), MediaTek `MT6897` (`hw_code=0x1203`, `hw_sub_code=0x8a00`, `hw_ver=0xca00`)
**Cross-reference:** [`k4lp/mt6897-unlock-attempt`](https://github.com/k4lp/mt6897-unlock-attempt)

---

## 0. Goal & Hardware Baseline

| Parameter | Observed Value |
| --- | --- |
| **Model / Codename** | Xiaomi 14T / `degas` |
| **SoC** | MediaTek Dimensity 8300-Ultra (`MT6897`, AArch64) |
| **USB Enumeration** | `MediaTek USB Port` (`VID_0E8D&PID_0003`) |
| **Security Flags (`0xD8`)** | `0x000000E7` (`SBC=True`, `SLA=True`, `DAA=True`) |
| **BROM Boot Error (`0xDF`)** | `F0: 102B 0000` / `F7: 0000 0000` / `V0: 0000 0000 [0001]` |
| **SOC_ID** | `<SOC_ID>` |

---

## 1. Current Summary

All local firmware, cryptographic, official-tool reverse-engineering, and live read-only BootROM diagnostic stages are complete and verified.
1. `FACTORY-DEGAS-0801` ENG `DA_BR.bin` (`2024-04-24`) removes Stage-2 `sla_ex_cmd` checks and is RSA-PSS verified by SPFT V6's `auth_sv5.auth @ 0x6d0`.
2. On live hardware (`COM8`), `watch_degas_usb.py` (`40ms` polling across all button combos) proved `degas` enumerates **exclusively** `VID_0E8D&PID_0003` (`COM8`) — **zero** transient PreLoader (`2000`), DA (`2001`), or Fastboot (`D00D`).
3. On live hardware (`COM8`), BootROM `0xE2` accepts SPFT V6 `auth_sv5.auth` (`chk=0x30da`, `st2=0x0`, repeat `0xE2` -> `0x1D0C` `NO_AUTH_NEEDED`), `0xE1`/`0xE7`/`0xD8`/`0xDF`/`0xFB`/`0xDD` operate cleanly, `0xD0`/`0xD1` (`0x1D08`) and `0xDA` (`0x0` zero-stub; non-zero addrs `0x1D1A`) are blocked cleanly without halting VCOM, and `0xE3` (run before `0xD7`) returns a valid 16-byte SLA challenge (`st1=0x0`, `clen=16`).
4. Reverse engineering of `account_auth.exe` (`6.3.706.22`) proves the `您的账号没有刷机权限` (`IDS_36`) denial is enforced server-side on `certifiedUser` inside `/api/v1/mtk/flash/ahaFlash`, with client fallback `"SLA\0"` -> `0x701E` in `flash.dll`.
5. All public/leaked RSA keys in `mtkclient` (`36` BROM + `8` DA) were checked against `.auth` public moduli (`0` matches).

---

## 2. Pipeline Status

| Phase | Task | Status | Notes |
| --- | --- | --- | --- |
| **0** | ENG vs Stock `degas` ROM & archive audit | **DONE** | See `18-15-30-11-2026-eng-rom-and-spft6-static-audit.md` |
| **1** | `SP_Flash_Tool_V6` + `account_auth.exe` RE & live `COM8` test | **DONE** | See `08-22-30-11-2026-account-auth-certifieduser-and-live-com8.md` |
| **2** | Audit `k4lp/mt6897-unlock-attempt` & public CVEs | **DONE** | See `16-22-30-11-2026-mt6897-repo-audit-and-public-cves.md` |
| **3** | Live `watch_degas_usb.py` transient PID check + `probe_brom_readonly.py` full read sweep | **DONE** | See `48-22-30-11-2026-live-usb-watch-and-brom-readonly-results.md` (`0003`-only, `0xDA` `0x1D1A`, `0xD0`/`0xD1` `0x1D08`, `0xE3` `clen=16`) |
| **4** | Authorized DA session / GPT / Partition recovery | **DONE (ALIVE)** | Recovered in 1 shot via Phoenix support brief server activation (`10` existing cr, `Download Only`, no USBPcap); booted on `_b` (`ADB` verified) — see `10-22-04-12-2026-phoenix-support-recovery-verified.md` |

---

## 3. Dead Ends Already Proven (Do Not Repeat)

| Dead End | Why Blocked / Result | Verified In |
| --- | --- | --- |
| Generic/DA brute-force (`82` DAs x `4` `.auth`) | `0x1D0D` (`SLA_BLOCK`) / `DA_SEND_FAIL` | `k4lp` `brute_results.log` + live `COM8` `0xD7` test |
| Using `ENG DA_BR.bin` or `ENG preloader_degas.bin` to bypass BROM SLA | `ENG DA` skips Stage-2 DA SLA only; `ENG PL` never executes while stuck in BROM `0003` (`F0: 102B 0000`) | `test_xiaomi_auth_and_da_offline.py` + `COM8` run |
| Patching `account_auth.exe` `IDS_36` (`certifiedUser`) locally | `QueryAuthSignature` (`0x413b50`) already calls `ahaFlash` regardless of `IDS_36`; Xiaomi server rejects non-ASC accounts | `account_auth.exe` disassembly (`0x451908`, `0x413b50`) |
| `mtkclient` `sla_keys.py` (`36` BROM, `8` DA) & `BYPASS/*` blobs | `0` public modulus matches against Xiaomi `.auth`; `test.bin.bak` is ARM32 | SHA-256 modulus comparison |
| `mtkclient` `Carbonara` / `Heapbait` (`heapb8`) / `KamakiriPl` | `Carbonara` patched in both `ENG` & `STOCK` DA1; `Heapbait` patched in `STOCK` DA2 and both run post-`upload_da1()` (`0x1D0D` blocks before DA1); `KamakiriPl` disabled | `31-22-30-11-2026-carbonara-heapb8-and-degas-da-check.md` |
| `CVE-2026-20435` (`MSV-6118`) | Preloader-only unauthenticated ID leak (`0xE1`/`0xE7`), not BROM code execution | `35-20` + MediaTek March 2026 Bulletin |
| `CVE-2026-20553` (`MSV-10166`) | Download Agent (DA) OOB write — post-`0xE3` only | MediaTek Nov 2026 Bulletin |
| Bootloader fixed HMAC key (`/v1/unlock/*`) | Wrong API family; rejected by `/api/v1/mtk/flash/ahaFlash` | `k4lp` `MASTERPROGRESS.md §5.2` |
| Corrupt/incomplete archives (`OS1.0.12.0 EEA .tgz`, `degas_eng_parts`) | `.tgz` fails gzip (`Error -3`); `.part` lacks ZIP EOCD (contents match extracted ENG dir) | `test_xiaomi_auth_and_da_offline.py` |
| Sending `0xE3` after `0xD7 -> 0x1D0D` without power cycle | BROM stops responding over USB CDC (`echo_fail` / `Write timeout`) | Live `COM8` run + follow-up `0xFD` probe |
| `0xD0` (`READ16`) / `0xD1` (`READ32`) / `0xDA` (`brom_register_access`) in BROM | `0xD0`/`0xD1` return `0x1D08`; `0xDA` returns `0x0`-stub at `addr=0x0` and `0x1D1A` at all non-zero addrs (ROM/SRAM/WDT), non-halting | `48-22-30-11-2026-live-usb-watch-and-brom-readonly-results.md` |
| Button combinations (`Vol-`, `Vol+`, `Vol+ + Vol-`, normal plug) for Preloader/Fastboot | `40ms` watch across replugs sees `VID_0E8D&PID_0003` only (`0` `2000`/`2001`/`D00D`) | `48-22-30-11-2026-live-usb-watch-and-brom-readonly-results.md` |
| `Phoenix Service Tool v10.6.0` online services (`MTK V6 Old Sec`, `Fastboot to EDL`, `Assistant FRP`, `QC Auth`, `UBL India`, `Premium Checker`) | `degas` routes to `Xiaomi MTK V6 New Sec` (`10` cr, `OFFLINE` -> `Server Offline`); `Old Sec` (`4` cr) won't clear on-chip `0xE3` SLA and burning any credit (<`10`) breaks `New Sec` eligibility | `17-13-01-12-2026-phoenix-tool-audit-and-usbdk-tools.md` |
| Software-disabling `SBC` (`0xD8 = 0xE7`) to boot unsigned Preloader or skip `0xE3` | `sbc_en`/`sla_en`/`daa_en` are physical OTP eFuses (`1 -> 0` irreversible); BootROM blocks `0xD7` at `0x1D0D` before Preloader/DA runs | `24-13-01-12-2026-sbc-efuse-and-preloader-boot-analysis.md` |

---

## 4. Resume Checklist

1. Read `MASTERPROGRESS.md` and latest `mm-hh-DD-MM-YYYY-*.md` first.
2. Before any live USB probe, ensure `SPFlashToolV6.exe` is closed and re-enter BROM cleanly (`Vol+` + `Vol-` + USB plug).
3. Run offline check suite after any edit to `tools/brom_probe/`:
   ```powershell
   python tools\brom_probe\test_xiaomi_auth_and_da_offline.py
   ```
4. For transient Preloader/Fastboot enumeration checks across no-button / `Vol-` / `Vol+` plugs:
   ```powershell
   python tools\brom_probe\watch_degas_usb.py --seconds 45
   ```
5. For non-halting BROM query sweep + clean `0xE3` challenge read (without `0xD7`):
   ```powershell
   python tools\brom_probe\probe_brom_readonly.py --wait 60 --auth D:\MiFlashPro\SP_Flash_Tool_V6\auth_sv5.auth --probe-sla
   ```
6. Record every completed action or test in a new `mm-hh-DD-MM-YYYY-<topic>.md` file and update `MASTERPROGRESS.md`.

---

## 5. Chronological Log Index

- `18-15-30-11-2026-eng-rom-and-spft6-static-audit.md` — ENG ROM vs Stock HyperOS 3 diff, RSA-PSS checks, `SP_Flash_Tool_V6` `flash.dll` trace.
- `08-22-30-11-2026-account-auth-certifieduser-and-live-com8.md` — `account_auth.exe` `certifiedUser` disassembly & sanitized live `COM8` BROM output (`0xE2` OK, `0xD7 -> 0x1D0D`).
- `16-22-30-11-2026-mt6897-repo-audit-and-public-cves.md` — Audit of `k4lp/mt6897-unlock-attempt`, `mtkclient` `0/44` key matches, `CVE-2026-20435` & `CVE-2026-20553`.
- `21-22-30-11-2026-public-repo-initialized.md` — Initial public repo publish (`a56a719`).
- `25-22-30-11-2026-global-reporting-rule-added.md` — Confirmed public visibility and persisted global standing reporting rule.
- `31-22-30-11-2026-carbonara-heapb8-and-degas-da-check.md` — Verified `Carbonara`/`heapb8`/`fenrir`/`kaeru` stages vs `degas` `ENG`/`STOCK` `DA_BR.bin` (`STOCK` patched against both `Carbonara` and `HeapBait`).
- `38-22-30-11-2026-degas-preloader-diff-and-usb-probe-tools.md` — Root `.img` vs `OS305` diff, AArch64 `ENG`/`OS305` preloader disassembly, `3.0.1512.0` driver audit, and `watch_degas_usb.py` / `probe_brom_readonly.py`.
- `48-22-30-11-2026-live-usb-watch-and-brom-readonly-results.md` — Live 60s button-combo `watch_degas_usb.py` (`0003`-only), `0xE1`/`0xFB`/`0xDD`, `0xD0`/`0xD1` (`0x1D08`), `0xDA` (`0x0` zero-stub / `0x1D1A`), repeat `0xE2` (`0x1D0C`), and pre-`0xD7` `0xE3` (`clen=16`) results.
- `54-22-30-11-2026-usb-cdc-and-brom-port-behavior.md` — Full USB descriptor audit (`bcdUSB=0x0110` on High-Speed `512B` Bulk, `bLength=38` string overrun, EP0 stalls), `usb2ser.sys` / `COMMPROP`, baud/`DTR`/`RTS`/`Break` immunity, `0.107 ms` latency, echo rules, `>14 min` WDT stability, `0xE3 -> 0x701E` recovery, and `tools/brom_probe/probe_port_behavior.py`.
- `17-13-01-12-2026-phoenix-tool-audit-and-usbdk-tools.md` — `Phoenix Service Tool v10.6.0` online/offline server audit (`degas` -> `MTK V6 New Sec` 10 cr `OFFLINE`; why `Old Sec`/other online tools don't apply & credit preservation), plus Windows HVCI / `UsbDk` / `USBPcap` audit and `usbdk_raw_audit.py` / `usbpcap_urb_audit.py`.
- `24-13-01-12-2026-sbc-efuse-and-preloader-boot-analysis.md` — Decoded `0xD8 = 0xE7` OTP `[EFUSE]` flags (`sbc_en`, `sla_en`, `daa_en`, `memread/memwrite`), explaining why hardware `SBC` cannot be disabled via software and why `F0: 102B 0000` still requires `0xE3` SLA or UFS-level stock Preloader recovery.
- `27-13-01-12-2026-ufs-wipe-vs-dead-diagnostics.md` — Clarified why logically wiped UFS still allows full DA SRAM/DRAM recovery once `0xE3` passes, vs hardware UFS failure detection via DA stage errors or bench UFS ISP/SMART checks.
- `31-13-01-12-2026-logo-b-brick-mechanism-analysis.md` — Root-cause analysis of how a failed `logo_b` flash (`UFS_LU2 @ 0x77400000`, `48 MiB`, adjacent to `tee_b`) / `UFS_LU0`/`LU1` slot switch leads to `F0: 102B 0000` BROM-only without UFS hardware damage.
- `36-13-01-12-2026-zzz-bad-logo-b-forensics.md` — Forensic diff of `ZZZ_BAD_do_not_flash.img` vs `logo_b.img` / `logo_b.safe.img` (`sdc78` confirmed as `logo_b`; `cert1`/`cert2` wiped and `entry[0..1]` doubled to `80,016` B) explaining boot-chain collapse into `0E8D:0003`.
- `39-13-01-12-2026-brick-chronicle-screenshots-verified.md` — Verified Nov 13 brick chronicle from session screenshots (`slot _b` `successful`, `OriginOS v28`, `dd` to `sdc78`), confirming `logo_b.img` (`6547a307...eaa604c`) intact backup and updating Phoenix `Partition Manager` single-partition `logo_b` recovery plan.
- `43-13-01-12-2026-final-summary-and-recovery-outlook.md` — Consolidated plain-language root-cause summary, full-stock recovery plan, and technical proof why Preloader cannot be dumped or triggered over USB without `0xE3` SLA.
- `47-13-01-12-2026-chronicle-screenshots-archived-locally.md` — Archived the 6 Nov 13 AI-session chronicle screenshots locally under gitignored `sessions/2026-11-13-brick-chronicle/` (`sha256` verified).
- `51-13-01-12-2026-2024-silicon-and-da-revision-check.md` — Checked 2024 release/silicon revision (`0x1203`/`0x8a00`/`0xca00`, `2024-04-24` ENG vs `2025-07-14` Stock DA, `Carbonara`/`heapb8`/`Penumbra`, 2026 CVEs) and confirmed no pre-`0xE3` public USB vector applies.
- `56-13-01-12-2026-newer-v6-research-and-emfi-survey.md` — Audited `MT6895`–`MT6993` in `mtkclient`/`Penumbra` (`amonet`/`hashimoto`/`kamakiri*`/`carbonara`/`heapbait` all unavailable pre-`0xE3`) plus public hardware FI papers (`NCC Group` `MT8163V`, `Ledger Donjon` `MT6878` EMFI).
- `10-17-01-12-2026-full-command-matrix-cve-and-firmware-audit.md` — Mapped full 56-opcode `Preloader.Cmd` (`0x70`–`0xFF`) & `flash.dll`/`DA_BR.bin` XML v6 command delta (`ENG` `READ/WRITE-REGISTER` vs `OS305` `SECURITY-SET-FLASH-POLICY` + `flash.xml` `sla_ex_cmd`/`rnd_socid` + `SLA_Challenge.dll` `SLA_ChallengeEx`/`DA_SLA_Challenge`), additional 2025–2026 CVEs (`CVE-2025-20730`, `CVE-2025-20696`, `CVE-2026-20448`, `CVE-2026-20466`), `efuse.img` dummy partition container vs OTP `CMD:WRITE-EFUSE`, `PGPT_UFS`/`provision.xml`/`MI_FFU`, and byte-exact `OS3.0.305.0` prefix proof for `logo_b.img` and `stock/*`.
- `37-17-01-12-2026-old-sec-vs-new-sec-eng-audit.md` — Audited whether ENG firmware (`ENG preloader_degas.bin` + `ENG DA_BR.bin`) enables flashing bricked `0E8D:0003` `degas` via `Phoenix` `Xiaomi MTK V6 Old Sec` (`4` credits); cryptographically mapped all three RSA slots (`0x2b8` root CA self-signing `.auth`, `0x4c4` old/new split, `0x6d0` `ENG` vs `Stock` DA signer), reconciled `phoenixservicetool.com` `Server Status` omission/price mismatch vs `v10.6.0`, and proved why `Old Sec` risks losing `4` credits (`10 -> 6`).
- `06-18-01-12-2026-youtube-xiaomi-bd-auth-crack-and-defender-audit.md` — Recorded `XiaomiBDAuthToolV5.3.2.exe` Defender detection (`Trojan:Win32/Ravartar!rfn`, unsigned Delphi stub + `78.8 MiB` `VMP` overlay) and frame-by-frame review of YouTube `RJKeoD88OdU`: showed `XiaomiBD_Tool_V3.0` (`degas` / `Xiaomi New Sec` present in UI) paired with a fake `9999 Credits` `GSMYOGESH` Root-CA MITM emulator (`Server Status` empty, non-functional for real `0xE3` BROM SLA).
- `37-18-01-12-2026-os305-integrity-and-recovery-kit-prep.md` — Verified 100% checksum integrity across full `OS3.0.305.0` (`scatter_checksum.xml` `36/36`, `crclist.txt` `28/28`, `sparsecrclist.txt` `super` `67/67` & `userdata` `13/13`) and `ENG` (`36/36`), audited `AuthFlashTool v1.3` & encrypted `DA FILES MTK 2025 v13.rar`, and added [`tools/brom_probe/prepare_recovery_kit.py`](tools/brom_probe/prepare_recovery_kit.py) staging `D:\PortWork\degas_recovery_ready\single_logo_b` + `USBPcap` capture scripts.
- `57-18-01-12-2026-phoenix-status-watcher-and-telegram-bot.md` — Built and offline-verified [`tools/brom_probe/phoenix_status_watcher.py`](tools/brom_probe/phoenix_status_watcher.py) + [`tools/brom_probe/phoenix_watcher_config.example.json`](tools/brom_probe/phoenix_watcher_config.example.json) (dual web + WinUI UIA/`PrintWindow`/WinRT OCR probe, auto-updating Telegram dashboard, inline buttons, `/snap`, `/grid` client-origin ruler, `/setclick` safe refresh calibration, strict `chat_id` pairing) and staged local launcher outside git at `D:\PortWork\degas_recovery_ready\RUN_PHOENIX_WATCHER.ps1`.
- `15-19-01-12-2026-watcher-uipi-cloudflare-and-dark-ocr-fix.md` — Fixed live-run issues in [`tools/brom_probe/phoenix_status_watcher.py`](tools/brom_probe/phoenix_status_watcher.py) & external `RUN_PHOENIX_WATCHER.ps1`: added Windows `TokenElevation`/UIPI check + auto-elevation, handled `phoenixservicetool.com` Cloudflare `403` challenge gracefully (`desktop` default mode), and added `(Y, X)` row reconstruction + `en-US` + `3x` max-RGB inverted OCR verified `4/4` on captured `Phoenix v10.6.0` UI (`New Sec`/`Old Sec`/`V5 Auth`/`QC Auth` + `FAIL ( Server Offline )`).
- `30-19-01-12-2026-watcher-click-and-reload-proof.md` — Added pre/mid/settled click-and-reload verification in [`tools/brom_probe/phoenix_status_watcher.py`](tools/brom_probe/phoenix_status_watcher.py) (`WM_MOUSEMOVE` + `PostMessage` target metadata, `_console_pane_diff_pct` left-pane delta, `classify_reload_state`, `Loading User/Server Information...OK` counts, line-scoped `ONLINE`/`OFFLINE` fix preventing `QC Auth` bleed-over, and Telegram reload confirmation lines; verified offline `--self-test` + `True 1 True 1` + `4/4` on `Phoenix v10.6.0` frame).
- `37-19-01-12-2026-tscbutton-sendinput-click-fix.md` — Switched default `safe_click_method` in [`tools/brom_probe/phoenix_status_watcher.py`](tools/brom_probe/phoenix_status_watcher.py) & [`tools/brom_probe/phoenix_watcher_config.example.json`](tools/brom_probe/phoenix_watcher_config.example.json) to guarded Win32 `SendInput` (`40`-byte `INPUT` struct verified on x64) after live test proved `Account` (`TscButton`) ignored background `PostMessageW`; added `GetLastInputInfo` brief idle wait, `AttachThreadInput` focus switch/restore, cursor restore, and `WindowFromPoint` PID verification.
- `57-19-01-12-2026-live-cable-usb-and-capture-prep.md` — Verified user's live motherboard cable entering `0E8D:0003` (`COM8` on `Port_#0008.Hub_#0004`, `ROOT_HUB30\7&DACBA&0&0`, clean `@oem63.inf` without `libusb0` filter) via upgraded [`tools/brom_probe/watch_degas_usb.py`](tools/brom_probe/watch_degas_usb.py), and upgraded [`tools/brom_probe/prepare_recovery_kit.py`](tools/brom_probe/prepare_recovery_kit.py) + `CAPTURE_USB_FOR_PHOENIX.ps1` with UAC auto-elevation, `32 MiB` ring buffer, and `USBPcap1..4` multi-hub capture.
- `01-20-01-12-2026-usbpcap4-hub-verification.md` — Decoded live multi-hub trace `degas_cap_20261201_195850_hub4.pcap` (`541,783` B, `2,730` URBs via `usbpcap_urb_audit.py --dev 8`): proved **`USBPcap4`** captures full `0E8D:0003` CDC enumeration (`GET_DESCRIPTOR`, `SET_CONFIGURATION`, `GET_LINE_CODING`, `usb2ser.sys` `EP 0x81`/`0x83`), and updated [`tools/brom_probe/prepare_recovery_kit.py`](tools/brom_probe/prepare_recovery_kit.py) + `CAPTURE_USB_FOR_PHOENIX.ps1` so pressing `Enter` defaults to foreground `USBPcap4`.
- `18-20-01-12-2026-ab-slot-scatter-and-da-flash-audit.md` — Audited `OS3.0.305.0` scatter, `misc.img` (`4,096` B all-zero), `flash_all.bat`, `lk.img`/`preloader_degas.bin` (`[LK_AB]`/`ab_suffix`), and disassembled `DA_BR.bin` `cmd_flash_all` (`0x400053a0`) / `cmd_flash_update` (`0x40005e40`), proving DA itself does not reset `misc`/`boot_ctrl` and ranking Both Slots > Active `_b` / `misc` reset > unverified `_a`-only.
- `51-20-01-12-2026-da-sec-policy-ab-and-misc-check.md` — Disassembled `DA_BR.bin` `sec_policy_wrapper2.c` (`g_policy_map` `52` entries at `0x4006c148`), `cmd_erase_partition` (`0x40004468`), `SBC` (`0x4004104c`), `0x4004d6a8`, and `sw_id_verify` (`0x4003fd7c`), plus audited all `OS3.0.305.0` `.img`/`.bin` `cert1`/`cert2` trailers (`dtbo.img` included), `preloader_degas.bin` `[LK_AB]` strings, `scatter_checksum.xml`, and `crclist.txt`: proved `DA_BR.bin` blocks both unsigned writes to `misc` and erasing `misc` (`[0] default` `auth=1`), while allowing slot-agnostic signed `OS3.0.305.0` images on both `_a` and `_b`.
- `58-20-01-12-2026-phoenix-ui-tabs-and-ab-scatter-check.md` — Documented all `Phoenix v10.6.0` tabs (`Flash` `Default Slot` ON/OFF, `Flash Mode` dropdown, `Service`, `Fastboot`, `Mi Assistant`, `EFS`, `Partition Manager`, `Utility`) confirming no built-in A/B switcher exists (only `Partition Manager -> Load/Read/Write/Erase`), flagged `Model` reset to `# Auto Model` / `# Select Model` across tabs, and verified all `28` `_a` rows in `MT6897_Android_scatter.xml` (`UFS` `97` parts) have matching `_b` siblings.
- `09-21-01-12-2026-staged-full-ab-and-single-logo-b-bundles.md` — Audited official `scatter_full_ab.txt` (`62` dl rows) and upgraded [`tools/brom_probe/prepare_recovery_kit.py`](tools/brom_probe/prepare_recovery_kit.py): fixed `single_logo_b\MT6897_Android_scatter.xml` (`logo_b`-only) and staged NTFS-hardlinked `D:\PortWork\degas_recovery_ready\full_ab_os305\images` (`64` UFS partitions enabling all `_a` + `_b` stock images, `misc` disabled, synchronized `scatter_checksum.xml` & `crclist.txt`, `0` extra bytes, self-test & XML verification passed).
- `16-21-01-12-2026-full-ab-preflight-verification.md` — Completed 1-attempt pre-flight audit of `Phoenix v10.6.0` loaded with `full_ab_os305` (`Reading Firmware Information... OK`, all `64` rows checked, `Download Only`, `Default Slot = ON`, `DA_BR.bin` SHA-256 `8a3ea1c1...` verified, `97/97` GPT geometry exact, `64/64` cert/size/checksum pass, unsparsed bounds exact for `super`/`rescue`/`userdata`, `0x400163b4` GPT lookup safety, and critical watcher-pause guard before `FLASH`).
- `33-21-01-12-2026-exhaustive-crypto-cert-and-byte-audit.md` — Completed exhaustive full-file verification of `full_ab_os305`: `43/43` NTFS hardlinks + `SHA-256`/`ADD32`/`CRC32` parity (including `super.img` `8.84 GB` & `userdata.img` `1.69 GB`), `64/64` `scatter_checksum.xml` & `54/54` `crclist.txt` exact match, binary `PGPT_UFS` geometry + zero overlaps across `UFS_LU0/1/2`, `43/43` MTK `cert1`->`cert2`->header/body `RSA-PSS-2048`+`SHA-256` chains under root key `0035546f887cdf92...`, `8/8` `AVB2` `RSA-2048`/descriptor chains under `c5d3c71bc70d...`, and literal `194`-node XML diff (`0` stray changes).
- `53-22-02-12-2026-alternative-v6-newsec-auth-tools-and-typhon-audit.md` — Audited commercial `MTK V6 New Sec` alternatives (`XRT` V6 New offline, `XMT` 44.5h offline, `AuthFlashTool` static HTML/dead TG, `AMT` rental + `5–10` extra credits needed, `MultiAuth`/`XiaomiBD`/`DFT Pro`) and inspected local `Typhon Tool v42.00.000.129` (`NEW MTK V6` online: app says `10 credits`, web says `10 / 20 credits`; verified `degas_new_auth_sv5.auth` & `degas_DA_BR_OS3.0.303.0.bin` SHA-256 `8a3ea1c1...` byte-identical to `OS3.0.305.0 DA_BR.bin`; `Cert` empty/`0xE0`; official RU resellers `3GSM` / `SOFT-UNLOCK` + Plati `6472878`; pre-payment `0.00`-balance check protocol).
- `01-23-02-12-2026-typhon-live-20cr-check-and-dft-audit.md` — Executed live `0.00`-balance test in `Typhon Tool v42.0.0.129` on `COM9`: read `<SOC_ID>` + `0xE3` `<SLA_CHALLENGE_16_BYTES>`, confirmed `Platform: MT6897` / `Проект: degas` / `flash.xml` readiness, and proved **`New Security device requires 2x MTK V6 price` (`20` credits, `No credit deducted`)** before spending `$10`; also confirmed `DFT Pro` `degas` coverage is ADB Temp Root / Meta repair only (no cold `0E8D:0003` SLA).
- `08-23-02-12-2026-hwkey-v256-auth-lines-and-pricing-audit.md` — Audited `hwkey.com` (`v2.5.6`): `3/10` lines online (`Xiaomi MTK V6 Auth` `Online 6 cr` vs **`New SLA MTK V6 Auth` `Offline 5 cr`**), latest `/operations` `degas` entry (`2026-11-28`) is Sideload FRP only and last MTK flash log is `2026-11-16`, Plati `[6472891]` charges `120 RUB/cr` (`min 10 = 1,200 RUB`), requiring a `0`-credit in-app routing test before purchasing credits.
- `15-23-02-12-2026-xiaomi-bd-auth-rar-and-server-status-check.md` — Verified `XiaomiBDAuthTool(1).rar` (`79,082,088` B -> single `XiaomiBDAuthToolV5.3.2.exe` quarantined by Windows Defender as `Trojan:Win32/Ravartar!rfn`, `ThreatID: 2147965211`) and checked `@bdauthstatus` (`2026-11-17` *"ALL BD Tool Servers will remain OFFLINE... DO NOT purchase any credits"* followed only by `2026-12-02` `user.xiaomibdteam.net` password/API reset notices, no online restoration yet).
- `29-23-02-12-2026-hwkey-v256-live-service-offline-result.md` — Caught `SP_Flash_Tool_V6/auth_sv5.auth` (`OLD`) -> corrected to `new_auth_sv5.auth` (`f09ea54fefe9bb02...`) and executed live `0`-credit test in `HW-Key Tool v2.5.6` on `COM9`: despite `[2] credits` dialog prompt, server lookup (`Calculating token form server... Error`) returned **`Service Offline right now`**, confirming `degas` hits offline `New SLA MTK V6 Auth` and leaving `Typhon Tool` (`20` cr) online vs `Phoenix` (`10` cr already held) offline as the only two real recovery paths.
- `48-23-02-12-2026-ultimateauthtool-mtk6-authorizer-audit.md` — Inspected `Ultimate Auth Tool` (`ultimateauthtool.com` / `MTK6 Authorizer` `Auth.exe` `2025-04-02` + `SPFlashToolV6.exe` `v6.2216.00` wrapper): `RarSFX1\flash.dll` (`345c3934...`) & `SLA_Challenge.dll` (`5c76704a...`) match `AAA-NEWFILES` `encrpyt`/`decode` patch (`encrpyt` written `192` B on `COM9` `MT6897`); `Auth.exe` posts `{configblob, soc="mtk6"}` to `apiv5.php` (`Not enough credit` at `0`); flagged `$15` (`~1,470 RUB` on Plati `6472913`) budget overrun, Cloudflare/`0`-post TG status opacity, and single-round `apiv5.php` vs `OS3.0.305.0` `New Sec` / Stage-2 `DA_SLA_Challenge` failure risk.
- `08-00-03-12-2026-flameauthtool-cloud-static-status-audit.md` — Audited `flameauthtool.cloud` (`services.php`, `main.js`): `main.js` (`5,151` B) makes **`0` API/fetch status calls** (`ON`/`READY` badges are hardcoded static HTML), `stats.php` & `login.php` return `404`, `services.php` carries placeholder prices (`$29,999` / `$99,999,000`), `SPFT v6` warns *"OLD DEVICES ONLY"*, `@flameauth` has `0` public TG posts, and Plati `[6472895]` has `0` sales.
- `33-01-03-12-2026-eng-preloader-mix-risk-and-usbdl-verify.md` — Disassembled `ENG preloader_degas.bin` (`20240801`) `0x207d468` (`usbdl_verify_enabled`) & `0x2086878..0x20868a0` (`0x11e80060` eFuses) and compared against `OS3.0.305.0` (`20260916`) `preloader_degas.bin`: confirmed why mixing 2024 ENG Preloader into the paid 1-shot `OS3.0.305.0` recovery risks `ARB`/TEE/`lk` mismatch, and why homogeneous `full_ab_os305` (`Download Only`, preserving unlocked bootloader -> free Fastboot) must be used instead.
- `14-19-03-12-2026-dec03-live-status-and-typhon-recheck.md` — Rechecked live `2026-12-03 19:13 +07:00` status: `Typhon Tool` `NEW MTK V6` (`10 / 20 credits`) remains continuously `Operational` (`Dec 3, 07:13`, Plati `[6472878]` `100 RUB/cr` -> `2,000 RUB` for `20` cr), while `@PhoenixServiceToolUpdates` still lacks `New Sec` (`ONLINE` -> `OFFLINE` on live Account refresh), `@XiaomiRepairToolofficial` is `Remote Only`, and `@bdauthstatus` posted only `FRP 25 Crd Online`; also documented why a missing external physical button does not affect BROM flashing (`COM` `0E8D:0003`) or recovery economics.
- `22-19-03-12-2026-xrt-remote-only-and-ru-payment-check.md` — Audited `xiaomirepairtool.com/server-status.php` (`0` online servers publicly), `reseller.php` (`0` explicit RU/CIS resellers), `/buy-credits.php` (login-gated; `support.php` `404`), and `@XiaomiRepairToolofficial` (`GSMBrand.com` Binance USDT partner + `@XRTSupportOfficial` `Remote Only`); prepared technical + RU-payment inquiry template for `@XRTSupportOfficial`.
- `08-22-04-12-2026-degas-alive-adb-oplus-port.md` — Verified over Windows PnP (`VID_2717&PID_FF48`, `OPLUS MTP Device` + `Android Composite ADB Interface`) and `adb shell getprop` that `degas` (`2406APNFAG`, `mt6897`, active slot `_b`) is **alive and booted** into Android 17 `OPLUS`/`ColorOS` (`PLG110_17.0.0.105(CN01)`).
- `10-22-04-12-2026-phoenix-support-recovery-verified.md` — Documented final recovery path: Phoenix support briefly brought `MTK V6 New Sec` online (`10` existing credits), single-attempt flash (without `USBPcap`) restored boot logo & slot `_b`, confirming zero UFS hardware damage; added `security/SLA/working/README.md`.
- `17-22-04-12-2026-phoenix-flash-screenshot-and-log-check.md` — Audited `<LOCAL_APPDATA>\PhoenixTool`, `<PROGRAMDATA>\SP_FT_Logs`, and `<PROGRAMDATA>\SP_FT_V6_Logs` (`0` persistent `2026-12-04` flash logs saved on disk) and documented the verified `COM9` Phoenix flash partition progression (`spmfw_b`..`logo_b`..`tee_b` -> `super`) from the live recovery screenshot.
