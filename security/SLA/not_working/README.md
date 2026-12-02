# SLA — Root Cause & Verification Notes

## 1. SP Flash Tool V6 + `account_auth.exe` Trace (`Observed`)
Disassembly of `D:\MiFlashPro\SP_Flash_Tool_V6` binaries (`SPFlashToolV6.exe` v6.2216.00, `flash.dll`, `SLA_Challenge.dll`, `SLA_Challenge-0.dll`, `mi\account_auth.exe` v6.3.706.22) and `host_0.log`:

1. `SLA_Challenge-0.dll` (`24,576` B) is a stub (`SLA_Challenge` and `SLA_Challenge_END` = `mov eax, 1; ret`).
2. `SLA_Challenge.dll` connects via named pipe `\\.\pipe\misignserver` to `account_auth.exe` and sends the 48-byte token `[32B SOC_ID + 16B swap16(challenge)]`.
3. After passport login (`[RU]`), `account_auth.exe` queries `POST https://ru-unlock.update.intl.miui.com/api/v2/flash/userStatus`.
4. At `0x451908..0x4519d8`, `account_auth.exe` reads `"certifiedUser"` and `"bindStatus"`:
   ```asm
   cmp    byte ptr [esi], 0    ; certifiedUser == false
   mov    ecx, 5
   cmovne ecx, eax             ; else status = bindStatus
   ```
   Status `5` jumps to `0x40636f` (`IDS_36`: `您的账号没有刷机权限` / `Unauthorized xiaomi account`).
5. **Crucial finding:** `SLA_Challenge` (`0x1000a6d0`) and `QueryAuthSignature` (`0x413b50`) **do not enforce `IDS_36` locally** — `QueryAuthSignature` still sends `POST /api/v1/mtk/flash/ahaFlash` (`flashToken`), and Xiaomi's remote HSM rejects non-service-center accounts (`code != 0`).
6. When `SLA_Challenge` returns non-zero (`!= 0`), `flash.dll` (`BootRom::qualify_host`, `0x100085b2..0x100085cf`, raw `0x79b2`) substitutes 4 bytes (`"SLA\0"` at `0x100e4724`) and transmits `00 00 00 04`, causing BROM `0xE3` to reply `0x701E` (`BROM_SCMD_SLA error. code 0x701E`).

## 2. Clean Pre-`0xD7` Challenge Capture on Live `COM8` (`Observed`)
Running `probe_brom_readonly.py --probe-sla` **before** any `0xD7` command returns cleanly:
- `st1=0x0`, `clen=16`, challenge = `<SLA_CHALLENGE_16_BYTES>`.
- Confirms `0xE3` challenge generation operates normally in BROM (`echo_fail` in prior sessions happened strictly because `0xD7 -> 0x1D0D` had already halted the BROM VCOM command loop).

## 3. Public `mtkclient` RSA Key Check (`Executed`)
Comparing SHA-256 of all public RSA moduli (`0x2b8`, `0x4c4`, `0x6d0`) in `spft6_auth_sv5.auth`, `cf_auth_sv5.auth`, and `cf_new_auth_sv5.auth` against `mtkclient`'s `brom_sla_keys` (`36` keys) and `da_sla_keys` (`8` keys) yielded **`0` matches (`[]`)**.
Private exponent extraction from the 2048-bit RSA keys is computationally infeasible.

## 4. Phoenix Service Tool v10.6.0 Server Routing (`Observed`)
- Selecting `Xiaomi 14T (degas)` triggers `Xiaomi MTK V6 New Sec` (`10` credits, `OFFLINE` -> `Checking server... FAIL ( Server Offline )`). On `phoenixservicetool.com` (`Server Status`, `2026-12-01`), `Xiaomi MTK V6 New Sec` is absent from all `15` web rows and prices diverge from desktop `v10.6.0` (`Assistant FRP` `10.00` web vs `8` app; `UBL India` `5.00` web vs `4` app).
- Online `Xiaomi MTK V6 Old Sec` (`4` credits) cannot clear `0x1203` on-chip BROM `0xE3` before DA upload even with `FACTORY-DEGAS-0801` `ENG preloader_degas.bin` (`usbdl_vfy_da:disabled`, never runs while stuck in `0003` BROM) or `ENG DA_BR.bin` (`0xD7 -> 0x1D0D` before DA upload; no `degas` `Old Sec` model routing/server guarantee -> high risk of dropping `10 -> 6` credits). See `37-17-01-12-2026-old-sec-vs-new-sec-eng-audit.md`.
- Public `Xiaomi BD Auth Tool` (`V3.0` local `GSMYOGESH` `9999 Credits` crack from YouTube `RJKeoD88OdU`) only installs a rogue `Titanium Root Certificate Authority` and leaves `Server Status` empty — non-functional for real `0xE3` BROM SLA, while official `XiaomiBDAuthToolV5.3.2.exe` (`2026-11-14`) triggers Defender `Trojan:Win32/Ravartar!rfn` (`ThreatID: 2147965211`) and `@bdauthstatus` still has `2026-11-17` *"ALL BD Tool Servers will remain OFFLINE... DO NOT purchase any credits"* (only `user.xiaomibdteam.net` password/API reset notices posted on `2026-12-02`). See `06-18-01-12-2026-youtube-xiaomi-bd-auth-crack-and-defender-audit.md` and `15-23-02-12-2026-xiaomi-bd-auth-rar-and-server-status-check.md`.

## 5. Multi-Tool Live Server Audit (`2026-12-02`)
- **Offline / Unviable Alternatives:** `XRT` (`xiaomirepairtool.com`) lists `MTK V6: Offline` and promotes only `FRP` + `Flash V6 Old`; `XMT` (`xiaomimultiauthtool.com`) `fdl` offline `~44.5h`; `Auth Flash Tool` (`authflash.com`) displays static HTML with typos (`Qualacom`/`XIAOMIO`) and dead Oct Telegram; `AMT` cheap rentals (`100–150 RUB`) still require `5–10` extra paid auth credits (`+700–1,400 RUB`).
- **Typhon Tool `v42.00.000.129` (`typhontool.com`):** Desktop `Статус сервера` shows `NEW MTK V6 [NEW]` `Работает` (`10 credits`), while live `0.00`-balance test on `COM9` proved `degas` triggers **`New Security device requires 2x MTK V6 price` (`20` credits)** (~`$20` / `~2,000 RUB`). Auto-loaded `degas_new_auth_sv5.auth` (`f09ea54fefe9bb02...`), `degas_DA_BR_OS3.0.303.0.bin` (`8a3ea1c1...`), and `full_ab_os305` `flash.xml` initialized cleanly without local errors; `Cert` (`0xE0 SEND_CERT`) remains empty. See `53-22-02-12-2026-alternative-v6-newsec-auth-tools-and-typhon-audit.md` and `01-23-02-12-2026-typhon-live-20cr-check-and-dft-audit.md`.
- **DFT Pro (`dftpro.com/news`) & Multi Auth Tool (`multiauth.org`):** `DFT Pro` `degas` support covers ADB Temp Root / booted UBL / Meta repair only (not cold `0E8D:0003` `0xE3` SLA); `multiauth.org` retains `Lorem Ipsum` copy, `frp_today: 0`, and `0` RU Plati listings (unverified).
- **HW-Key Tool (`hwkey.com` `v2.5.6`):** Website lists `Xiaomi MTK V6 Auth` (`mtkv6`, `6 cr`) `Online` alongside **`New SLA MTK V6 Auth` (`newslamtkv6`, `5 cr`) `Offline`**, and live `0`-credit test on `COM9` (with `new_auth_sv5.auth` + `OS3.0.305.0 DA_BR.bin` + `flash.xml`) proved after `[2] credits` confirmation that **`Calculating token form server... Error` -> `Service Offline right now`**. Do not buy HW-Key credits (`1,200 RUB` min on Plati `[6472891]`) while `New SLA` is offline. See `08-23-02-12-2026-hwkey-v256-auth-lines-and-pricing-audit.md` and `29-23-02-12-2026-hwkey-v256-live-service-offline-result.md`.
- **Ultimate Auth Tool (`ultimateauthtool.com` / `MTK6 Authorizer`):** Bundles 2022 `SPFlashToolV6` (`v6.2216.00`, `flash.dll` `345c3934...` + `SLA_Challenge.dll` `5c76704a...` `encrpyt`/`decode` hook) with `Auth.exe` (`2025-04-02`) calling `apiv5.php` (`Not enough credit` at `0`). Costs `$15` (`~1,470 RUB` on Plati `[6472913]`, `0` sales), has Cloudflare-blocked site/`0`-post Telegram channels, and gives no guarantee of `degas` `New Sec` (`0xE3` + Stage-2 `DA_SLA_Challenge`) support. See `48-23-02-12-2026-ultimateauthtool-mtk6-authorizer-audit.md`.
- **Flame Auth Tool (`flameauthtool.cloud`):** `services.php` and homepage `ON`/`READY` badges are 100% hardcoded static HTML (`main.js` has `0` `fetch`/`api` calls), `stats.php` & `login.php` return `404`, placeholder prices (`$29,999`, `$99,999,000`) remain in markup, `@flameauth` has `0` public Telegram posts, and Plati `[6472895]` (`110 RUB`/unit) has `0` sales. See `08-00-03-12-2026-flameauthtool-cloud-static-status-audit.md`.
