#!/usr/bin/env python3
"""
Read-only diagnostic sweep for MediaTek MT6897 (degas) BootROM over serial VCOM.
Queries non-halting BROM info commands (0xFF, 0xFE, 0xFD, 0xFC, 0xDF, 0xD8, 0xE1, 0xE7)
plus optional 0xE2 auth and 0xE3 SLA challenge capture without triggering 0xD7 (0x1D0D).

By default, redacts ME_ID, SOC_ID, and 0xE3 nonce bytes for safe public log pasting.
"""
from __future__ import annotations

import argparse
import json
import os
import struct
import time
from pathlib import Path
import serial
import serial.tools.list_ports


SPFT_ROOT = Path(os.environ.get("SPFT_V6_ROOT", r"D:\MiFlashPro\SP_Flash_Tool_V6"))
DEFAULT_AUTH = SPFT_ROOT / "auth_sv5.auth"


def xor16(data: bytes) -> int:
    s = 0
    for i in range(0, len(data) - 1, 2):
        s ^= data[i] | (data[i + 1] << 8)
    if len(data) & 1:
        s ^= data[-1]
    return s & 0xFFFF


def find_brom_port(preferred: str) -> str | None:
    ports = list(serial.tools.list_ports.comports())
    for p in ports:
        hwid = (p.hwid or "").upper()
        if "VID:PID=0E8D:0003" in hwid or "VID_0E8D&PID_0003" in hwid:
            return p.device
    for p in ports:
        if p.device.upper() == preferred.upper():
            return p.device
    return None


class BromReadProbe:
    def __init__(self, port: str, timeout: float = 1.2):
        self.ser = serial.Serial(port, baudrate=115200, timeout=timeout, write_timeout=timeout)
        self.ser.reset_input_buffer()
        self.ser.reset_output_buffer()

    def close(self) -> None:
        self.ser.close()

    def write(self, data: bytes) -> None:
        self.ser.write(data)
        self.ser.flush()

    def read(self, n: int) -> bytes:
        buf = bytearray()
        deadline = time.time() + (self.ser.timeout or 1.2)
        while len(buf) < n and time.time() < deadline:
            chunk = self.ser.read(n - len(buf))
            if chunk:
                buf.extend(chunk)
        return bytes(buf)

    def handshake(self) -> str:
        seq = [(0xA0, 0x5F), (0x0A, 0xF5), (0x50, 0xAF), (0x05, 0xFA)]
        for _ in range(15):
            self.write(bytes([seq[0][0]]))
            r = self.read(1)
            if r == bytes([seq[0][1]]):
                for tx, rx in seq[1:]:
                    self.write(bytes([tx]))
                    if self.read(1) != bytes([rx]):
                        return "failed_seq"
                return "fresh_4byte"
            if r == bytes([seq[0][0]]):
                self.ser.reset_input_buffer()
                return "already_synced_echo"
        return "no_reply"

    def echo(self, cmd: int) -> bool:
        self.write(bytes([cmd]))
        return self.read(1) == bytes([cmd])

    def read_u8(self) -> int | None:
        r = self.read(1)
        return r[0] if len(r) == 1 else None

    def read_u16(self) -> int | None:
        r = self.read(2)
        return struct.unpack(">H", r)[0] if len(r) == 2 else None

    def read_u32(self) -> int | None:
        r = self.read(4)
        return struct.unpack(">I", r)[0] if len(r) == 4 else None

    def write_u32(self, v: int) -> bool:
        raw = struct.pack(">I", v)
        self.write(raw)
        return self.read(4) == raw

    def cmd_get_version_raw(self, cmd: int) -> dict:
        # 0xFF (GET_VERSION) and 0xFE (GET_BL_VER) echo back cmd ONLY in BROM or return version byte directly without cmd echo!
        self.write(bytes([cmd]))
        r = self.read(1)
        return {"cmd": hex(cmd), "reply_byte": hex(r[0]) if r else None, "echoed_same": (r == bytes([cmd]))}

    def cmd_blob(self, cmd: int) -> tuple[bytes | None, int | None]:
        if not self.echo(cmd):
            return None, None
        ln = self.read_u32()
        if ln is None or ln > 4096:
            return None, None
        data = self.read(ln)
        st = self.read_u16()
        return data, st

    def send_auth(self, auth_bytes: bytes) -> dict:
        exp_chk = xor16(auth_bytes)
        if not self.echo(0xE2):
            return {"error": "echo_fail"}
        if not self.write_u32(len(auth_bytes)):
            return {"error": "len_fail"}
        st1 = self.read_u16()
        if st1 is None or st1 > 0xFFF:
            return {"st1": hex(st1) if st1 is not None else None}
        for i in range(0, len(auth_bytes), 1024):
            self.write(auth_bytes[i : i + 1024])
        chk = self.read_u16()
        st2 = self.read_u16()
        return {
            "st1": hex(st1),
            "chk": hex(chk) if chk is not None else None,
            "xor_match": chk == exp_chk,
            "st2": hex(st2) if st2 is not None else None,
            "accepted": (chk == exp_chk and st2 == 0),
        }

    def read_sla_challenge(self) -> dict:
        if not self.echo(0xE3):
            return {"error": "echo_fail"}
        st1 = self.read_u16()
        if st1 is None or st1 > 0xFFF:
            return {"st1": hex(st1) if st1 is not None else None}
        clen = self.read_u32()
        if clen is None or clen > 256:
            return {"st1": hex(st1), "clen": clen}
        ch = self.read(clen)
        return {"st1": hex(st1), "clen": clen, "challenge": ch}

    def _probe_read(self, cmd: int, width_bytes: int, addr: int = 0x0, count: int = 1) -> dict:
        if not self.echo(cmd):
            return {"error": "echo_fail"}
        if not self.write_u32(addr):
            return {"error": "addr_fail"}
        if not self.write_u32(count):
            return {"error": "count_fail"}
        st1 = self.read_u16()
        if st1 is None or st1 > 0xFFF:
            return {"st1": hex(st1) if st1 is not None else None, "blocked": True}
        reader = self.read_u32 if width_bytes == 4 else self.read_u16
        vals = [reader() for _ in range(count)]
        st2 = self.read_u16()
        return {"st1": hex(st1), "vals": [hex(v) if v is not None else None for v in vals], "st2": hex(st2) if st2 is not None else None}

    def probe_read32(self, addr: int = 0x0, count: int = 1) -> dict:
        return self._probe_read(0xD1, 4, addr, count)

    def probe_read16(self, addr: int = 0x0, count: int = 1) -> dict:
        return self._probe_read(0xD0, 2, addr, count)

    def probe_reg_read(self, addr: int = 0x0, length: int = 4) -> dict:
        """Read-only 0xDA (brom_register_access mode=0) status check; strictly drains st1 + data + st2."""
        for label, val in (("mode", 0), ("addr", addr), ("len", length)):
            if label == "mode" and not self.echo(0xDA):
                return {"error": "echo_fail"}
            if not self.write_u32(val):
                return {"error": f"{label}_fail"}
        st1 = self.read_u16()
        if st1 is None or st1 != 0:
            return {"addr": hex(addr), "st1": hex(st1) if st1 is not None else None, "blocked": True}
        data = self.read(length)
        st2 = self.read_u16()
        return {
            "addr": hex(addr),
            "st1": hex(st1),
            "data_hex": data.hex(),
            "st2": hex(st2) if st2 is not None else None,
        }

    def probe_pl_cap(self) -> dict:
        old_t = self.ser.timeout
        self.ser.timeout = 0.25
        try:
            if not self.echo(0xFB):
                return {"error": "echo_fail"}
            raw = self.ser.read(8)
            return {"echo": True, "extra_len": len(raw), "extra_hex": raw.hex() if raw else None}
        finally:
            self.ser.timeout = old_t

    def probe_debuglog_dd(self) -> dict:
        if not self.echo(0xDD):
            return {"error": "echo_fail"}
        ln = self.read_u32()
        if ln is None or ln > 4096:
            return {"len": ln}
        data = self.read(ln) if ln else b""
        return {"len": ln, "text": data.decode("ascii", "replace") if data else ""}


def main() -> int:
    ap = argparse.ArgumentParser(description="Non-halting read-only MT6897 BootROM diagnostic probe")
    ap.add_argument("--port", default="COM8")
    ap.add_argument("--wait", type=int, default=45, help="Wait seconds for 0E8D:0003 / COM port")
    ap.add_argument("--auth", type=Path, default=None, help="Optional .auth file to test 0xE2 (e.g. auth_sv5.auth)")
    ap.add_argument("--probe-sla", action="store_true", help="Read 0xE3 SLA challenge length/presence (non-halting)")
    ap.add_argument("--probe-ext", action="store_true", help="Probe 0xFB, 0xDD, 0xD0(0), and framed read-only 0xDA(mode=0)")
    ap.add_argument("--probe-read32", action="store_true", help="Send 0xD1 READ32 at 0x0 (returns 0x1D08, non-halting on 0x1203)")
    ap.add_argument("--raw-local", action="store_true", help="Print full local ME_ID/SOC_ID/challenge hex (DO NOT COMMIT OUTPUT)")
    args = ap.parse_args()

    deadline = time.time() + max(0, args.wait)
    port = find_brom_port(args.port)
    if port is None and args.wait > 0:
        print(f"Waiting up to {args.wait}s for MediaTek BootROM (0E8D:0003 / {args.port})...")
        while time.time() < deadline:
            port = find_brom_port(args.port)
            if port is not None:
                break
            time.sleep(0.15)
    if port is None:
        print("ERROR: BootROM port not found. Unplug USB, hold Vol+ + Vol-, replug and retry.")
        return 1

    probe = BromReadProbe(port)
    report: dict = {"port": port}
    try:
        hs = probe.handshake()
        report["handshake"] = hs
        if hs == "no_reply":
            print(json.dumps(report, indent=2))
            return 2

        report["cmd_0xFE"] = probe.cmd_get_version_raw(0xFE)
        report["cmd_0xFF"] = probe.cmd_get_version_raw(0xFF)

        if probe.echo(0xFD):
            hw = probe.read_u16()
            st = probe.read_u16()
            report["hw_code_0xFD"] = {"hw_code": hex(hw) if hw is not None else None, "st": hex(st) if st is not None else None}
        if probe.echo(0xFC):
            sub, ver, sw, st = probe.read_u16(), probe.read_u16(), probe.read_u16(), probe.read_u16()
            report["hw_sw_ver_0xFC"] = {
                "sub": hex(sub) if sub is not None else None,
                "ver": hex(ver) if ver is not None else None,
                "sw": hex(sw) if sw is not None else None,
                "st": hex(st) if st is not None else None,
            }

        blog, blog_st = probe.cmd_blob(0xDF)
        report["brom_log_0xDF"] = {
            "st": hex(blog_st) if blog_st is not None else None,
            "text": blog.decode("ascii", "replace").strip() if blog else None,
        }

        if probe.echo(0xD8):
            tcfg, tst = probe.read_u32(), probe.read_u16()
            report["target_config_0xD8"] = {"val": hex(tcfg) if tcfg is not None else None, "st": hex(tst) if tst is not None else None}

        me, me_st = probe.cmd_blob(0xE1)
        report["me_id_0xE1"] = {
            "st": hex(me_st) if me_st is not None else None,
            "len": len(me) if me else 0,
            "value": (me.hex() if args.raw_local else "<ME_ID_REDACTED>") if me else None,
        }

        soc, soc_st = probe.cmd_blob(0xE7)
        report["soc_id_0xE7"] = {
            "st": hex(soc_st) if soc_st is not None else None,
            "len": len(soc) if soc else 0,
            "value": (soc.hex() if args.raw_local else "<SOC_ID_REDACTED>") if soc else None,
        }

        if args.auth is not None:
            report["send_auth_0xE2"] = probe.send_auth(args.auth.read_bytes())

        if args.probe_ext:
            report["pl_cap_0xFB"] = probe.probe_pl_cap()
            report["debuglog_0xDD"] = probe.probe_debuglog_dd()
            report["read16_0xD0"] = probe.probe_read16(0x0, 1)
            report["reg_read_0xDA_zero"] = probe.probe_reg_read(0x0, 4)
            report["reg_read_0xDA_wdt"] = probe.probe_reg_read(0x1C007000, 4)

        if args.probe_read32:
            report["read32_0xD1"] = probe.probe_read32(0x0, 1)

        if args.probe_sla:
            sla = probe.read_sla_challenge()
            ch = sla.pop("challenge", None)
            if ch is not None:
                sla["challenge"] = ch.hex() if args.raw_local else f"<SLA_CHALLENGE_{len(ch)}_BYTES>"
            report["sla_0xE3"] = sla

        if not args.probe_sla:
            if probe.echo(0xFD):
                hw = probe.read_u16()
                st = probe.read_u16()
                report["post_probe_0xFD"] = {"hw_code": hex(hw) if hw is not None else None, "st": hex(st) if st is not None else None}
            else:
                report["post_probe_0xFD"] = {"echo": False}
    finally:
        probe.close()

    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
