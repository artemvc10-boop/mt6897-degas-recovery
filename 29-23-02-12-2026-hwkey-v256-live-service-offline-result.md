# Live `HW-Key Tool v2.5.6` `0`-Credit Test on `degas` (`Service Offline right now`)

- **Date:** 2026-12-02 (`23:28–23:29 +07:00`)
- **Target:** Xiaomi 14T (`degas` / `MT6897`, Mask BROM `VID_0E8D&PID_0003` on `COM9`)
- **Configuration Tested:**
  - `DL-Agent`: `D:/PortWork/degas_recovery_ready/full_ab_os305/images/download_agent/DA_BR.bin`
  - `Sign/Auth`: `C:/TyphonTool/bin/mtk/new_auth_sv5.auth` (`2,272` B, `SHA-256: f09ea54fefe9bb02...` — replaced initial user selection of `SP_Flash_Tool_V6/auth_sv5.auth` `f75f4387b279e272` which only signs `ENG DA_BR.bin`)
  - `Scatter`: `D:/PortWork/degas_recovery_ready/full_ab_os305/images/download_agent/flash.xml` (`64` dual-slot partitions, `Download Only`, `Reboot Device`)

---

## 1. Live `HW-Key Tool v2.5.6` Output (`Observed`, Sanitized)

Even though `https://www.hwkey.com/#service-prices` showed `Xiaomi MTK V6 Auth (mtkv6, 6 cr): Online` and the UI prompt displayed `[2] credits`, clicking `Yes` at `0 Credits` immediately confirmed the server-side `New SLA MTK V6 Auth` (`newslamtkv6`) outage:

```text
Operation : Flash Firmware
Select Model : degas : Xiaomi Xiaomi 14T

Waiting for mtk usb device... OK
Port name : MediaTek USB Port (COM9)
Driver : wdm_usb:10.0.26100.9974:06/21/2006
Manufacturer : MediaTek Inc.
Connecting comport... OK
Handshaking protocol... OK
Getting HW-CODE... OK
HW CODE : [0x1203]
Configration protocol... OK
Searching hw-config info... OK
HW VER : CA00, SW VER : 0000, HW SUB CODE : 8A00
Detect chip : MT6897
SBC : True SLA : True DAA : True
Reading bl ver... OK
MEID : <ME_ID>
SOCID : <SOC_ID>
Loading Selected D-Agent file... OK
Parsing D-Agent file... OK
Handling SLA... OK
Waiting user acception... accepted
This operation will cost [2] credits, do you want to continue?
 accepted by user
Your Credits : 0 Credits
Calculating token form server... Error
Service Offline right now
```

---

## 2. Key Conclusions

1. **Pre-spend check avoided wasted credit purchase (`600–1,200 RUB`):** `HW-Key Tool v2.5.6` routes `degas` (`New SLA`) to the offline `New SLA MTK V6 Auth` backend (`Service Offline right now`) despite showing `Xiaomi MTK V6 Auth: Online` and prompting `[2] credits` in the dialog.
2. **Consolidated Tool Comparison (`2026-12-02`):**
   - **`Phoenix Service Tool v10.6.0`:** `Xiaomi MTK V6 New Sec` = `OFFLINE` (only tool still priced at `10` credits; user already holds `10` credits on account).
   - **`Typhon Tool v42.0.0.129`:** `NEW MTK V6` = **verified live online**, accepts `degas` + `full_ab_os305`, requires **`20` credits** (`2x MTK V6`, `~2,000 RUB` on Plati `6472878`).
   - **`HW-Key Tool v2.5.6`:** Verified live **`Service Offline right now`** (`Calculating token form server... Error`).
   - **`Xiaomi BD Auth Tool` (`V5.3.2`):** `@bdauthstatus` global outage since `2026-11-17` (*"DO NOT purchase any credits"*); Defender flags binary `Trojan:Win32/Ravartar!rfn`.
   - **`XRT` / `XMT` / `AuthFlashTool` / `AMT` / `DFT Pro`:** `V6 New` offline, static/unverified, or ADB/Meta/extra-credit gated without cold `0E8D:0003` `0xE3` BROM SLA.
