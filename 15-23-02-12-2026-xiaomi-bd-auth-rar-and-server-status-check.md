# `XiaomiBDAuthTool(1).rar` Archive Check & Official `@bdauthstatus` Server Timeline (`2026-12-02`)

- **Date:** 2026-12-02 (`23:12–23:15 +07:00`)
- **Archive Checked:** `<USER_DOWNLOADS>\XiaomiBDAuthTool(1).rar` (`79,082,088` B, RAR5, matching `https://download.xiaomibdteam.net/XiaomiBDAuthTool.rar`, `Last-Modified: Sat, 14 Nov 2026 09:10:19 GMT`)
- **Goal:** Verify whether `XiaomiBDAuthTool(1).rar` should be unpacked and whether `xiaomibdteam.net` servers are currently online for `degas`.

---

## 1. Archive & Windows Defender Findings (`Observed`)

- `7z l -p123` shows `XiaomiBDAuthTool(1).rar` contains a single executable: `XiaomiBDAuthToolV5.3.2.exe` (`79,042,446` B, dated `2026-11-14 15:59:11`).
- `<USER_DOWNLOADS>\XiaomiBDAuthTool_5.3.2\` is empty because Windows Defender quarantined `XiaomiBDAuthToolV5.3.2.exe` on `2026-12-01 17:43:11` (`ThreatID: 2147965211` — `Trojan:Win32/Ravartar!rfn`, unsigned Delphi stub + `78.8 MiB` encrypted/VMP overlay; see `06-18-01-12-2026-youtube-xiaomi-bd-auth-crack-and-defender-audit.md`).
- Defender controls must not be disabled or bypassed to force-extract a quarantined PE.

---

## 2. Official `@bdauthstatus` Server & Credit Status (`Observed`, `2026-12-02`)

Exact message timestamps fetched from `https://t.me/s/bdauthstatus` (`18` posts total):

- **`2026-07-20T14:49:51Z`:** Listed `DEGAS` under `MTK V6 NEW ... (Double Credit Dual Auth)(MULTI)`.
- **`2026-08-18T06:07:41Z`:** Pricing listed `MTK V6 NEW : 4 CRD` / `8 CRD (Dual Auth Device)`.
- **`2026-10-18T10:53:23Z`:** Updated pricing note `Flash - 1.40$ Max Dual Auth 2X Cut 2.80$`.
- **`2026-11-17T17:50:47Z`:** Official outage notice: *"ALL BD Tool Servers will remain OFFLINE for the next few days... Please DO NOT purchase any credits until further notice."*
- **`2026-12-02T08:56:48Z` & `08:58:59Z`:** Reseller/user password & API key reset notices on `https://user.xiaomibdteam.net/` — **no restoration notice** for auth/flash servers yet.
- Plati.Market `[6472872]` (`Xiaomi BD Auth Tool — Кредиты`, `FENIX-GSM`) lists `43 RUB` per unit (`min 5 = 215 RUB`), `0` sales.

---

## 3. Conclusion

- Do **not** bypass Defender for `XiaomiBDAuthToolV5.3.2.exe` and do **not** buy BD credits while `@bdauthstatus` has not lifted the `2026-11-17` global outage (`ALL BD Tool Servers will remain OFFLINE` / active panel password resets today `2026-12-02`).
