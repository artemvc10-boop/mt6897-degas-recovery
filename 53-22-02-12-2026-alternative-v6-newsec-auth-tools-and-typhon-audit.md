# Alternative `MTK V6 New Sec` Auth Tools & Typhon Tool (`v42.00.000.129`) Audit

- **Date:** 2026-12-02 (`22:34–22:53 +07:00`)
- **Target:** Xiaomi 14T (`degas` / `MT6897`, Mask BROM `VID_0E8D&PID_0003` only, requires Stage-1 `0xE3` BROM SLA + Stage-2 DA SLA)
- **Constraint:** Budget strictly `<= $10` (`~1,000 RUB`), payment from Russia (card/SBP/RU resellers), verified live `MTK V6 New Sec` server status before any spend.

---

## 1. Live Server & Marketplace Survey (`2026-12-02`)

| Tool / Platform | Live Server / Endpoint Status | `degas` (`New Sec`) & Budget Fit | Verdict |
| :--- | :--- | :--- | :--- |
| **Phoenix Service Tool `v10.6.0`** | `@PhoenixServiceToolUpdates` (Nov 28): `MTK V6 OLD - ON`, `New Sec` omitted; app shows `Checking server... FAIL ( Server Offline )` for 3+ days | `10` credits (`~1,550 RUB`) already on account (`OFFLINE`) | Keep existing credits untouched as fallback |
| **Xiaomi Repair Tool (XRT)** | `xiaomirepairtool.com/server-status.php` (`23:38:41`): `Server 1..22` all `Offline` (`MTK V6: Offline`); `@XiaomiRepairToolofficial` (`2026-12-02T13:50:55Z`): `FRP` + `Flash V6 Old` only | `V6 New` offline (`6472892` Plati `555 RUB` unit) | Ruled out (`V6 New` offline) |
| **Xiaomi Multi Auth Tool (XMT)** | `xiaomimultiauthtool.com/service-status.php`: JSON `{"frp":{"state":"offline","age":106685},"fdl":{"state":"offline","age":160420}}` (`~44.5h` down) | `OFFLINE` | Ruled out |
| **Auth Flash Tool (`authflash.com`)** | Static HTML (`Qualacom`/`Fastbooot`/`XIAOMIO` typos, no dynamic JS status call), `@authflashtool` dead since `2026-10-28`, `0` Plati listings, local `v1.3` lacks `degas`/`MT6897` | Unverified / `0` RU listings | Ruled out |
| **Android Multi Tool (AMT) Rental** | Plati `[5059040]` (`100 RUB`, `449` sold) & `[4662235]` (`150 RUB`, `320` sold) | Seller disclosures state auth jobs still require **`5–10` separate credits (`+700–1,400 RUB`)** on top of rental (`androidmultitool.com` returned `HTTP 403`) | Rental alone insufficient; total exceeds budget / unverified live status |
| **Multi Auth (`multiauth.org`) / Xiaomi BD / Falcon** | `multiauth.org` shows `Mediatek Flash: is_online=true` (auth tier for `degas` unconfirmed without login); `falconmultiauthtool.com` DNS `NXDOMAIN`; `xiaomibdteam.net` `/server-status` `404` | Higher/unverified credit cost (`MTK V6 New Sec` often `20–30+` cr) | Not recommended ahead of Typhon check |
| **DFT Pro (`dftpro.com`)** | `degas` listed in release notes (`NO AUTH` / Meta / Temp Root); Plati 48h rental `[4662374]` / `[5283621]` `385–431 RUB` | Unconfirmed whether `DFT Pro` 48h rental clears cold `0E8D:0003` Stage-1 `0xE3` BROM SLA without existing Preloader/server credits | Secondary fallback only if confirmed |
| **Typhon Tool (`v42.00.000.129`, `typhontool.com`)** | Website `server_status` (`5s` heartbeat): **`NEW MTK V6` `Operational` (`10 / 20 credits`)**; Desktop client (`22:51:18`): **`NEW MTK V6 [NEW]` `Работает` (`10 credits`, `7/10 online`)** | **Fits `$10` ONLY if `degas` charges `10` credits (`1,000 RUB` on Plati `6472878`), NOT `20` (`2,000 RUB`)!** | **Primary candidate — verify exact `10` vs `20` credit prompt with `0.00` balance first** |

---

## 2. Local Typhon Tool `v42.00.000.129` Forensic Inspection (`Observed` + `Executed`)

1. **Auto-fetched `degas` Auth & DA files (`<LOCAL_APPDATA>\Temp\typhon_da\`):**
   - `degas_new_auth_sv5.auth` (`2,272` bytes, `SHA-256: f09ea54fefe9bb0295612d88d5fddf1ffad8eaf1b2b80ac5193c551cbce33970`):
     - Byte-for-byte identical to `<TYPHON_DIR>\bin\mtk\new_auth_sv5.auth` and `CF-Tools/new_auth_sv5.auth` (`0x2b8` root `feb9ea7663bfb677`, `0x4c4` New Sec `e2f9543a29662458`, `0x6d0` stock DA signer `9a106376945f6b30`, `16`-byte `GFH type=0x60` trailer).
   - `degas_DA_BR_OS3.0.303.0.bin` (`1,240,020` bytes, `SHA-256: 8a3ea1c154fae38b9e828f4480122e294f24ae6217bdc51e4464029eacbf8015`):
     - **Byte-for-byte identical** to `degas_global_images_OS3.0.305.0.WNEMIXM_16.0\images\download_agent\DA_BR.bin` (despite the `OS3.0.303.0` filename label).
   - **Step-1 UI (`1 DA / Auth`):**
     - `Auth file`: keep auto-selected `degas_new_auth_sv5.auth`.
     - `Cert file`: leave empty (`stock OS3.0.305.0` and `<TYPHON_DIR>` contain zero `.cert` files; not required for V6 SV5 `.auth` + SLA flow).
     - `DA file`: keep auto-selected `degas_DA_BR_OS3.0.303.0.bin` (identical SHA-256 to `OS3.0.305.0 DA_BR.bin`).
     - `Model`: `Xiaomi Xiaomi 14T (degas)`.
     - Confirmed device detection in UI: `MediaTek V6 Device — Dimensity 8300-Ultra (MT6897) — Mode: MediaTek BROM` (Windows PnP clean `MediaTek USB Port (COM9)` without conflicting `libusb0` filter).

2. **Installed SPFT V6 Libraries (`<TYPHON_DIR>\bin\Interface\`):**
   - `flash.dll`: `1,579,008` B (`8a0a215d785c0e6044001e91...`)
   - `FlashtoollibEx.dll`: `5,026,304` B (`6bad79d208953f331d5c7c9f...`)
   - `FlashToolLib.v1.dll`: `2,983,424` B (`33a08e3429f5a13820efcea1...`)
   - `SLA_Challenge.dll`: `482,304` B (`afac87ca9ab9a6c69f361545...`)
   - `TyphonTool.exe` (`37,814,272` B) uses `.themida`/`.boot` protection (`0` plaintext `degas`/credit strings on disk).

---

## 3. Credit Pricing & Verified Russia Resellers (`Observed`)

- **Website vs Desktop Credit Gap (`10` vs `20`):**
  - `typhontool.com/server_status` lists `NEW MTK V6` as `10 / 20 credits`.
  - Desktop client `Статус сервера` (`22:51:18`) lists `NEW MTK V6 [NEW]` as `10 credits` (`Работает`).
  - Release changelogs (`v42.00.000.89`, `v42.00.000.96`) document pre-auth balance verification (`available vs required credits` reported before server authorization when balance is insufficient).
  - **Mandatory check before paying:** Advance through `(1) DA / Auth` -> `(2) Firmware` (`full_ab_os305\images`, mode strictly `Download Only`) -> `(3) Flash` while balance is `0.00` to observe the exact required credit count (`10` vs `20`) and confirm partition selection matches the `64`-partition dual-slot bundle.
- **Russia Resellers Verified via `typhontool.com/api_resellers.php` (`19` official partners) & Plati.Market:**
  1. **`3GSM`** (`country=Russia`, `https://3gsm.ru/`, Telegram `@news3gsm`, accepts `visa`/`mastercard`/`crypto`/`bank`; homepage explicitly lists `Typhon Tool`).
  2. **`SOFT-UNLOCK`** (`country=Russia`, `https://soft-unlock.com/`, Telegram `@soft_service_55`, accepts `RUB`, `visa`/`mastercard`/`crypto`).
  3. **`FENIX-GSM` on Plati.Market** (`[6472878] Typhon Auth Tool — Кредиты`, `100 RUB` per credit, `_unit_cnt_min=2` -> `10 credits = 1,000 RUB` base before Plati payment fee; listing has `0` sales yet, overall seller profile shows `1,977` sales / `73` reviews / `0` negative reviews).

---

## 4. Next Verification Steps

1. Advance Typhon Tool Step `1` -> Step `2` (`Firmware`: `<WORK_DIR>\degas_recovery_ready\full_ab_os305\images`, verify **`Download Only`** mode — never `Format All`) -> inspect `(2)` & `(3)` with balance `0.00` to confirm exact required credits (`10` vs `20`) before buying credits.
2. Compare live `10`-credit total price between official RU resellers (`3gsm.ru` / `soft-unlock.com`) and Plati `6472878` (`1,000 RUB` + gateway fee), confirming `MTK V6 New` instant/SLA availability with the reseller before checkout.
