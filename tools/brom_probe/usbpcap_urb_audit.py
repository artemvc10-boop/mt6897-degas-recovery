#!/usr/bin/env python3
"""
Windows USBPcap capture helper & pure-Python LINKTYPE_USBPCAP (DLT 249) URB decoder.

Use `--capture-cmd` to print the elevated USBPcapCMD.exe command targeting the Root Hub
that hosts VID_0E8D&PID_0003, then decode any resulting .pcap with `--decode capture.pcap`
to inspect every URB (SETUP/DATA/STATUS/COMPLETE, SET_LINE_CODING, SET_CONTROL_LINE_STATE,
BULK, INTERRUPT, ZLP, and microsecond timing deltas during open/close/reset).
"""
from __future__ import annotations

import argparse
import ctypes
import ctypes.wintypes as wt
import json
import struct
import winreg
from pathlib import Path


DLT_USBPCAP = 249

TRANSFER_NAMES = {
    0: "ISO",
    1: "INT",
    2: "CTRL",
    3: "BULK",
    0xFE: "IRP_INFO",
    0xFF: "UNKNOWN",
}

CTRL_STAGE_NAMES = {
    0: "SETUP",
    1: "DATA",
    2: "STATUS",
    3: "COMPLETE",
}

STD_REQUESTS = {
    0x00: "GET_STATUS",
    0x01: "CLEAR_FEATURE",
    0x03: "SET_FEATURE",
    0x05: "SET_ADDRESS",
    0x06: "GET_DESCRIPTOR",
    0x07: "SET_DESCRIPTOR",
    0x08: "GET_CONFIGURATION",
    0x09: "SET_CONFIGURATION",
    0x0A: "GET_INTERFACE",
    0x0B: "SET_INTERFACE",
}

CDC_REQUESTS = {
    0x20: "SET_LINE_CODING",
    0x21: "GET_LINE_CODING",
    0x22: "SET_CONTROL_LINE_STATE",
    0x23: "SEND_BREAK",
}


def decode_setup_packet(setup: bytes) -> str:
    if len(setup) < 8:
        return setup.hex()
    bm_req, b_req, w_val, w_idx, w_len = struct.unpack("<BBHHH", setup[:8])
    req_type = (bm_req >> 5) & 3
    direction = "IN" if (bm_req & 0x80) else "OUT"
    if req_type == 0:
        name = STD_REQUESTS.get(b_req, f"STD_0x{b_req:02x}")
        if b_req == 0x06:
            dt = (w_val >> 8) & 0xFF
            di = w_val & 0xFF
            dt_name = {1: "DEV", 2: "CFG", 3: "STR", 6: "DEV_QUAL", 7: "OTHER_SPD"}.get(dt, f"0x{dt:02x}")
            name = f"GET_DESCRIPTOR({dt_name}[{di}])"
    elif req_type == 1:
        name = CDC_REQUESTS.get(b_req, f"CLASS_0x{b_req:02x}")
    else:
        name = f"VENDOR_0x{b_req:02x}"
    return f"{direction} {name} bm=0x{bm_req:02x} wVal=0x{w_val:04x} wIdx=0x{w_idx:04x} wLen={w_len}"


def parse_usbpcap(path: Path, filter_dev: int | None = None, limit: int = 200) -> dict:
    raw = path.read_bytes()
    if len(raw) < 24:
        raise ValueError("File smaller than 24-byte PCAP global header")
    magic = struct.unpack_from("<I", raw, 0)[0]
    if magic not in (0xA1B2C3D4, 0xA1B23C4D):
        raise ValueError(f"Unsupported PCAP magic {magic:#x} (pcapng not supported directly; export as classic libpcap or pass USBPcapCMD output)")
    nanosec = magic == 0xA1B23C4D
    _vma, _vmi, _tz, _sf, _snap, network = struct.unpack_from("<HHIIII", raw, 4)
    if network != DLT_USBPCAP:
        raise ValueError(f"Expected LINKTYPE_USBPCAP (249), got DLT={network}")

    pos = 24
    first_ts = None
    prev_ts = None
    records = []
    total_packets = 0

    while pos + 16 <= len(raw):
        ts_sec, ts_sub, incl_len, orig_len = struct.unpack_from("<IIII", raw, pos)
        pos += 16
        pkt = raw[pos : pos + incl_len]
        pos += incl_len
        if len(pkt) < 27:
            continue
        total_packets += 1
        ts_us = ts_sec * 1_000_000 + (ts_sub // 1000 if nanosec else ts_sub)
        if first_ts is None:
            first_ts = ts_us
            prev_ts = ts_us

        hdr_len, irp_id, status, func, info, bus, dev, ep, transfer, data_len = struct.unpack_from("<HQIHBHHBBI", pkt, 0)
        if filter_dev is not None and dev != filter_dev:
            continue

        stage = None
        if transfer == 2 and hdr_len >= 28 and len(pkt) >= 28:
            stage = CTRL_STAGE_NAMES.get(pkt[27], f"STAGE_{pkt[27]}")

        payload = pkt[hdr_len : hdr_len + data_len]
        dir_str = "PDO->FDO" if (info & 1) else "FDO->PDO"
        t_name = TRANSFER_NAMES.get(transfer, hex(transfer))
        summary = payload[:32].hex()
        if transfer == 2 and stage == "SETUP" and len(payload) >= 8:
            summary = decode_setup_packet(payload[:8])
            if len(payload) > 8:
                summary += f" data={payload[8:].hex()}"
        elif transfer in (1, 3) and data_len == 0:
            summary = "<ZLP_OR_SUBMIT>"

        rec = {
            "t_ms": round((ts_us - first_ts) / 1000.0, 3),
            "dt_ms": round((ts_us - prev_ts) / 1000.0, 3),
            "irp": hex(irp_id),
            "dir": dir_str,
            "bus_dev_ep": f"{bus}:{dev}:0x{ep:02x}",
            "type": t_name,
            "stage": stage,
            "func": hex(func),
            "status": hex(status),
            "len": data_len,
            "summary": summary,
        }
        prev_ts = ts_us
        if len(records) < limit:
            records.append(rec)

    return {"pcap_records_total": total_packets, "shown": len(records), "records": records}


def run_self_test() -> int:
    # Build an in-memory synthetic classic PCAP with DLT=249 containing 2 USBPcap records:
    # (1) CDC SET_LINE_CODING SETUP (115200 8N1) and (2) Bulk OUT 0xFD
    hdr = struct.pack("<IHHiIII", 0xA1B2C3D4, 2, 4, 0, 0, 65535, DLT_USBPCAP)
    setup_pay = struct.pack("<BBHHH", 0x21, 0x20, 0, 0, 7) + struct.pack("<IBBB", 115200, 0, 0, 8)
    u1 = struct.pack("<HQIHBHHBBIB", 28, 0x1001, 0, 0x0008, 0, 1, 12, 0x00, 2, len(setup_pay), 0) + setup_pay
    p1 = struct.pack("<IIII", 1000, 100, len(u1), len(u1)) + u1

    u2 = struct.pack("<HQIHBHHBBI", 27, 0x1002, 0, 0x0009, 0, 1, 12, 0x01, 3, 1) + b"\xFD"
    p2 = struct.pack("<IIII", 1000, 550, len(u2), len(u2)) + u2

    tmp = Path(__file__).with_suffix(".selftest.pcap")
    tmp.write_bytes(hdr + p1 + p2)
    try:
        res = parse_usbpcap(tmp, filter_dev=12)
        assert res["pcap_records_total"] == 2
        assert "SET_LINE_CODING" in res["records"][0]["summary"]
        assert res["records"][1]["summary"] == "fd"
        assert abs(res["records"][1]["dt_ms"] - 0.45) < 0.01
    finally:
        tmp.unlink(missing_ok=True)
    print("SELF_TEST PASS:", json.dumps(res, indent=2))
    return 0


def list_root_hubs_and_capture_hint() -> dict:
    hubs = []
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Enum\USB\ROOT_HUB30") as rk:
            i = 0
            while True:
                try:
                    hubs.append(winreg.EnumKey(rk, i))
                    i += 1
                except OSError:
                    break
    except OSError:
        pass
    present_caps = []
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    for idx in range(1, 9):
        dev = rf"\\.\USBPcap{idx}"
        h = k32.CreateFileW(dev, 0x80000000, 3, None, 3, 0, None)
        err = ctypes.get_last_error()
        if h not in (-1, 0, 0xFFFFFFFFFFFFFFFF):
            k32.CloseHandle(h)
            present_caps.append({"device": dev, "accessible_now": True})
        elif err == 5:
            present_caps.append({"device": dev, "accessible_now": False, "note": "requires Administrator shell"})
    return {
        "root_hub30_instances": hubs,
        "usbpcap_devices": present_caps,
        "elevated_capture_example": r'"C:\Program Files\USBPcap\USBPcapCMD.exe" -d \\.\USBPcap4 -A -o D:\PortWork\degas_brom_usb.pcap',
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="USBPcap helper and pure-Python URB .pcap decoder for MT6897 USB audit")
    ap.add_argument("--capture-cmd", action="store_true", help="Print Root Hub inventory & elevated USBPcapCMD command")
    ap.add_argument("--decode", type=Path, default=None, help="Decode classic LINKTYPE_USBPCAP .pcap file")
    ap.add_argument("--dev", type=int, default=None, help="Filter decoded URBs by USB device address")
    ap.add_argument("--limit", type=int, default=200, help="Max decoded records to print")
    ap.add_argument("--self-test", action="store_true", help="Run built-in binary USBPcap decoder self-test")
    args = ap.parse_args()

    if args.self_test:
        return run_self_test()
    if args.capture_cmd:
        print(json.dumps(list_root_hubs_and_capture_hint(), indent=2))
        return 0
    if args.decode is not None:
        print(json.dumps(parse_usbpcap(args.decode, args.dev, args.limit), indent=2))
        return 0
    ap.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
