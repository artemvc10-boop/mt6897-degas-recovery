# Live USB Watch & Read-Only BROM Diagnostics Report (`MT6897` / `degas`)

**Date / Time:** 2026-11-30 22:48 (local time, `48-22-30-11-2026`)
**Scope:** Live hardware testing of `tools/brom_probe/watch_degas_usb.py` across physical button combinations, non-halting BROM read-only protocol sweep (`probe_brom_readonly.py`), and verification of `0xD0`/`0xD1` (`0x1D08`), `0xDA` (`0x0` zero-stub vs `0x1D1A`), `0xFB`, `0xDD`, `0xE2` (`0x1D0C`), and pre-`0xD7` `0xE3` behavior on live `COM8`.

---

## 1. Live `watch_degas_usb.py` Across All Button Combinations (`Observed`)

Command run (`40ms` SetupAPI + pyserial polling across normal plug, `Vol-`, `Vol+`, and `Vol+ + Vol-`):
```powershell
python tools\brom_probe\watch_degas_usb.py --seconds 60
```

Observed output (`22:39:43.339` – `22:40:43.346`):
```text
[22:39:43.344] INITIAL  USB  [MediaTek BootROM (BROM)] MediaTek USB Port (COM8) | USB\VID_0E8D&PID_0003\8&F2CB6FA&0&8
[22:39:51.094] REMOVE   USB  [MediaTek BootROM (BROM)] MediaTek USB Port (COM8) | USB\VID_0E8D&PID_0003\8&F2CB6FA&0&8
[22:39:53.251] ARRIVE   USB  [MediaTek BootROM (BROM)] MediaTek USB Port (COM8) | USB\VID_0E8D&PID_0003\8&F2CB6FA&0&8
[22:40:06.042] REMOVE   USB  [MediaTek BootROM (BROM)] MediaTek USB Port (COM8) | USB\VID_0E8D&PID_0003\8&F2CB6FA&0&8
[22:40:27.860] ARRIVE   USB  [MediaTek BootROM (BROM)] MediaTek USB Port (COM8) | USB\VID_0E8D&PID_0003\8&F2CB6FA&0&8
[22:40:32.531] REMOVE   USB  [MediaTek BootROM (BROM)] MediaTek USB Port (COM8) | USB\VID_0E8D&PID_0003\8&F2CB6FA&0&8
[22:40:35.692] ARRIVE   USB  [MediaTek BootROM (BROM)] MediaTek USB Port (COM8) | USB\VID_0E8D&PID_0003\8&F2CB6FA&0&8
[22:40:40.368] REMOVE   USB  [MediaTek BootROM (BROM)] MediaTek USB Port (COM8) | USB\VID_0E8D&PID_0003\8&F2CB6FA&0&8
[22:40:43.346] Watch finished.
```

**Conclusion:** Every physical replug across all tested button combinations enumerated **strictly** as `USB\VID_0E8D&PID_0003` (`COM8`). **Zero** transient PreLoader (`0E8D:2000`), DA (`0E8D:2001`), or Fastboot (`18D1:D00D`) interfaces appeared even at `40ms` resolution.

*Tool polish:* Added `:0003` / `:2000` / `:2001` / `:D00D` keys to `LABELS` in `tools/brom_probe/watch_degas_usb.py` and formatted `INITIAL COM:` with `_classify(hwid)` so serial-port lines label as `[MediaTek BootROM (BROM)]` consistently. Re-verified with `--seconds 1`:
```text
[22:47:21.701] INITIAL  USB  [MediaTek BootROM (BROM)] MediaTek USB Port (COM8) | USB\VID_0E8D&PID_0003\8&F2CB6FA&0&8
[22:47:21.701] INITIAL  COM:COM8 [MediaTek BootROM (BROM)] MediaTek USB Port (COM8) | USB VID:PID=0E8D:0003 SER= LOCATION=1-8
```

---

## 2. Live Read-Only BROM Probe (`probe_brom_readonly.py`, `COM8`)

### 2.1 Fresh Session + `0xE2` + `0xD1` (`22:40+`)
```powershell
python tools\brom_probe\probe_brom_readonly.py --wait 60 --auth D:\MiFlashPro\SP_Flash_Tool_V6\auth_sv5.auth --probe-read32
```
Observed sanitized JSON:
```json
{
  "port": "COM8",
  "handshake": "fresh_4byte",
  "cmd_0xFE": { "cmd": "0xfe", "reply_byte": "0xfe", "echoed_same": true },
  "cmd_0xFF": { "cmd": "0xff", "reply_byte": "0x5", "echoed_same": false },
  "hw_code_0xFD": { "hw_code": "0x1203", "st": "0x0" },
  "hw_sw_ver_0xFC": { "sub": "0x8a00", "ver": "0xca00", "sw": "0x0", "st": "0x0" },
  "brom_log_0xDF": { "st": "0x0", "text": "F0: 102B 0000\n\rF7: 0000 0000\n\rV0: 0000 0000 [0001]\n\rDC: 0000 0000" },
  "target_config_0xD8": { "val": "0xe7", "st": "0x0" },
  "me_id_0xE1": { "st": "0x0", "len": 16, "value": "<ME_ID_REDACTED>" },
  "soc_id_0xE7": { "st": "0x0", "len": 32, "value": "<SOC_ID_REDACTED>" },
  "send_auth_0xE2": { "st1": "0x0", "chk": "0x30da", "xor_match": true, "st2": "0x0", "accepted": true },
  "read32_0xD1": { "st1": "0x1d08", "blocked": true }
}
```
Key behavioral observations:
- `0xFE` echoed `0xfe` (hardware BootROM stage), `0xFF` returned raw `0x5` (BROM protocol v5).
- `0xE1` (`GET_ME_ID`) succeeded (`st=0x0`, `len=16`).
- `0xDF` (`BROM_LOG`) drains on first read (`F0: 102B 0000 ...`); subsequent `0xDF` calls in the same session return `st=0x0, text=null`.
- Unlike `0xD7 -> 0x1d0d` (which halts the BROM VCOM command loop), **`0xD1 -> 0x1d08` does NOT halt BROM** — follow-up `0xFD` returned `fd12030000`.

### 2.2 Extended Read-Only Sweep (`--probe-ext` + `0xDA` Address Matrix)
Added framed `--probe-ext` checks to `tools/brom_probe/probe_brom_readonly.py` (`0xFB`, `0xDD`, `0xD0`, and properly framed read-only `0xDA mode=0` reading `st1` + payload + `st2`).

Live probe on `0xDA (mode=0)` across candidate addresses (`len=4` or `len=8`):
```text
0xDA(0, 0x00000000, 8) -> {'raw': '000000000000000000000000', 'len': 12}  (st1=0x0000, 8B zero, st2=0x0000)
0xDA(0, 0x00000020, 4) -> {'raw': '1d1a', 'len': 2}                      (st1=0x1D1A)
0xDA(0, 0x00000100, 4) -> {'raw': '1d1a', 'len': 2}                      (st1=0x1D1A)
0xDA(0, 0x00100a00, 4) -> {'raw': '1d1a', 'len': 2}                      (st1=0x1D1A)
0xDA(0, 0x1c007000, 4) -> {'raw': '1d1a', 'len': 2}                      (st1=0x1D1A)
0xFD check             -> fd12030000
```

Live JSON run of updated `probe_brom_readonly.py --wait 2 --auth ...auth_sv5.auth --probe-ext --probe-read32`:
- `handshake`: `"already_synced_echo"`
- `send_auth_0xE2`: `{"st1": "0x1d0c"}` (`NO_AUTH_NEEDED` — BROM remembers the earlier `0xE2` acceptance in the same power-on session!)
- `pl_cap_0xFB`: `{"echo": true, "extra_len": 0, "extra_hex": null}` (non-halting, no payload)
- `debuglog_0xDD`: `{"len": 0, "text": ""}` (non-halting, `0` bytes)
- `read16_0xD0`: `{"st1": "0x1d08", "blocked": true}` (non-halting)
- `reg_read_0xDA_zero`: `{"addr": "0x0", "st1": "0x0", "data_hex": "00000000", "st2": "0x0"}`
- `reg_read_0xDA_wdt`: `{"addr": "0x1c007000", "st1": "0x1d1a", "blocked": true}`
- `read32_0xD1`: `{"st1": "0x1d08", "blocked": true}`
- `post_probe_0xFD`: `{"hw_code": "0x1203", "st": "0x0"}`

**Conclusion on `0xDA`:** `MT6897` (`0x1203`) BootROM explicitly guards `0xDA` (`brom_register_access`): address `0x0` returns a zeroed stub (`st1=0x0`, zeros, `st2=0x0`), while all tested non-zero ROM/SRAM/MMIO addresses (`0x20`, `0x100`, `0x100A00`, `0x1C007000`) immediately return `0x1D1A` (denied/restricted) without halting USB VCOM.

### 2.3 Clean Pre-`0xD7` SLA Challenge Read (`--probe-sla`)
Command run on the still-live `COM8` session (without calling `0xD7` first):
```powershell
python tools\brom_probe\probe_brom_readonly.py --wait 2 --probe-sla
```
Observed result:
```json
"sla_0xE3": {
  "st1": "0x0",
  "clen": 16,
  "challenge": "<SLA_CHALLENGE_16_BYTES>"
}
```
Confirms that **only** calling `0xD7 -> 0x1d0d` halts BROM (`echo_fail` in earlier runs); calling `0xE3` cleanly retrieves the 16-byte SLA challenge (`st1=0x0`, `clen=16`) and waits for the host's `u32` response length + signature (`BootRom::qualify_host` in `flash.dll`). Because `0xE3` enters challenge-response state expecting `response_len`, `--probe-sla` runs last in `probe_brom_readonly.py`.

---

## 3. Verification Status Summary

- `python -m py_compile` on `watch_degas_usb.py` and `probe_brom_readonly.py`: **PASS**
- `python tools\brom_probe\test_xiaomi_auth_and_da_offline.py`: **PASS** (`ALL OFFLINE VERIFICATION TESTS PASSED`)
- `python tools\brom_probe\watch_degas_usb.py --seconds 1`: **PASS** (labels `COM8` cleanly as `[MediaTek BootROM (BROM)]`)
- `python tools\brom_probe\probe_brom_readonly.py --help`: **PASS**
- Leak check on all new/updated files: **Verified before commit**
