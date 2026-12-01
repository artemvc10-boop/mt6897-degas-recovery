# Forensic Review: `XiaomiBDAuthToolV5.3.2` Defender Alert & YouTube `RJKeoD88OdU` (`Xiaomi BD Auth V3.0` Crack Demo)

- **Date:** 2026-12-01 (18:06 local time)
- **Target Reviewed:**
  - `XiaomiBDAuthTool(1).rar` (`79,082,088` B, `sha256: 0212e72dfa39587592f42fa74955d79913d050d1c2b04908474e1b3ebc78cc2a`) -> unpacked `XiaomiBDAuthToolV5.3.2.exe` (`79,042,446` B, `sha256: c10047b99e57978f72946a011b1bae67f9856ca8e168b0d9dd47c3b6fdaa21e9`, unexecuted)
  - YouTube video `https://www.youtube.com/watch?v=RJKeoD88OdU` (*"XIAOMI AUTH TOOL | Lifetime login | Full Review"*, uploaded `2026-07-26`, `302 s`, `Typo GSM Premium`)

---

## 1. Local `XiaomiBDAuthToolV5.3.2.exe` Static & Defender Check (`Executed`)

- **Windows Defender Verdict (`01.12.2026 17:43:11`):**
  - Blocked with **`Trojan:Win32/Ravartar!rfn`** (`ThreatID: 2147965211`, `SeverityID: 5`, `CategoryID: 8`).
- **In-Memory PE Inspection (via `7z e -so -p123`, never executed):**
  - **Unsigned PE (`SignedBytes = 0`):** 32-bit x86 (`0x014c`) Delphi stub (`Timestamp=1992-06-19`) whose mapped sections (`CODE`..`.rsrc`) span only `0x28c00` (~167 KiB), followed by **`~78.8` MiB (`0x28c00..EOF`) of opaque encrypted/packed overlay** (`VMP` marker at `0x853fbe`) and API imports `ShellExecuteExA`, `MoveFileExA`, `RegOpenKeyExA`, `VirtualAlloc`.
- **Public Server Status (`search_web`, `2026-12-01`):**
  - Indexed `Xiaomi BD Auth Tool` (`xiaomibdteam.net` / `xiaomiauth.net`) status rows list **`MTK V6 New Sec` (`20` Credits)**, **`MTK V6 New Sec 2Auth` (`30` Credits)**, and **`MTK V6 Old Sec` (`16` Credits)** as **`OFFLINE`** *(live page check via browser subagent hit quota 429)*.

---

## 2. Frame-by-Frame Breakdown of YouTube `RJKeoD88OdU` (`Observed` in `read_file` MP4)

The video demonstrates **NOT** an official working server bypass, but a local fake-login patcher (`XiaomiBD_Tool_V3.0` + `Xiaomi_BD_Tool_Login` / `GSMYOGESH` from `softwarecrackguru`):

| Timestamp | Observed Event in Video | Technical Verdict for `degas` Recovery |
| :--- | :--- | :--- |
| `00:25`–`01:25` | Unpacks `XiaomiBD_Tool_V3.0.rar` & `Xiaomi_BD_Tool_Login.rar` and launches `XiaomiBDAuthToolV3.0.exe`. | Old `V3.0` UI binary wrapped with third-party loader. |
| `01:40`–`02:54` | Runs `XiaomiBDToolGSMYOGESH.exe` patcher (`Activate Now`) and clicks **Yes** to install **`Titanium Root Certificate Authority`** into Windows Trusted Root CA store + allows Windows Firewall access. | **Severe PC MITM/trojan risk:** never install rogue Root CA certificates or patchers on a main machine. |
| `03:17`–`03:38` | Client hits `The operation has timed out` -> falls back to local spoofed login (`9999 Credits`, demo account) displaying price list (`MediaTek V6 NEW : 15 Credits`, `MediaTek V6 Auth : 20 Credits`). | **Zero real Xiaomi server auth:** `9999 Credits` is purely cosmetic UI spoofing. |
| `04:06`–`04:10` | Opens **`Server Status`** tab -> table (`Server Name / Last Success Time / Status`) is **completely empty**. | Confirms no live HSM signing server is connected. |
| `04:44`–`04:55` | Opens **`Mediatek` -> `Flashing`** tab: UI lists **`Xiaomi 14T [degas]`**, **`Xiaomi New Sec`** checkbox, **`DA Server`**, **`ENG Preloader`**, **`Write Flash`**. | Confirms the genuine `Xiaomi BD Auth Tool` (`V3.0+`) model database *does* include `degas` (`New Sec`), **but** the cracked local emulator cannot generate `0xE3` BROM SLA signatures on real `MT6897` hardware. |

---

## 3. Operational Conclusion

- Do **not** run `RJKeoD88OdU`'s crack (`GSMYOGESH` / `Titanium Root Certificate Authority`) and do **not** bypass Defender for `XiaomiBDAuthToolV5.3.2.exe`.
- The video's cracked tool only spoofs the client login (`9999 Credits`) and opens an offline UI; real `0xE3` BROM authentication on `degas` still requires a live authorized Xiaomi server (`Phoenix` `Xiaomi MTK V6 New Sec` when online, verified remote master/tool, or official Xiaomi service center).
