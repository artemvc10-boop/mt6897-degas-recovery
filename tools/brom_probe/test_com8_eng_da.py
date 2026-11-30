#!/usr/bin/env python3
"""
MT6897 (degas) COM8 BROM diagnostic probe for ENG vs Stock DA_BR.bin and .auth files.
Performs standard read/auth diagnostic commands only (no flash write, no exploit payload).
"""
import argparse
import os
import struct
import time
from pathlib import Path
import serial
import serial.tools.list_ports

STOCK_ROOT = Path(os.environ.get("DEGAS_STOCK_ROOT", r"D:\PortWork\stock\degas305"))
SPFT_ROOT = Path(os.environ.get("SPFT_V6_ROOT", r"D:\MiFlashPro\SP_Flash_Tool_V6"))

ENG_DA = STOCK_ROOT / "images" / "download_agent" / "DA_BR.bin"
STOCK_DA = STOCK_ROOT / "degas_global_images_OS3.0.305.0.WNEMIXM_16.0" / "images" / "download_agent" / "DA_BR.bin"
AUTH_FILES = {
    "auth_sv5": SPFT_ROOT / "auth_sv5.auth",
    "new_auth_sv5": Path.home() / "CF-Tools" / "bin" / "DA" / "Auth" / "new_auth_sv5.auth",
}


def xor16(data: bytes) -> int:
    s = 0
    for i in range(0, len(data) - 1, 2):
        s ^= data[i] | (data[i + 1] << 8)
    if len(data) & 1:
        s ^= data[-1]
    return s & 0xFFFF


def parse_da_stage1(path: Path, hw_code_expected: int = 0x1203) -> dict:
    raw = path.read_bytes()
    tag = raw[0x20:0x40].split(b"\x00", 1)[0].decode("ascii", errors="replace")
    da_cnt = struct.unpack_from("<I", raw, 0x68)[0]
    for i in range(da_cnt):
        base = 0x6C + i * 0xDC
        _magic, hw_code, _sub, _hwv, _swv, _r1, _pg, _r3, entry_idx, reg_cnt = struct.unpack_from("<HHHHHHHHHH", raw, base)
        if hw_code != hw_code_expected:
            continue
        reg_idx = entry_idx if entry_idx < reg_cnt else 0
        off, ln, load, m_off, sig_len = struct.unpack_from("<IIIII", raw, base + 20 + reg_idx * 20)
        return {
            "path": str(path),
            "tag": tag,
            "offset": off,
            "length": ln,
            "load_addr": load,
            "m_off": m_off,
            "sig_len": sig_len,
            "stage1": raw[off : off + ln],
        }
    raise RuntimeError(f"No DA entry for hw_code={hw_code_expected:#x} in {path}")


class BromSerial:
    def __init__(self, port: str, timeout: float = 1.5):
        self.ser = serial.Serial(port, baudrate=115200, timeout=timeout, write_timeout=timeout)
        self.ser.reset_input_buffer()
        self.ser.reset_output_buffer()

    def close(self):
        self.ser.close()

    def write(self, data: bytes):
        self.ser.write(data)
        self.ser.flush()

    def read(self, n: int) -> bytes:
        buf = bytearray()
        deadline = time.time() + self.ser.timeout
        while len(buf) < n and time.time() < deadline:
            chunk = self.ser.read(n - len(buf))
            if chunk:
                buf.extend(chunk)
        return bytes(buf)

    def handshake(self) -> bool:
        seq = [(0xA0, 0x5F), (0x0A, 0xF5), (0x50, 0xAF), (0x05, 0xFA)]
        for _ in range(15):
            self.write(bytes([seq[0][0]]))
            r = self.read(1)
            if r == bytes([seq[0][1]]):
                for tx, rx in seq[1:]:
                    self.write(bytes([tx]))
                    if self.read(1) != bytes([rx]):
                        return False
                return True
            if r == bytes([seq[0][0]]):
                self.ser.reset_input_buffer()
                return True
        return False

    def echo(self, b: int) -> bool:
        self.write(bytes([b]))
        return self.read(1) == bytes([b])

    def write32(self, v: int) -> bool:
        raw = struct.pack(">I", v)
        self.write(raw)
        return self.read(4) == raw

    def read16(self):
        r = self.read(2)
        return struct.unpack(">H", r)[0] if len(r) == 2 else None

    def read32(self):
        r = self.read(4)
        return struct.unpack(">I", r)[0] if len(r) == 4 else None

    def get_hw(self):
        hw = sub = ver = sw = None
        if self.echo(0xFD):
            hw = self.read16()
            _st = self.read16()
        if self.echo(0xFC):
            sub = self.read16()
            ver = self.read16()
            sw = self.read16()
            _st = self.read16()
        return hw, sub, ver, sw

    def get_target_config(self):
        if not self.echo(0xD8):
            return None, None
        return self.read32(), self.read16()

    def get_blob_cmd(self, cmd: int):
        if not self.echo(cmd):
            return None, None
        ln = self.read32()
        if ln is None or ln > 4096:
            return None, None
        data = self.read(ln)
        st = self.read16()
        return data, st

    def send_auth(self, auth_bytes: bytes):
        exp_chk = xor16(auth_bytes)
        if not self.echo(0xE2):
            return {"error": "echo_fail"}
        if not self.write32(len(auth_bytes)):
            return {"error": "len_fail"}
        st1 = self.read16()
        if st1 is None or st1 > 0xFFF:
            return {"st1": hex(st1) if st1 is not None else None}
        for i in range(0, len(auth_bytes), 1024):
            self.write(auth_bytes[i : i + 1024])
        chk = self.read16()
        st2 = self.read16()
        return {
            "st1": hex(st1),
            "chk": hex(chk) if chk is not None else None,
            "xor_expected": hex(exp_chk),
            "xor_match": chk == exp_chk,
            "st2": hex(st2) if st2 is not None else None,
            "accepted": (chk == exp_chk and st2 == 0),
        }

    def read_sla_challenge(self):
        if not self.echo(0xE3):
            return {"error": "echo_fail"}
        st1 = self.read16()
        if st1 is None or st1 > 0xFFF:
            return {"st1": hex(st1) if st1 is not None else None}
        clen = self.read32()
        if clen is None or clen > 256:
            return {"st1": hex(st1), "clen": clen}
        ch = self.read(clen)
        return {"st1": hex(st1), "clen": clen, "challenge_hex": ch.hex()}

    def test_da_header(self, addr: int, size: int, sig_len: int):
        if not self.echo(0xD7):
            return {"error": "echo_fail"}
        if not self.write32(addr):
            return {"error": "addr_fail"}
        if not self.write32(size):
            return {"error": "size_fail"}
        if not self.write32(sig_len):
            return {"error": "siglen_fail"}
        st = self.read16()
        return {"status": hex(st) if st is not None else None}


def find_brom_port(preferred_port: str) -> str | None:
    ports = list(serial.tools.list_ports.comports())
    for p in ports:
        hwid = (p.hwid or "").upper()
        if "VID:PID=0E8D:0003" in hwid or "VID_0E8D&PID_0003" in hwid:
            return p.device
    for p in ports:
        if p.device.upper() == preferred_port.upper():
            return p.device
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", default="COM8")
    ap.add_argument("--wait", type=int, default=30, help="Seconds to wait for 0E8D:0003 / COM port")
    ap.add_argument("--auth", choices=["auth_sv5", "new_auth_sv5"], default="auth_sv5")
    ap.add_argument("--da", choices=["eng", "stock"], default="eng")
    ap.add_argument("--probe-sla", action="store_true", help="Read 0xE3 SLA challenge instead of 0xD7 (0xD7 without SLA halts BROM)")
    args = ap.parse_args()

    da_path = ENG_DA if args.da == "eng" else STOCK_DA
    da = parse_da_stage1(da_path)
    auth_bytes = AUTH_FILES[args.auth].read_bytes()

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
        print(f"ERROR: BootROM port not found ({args.port} / 0E8D:0003). Close SPFlashToolV6, hold Vol+ + Vol-, replug USB and retry.")
        return

    print(f"Port: {port} | Auth: {args.auth} ({len(auth_bytes)} B) | DA: {da['tag']} ({da['length']} B)")
    brom = BromSerial(port)
    try:
        hs = brom.handshake()
        print("Handshake:", hs)
        if not hs:
            return
        hw, sub, ver, sw = brom.get_hw()
        print(f"Chip: hw={hex(hw) if hw is not None else None} sub={hex(sub) if sub is not None else None} ver={hex(ver) if ver is not None else None}")
        brom_log, log_st = brom.get_blob_cmd(0xDF)
        print(f"BROM log (0xDF) st={hex(log_st) if log_st is not None else None}: {brom_log.decode('ascii', 'replace').strip() if brom_log else None}")
        cfg, cfg_st = brom.get_target_config()
        print(f"TargetConfig (0xD8): val={hex(cfg) if cfg is not None else None} st={hex(cfg_st) if cfg_st is not None else None}")
        soc, soc_st = brom.get_blob_cmd(0xE7)
        print(f"SOC_ID (0xE7): st={hex(soc_st) if soc_st is not None else None} hex={soc.hex() if soc else None}")
        auth_res = brom.send_auth(auth_bytes)
        print("SendAuth (0xE2):", auth_res)
        cfg2, _ = brom.get_target_config()
        print("TargetConfig after 0xE2:", hex(cfg2) if cfg2 is not None else None)
        if args.probe_sla:
            print("SLA challenge (0xE3):", brom.read_sla_challenge())
        else:
            da_res = brom.test_da_header(da["load_addr"], da["length"], da["sig_len"])
            print("SendDA header (0xD7):", da_res)
    finally:
        brom.close()


if __name__ == "__main__":
    main()
