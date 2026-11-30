#!/usr/bin/env python3
"""
Read-only USB/CDC/VCOM port-behavior profiler for MediaTek MT6897 (degas) BootROM.

Measures:
1. Active USB PnP instance, parent hub, port index, registry Device Parameters, and driver info.
2. Live USB descriptors from the parent hub via DeviceIoControl (0x220448 / 0x220410):
   negotiated speed, endpoints, CDC ACM descriptors, string-length overruns, and EP0 stalls.
3. Windows COM properties (GetCommProperties) and serial line behavior:
   DTR/RTS modem status reaction, Break tolerance, baud-rate independence, 0xFD round-trip latency,
   and post-handshake echo contract (A0/0A/50/05 + single-byte default echo).
4. Optional --watch-idle mode to observe cold-plug USB stability without opening COM or sending A0.
"""
from __future__ import annotations

import argparse
import ctypes
import ctypes.wintypes as wt
import json
import statistics
import struct
import time
import winreg
import serial
import serial.tools.list_ports


GUID_DEVINTERFACE_USB_HUB = "{f18a0e88-c30c-11d0-8815-00a0c906bed8}"
IOCTL_USB_GET_NODE_CONN_EX = 0x220448
IOCTL_USB_GET_DESC_FROM_NODE = 0x220410

SPEED_MAP = {0: "Low", 1: "Full", 2: "High", 3: "Super"}
EP_TYPE_MAP = {0: "CTRL", 1: "ISO", 2: "BULK", 3: "INT"}


class COMMPROP(ctypes.Structure):
    _fields_ = [
        ("wPacketLength", wt.WORD),
        ("wPacketVersion", wt.WORD),
        ("dwServiceMask", wt.DWORD),
        ("dwReserved1", wt.DWORD),
        ("dwMaxTxQueue", wt.DWORD),
        ("dwMaxRxQueue", wt.DWORD),
        ("dwMaxBaud", wt.DWORD),
        ("dwProvSubType", wt.DWORD),
        ("dwProvCapabilities", wt.DWORD),
        ("dwSettableParams", wt.DWORD),
        ("dwSettableBaud", wt.DWORD),
        ("wSettableData", wt.WORD),
        ("wSettableStopParity", wt.WORD),
        ("dwCurrentTxQueue", wt.DWORD),
        ("dwCurrentRxQueue", wt.DWORD),
        ("dwProvSpec1", wt.DWORD),
        ("dwProvSpec2", wt.DWORD),
        ("wcProvChar", wt.WCHAR * 1),
    ]


def find_present_mtk_port(preferred: str | None) -> tuple[str | None, dict]:
    ports = list(serial.tools.list_ports.comports())
    for p in ports:
        hwid = (p.hwid or "").upper()
        if "VID:PID=0E8D:" in hwid or "VID_0E8D&PID_" in hwid:
            return p.device, {
                "device": p.device,
                "description": p.description,
                "hwid": p.hwid,
                "vid": hex(p.vid) if p.vid is not None else None,
                "pid": hex(p.pid) if p.pid is not None else None,
                "location": p.location,
                "manufacturer": p.manufacturer,
                "serial_number": p.serial_number,
            }
    if preferred:
        for p in ports:
            if p.device.upper() == preferred.upper():
                return p.device, {"device": p.device, "description": p.description, "hwid": p.hwid}
    return None, {}


def locate_present_usb_instance(com_port: str) -> tuple[str | None, str | None, int | None, dict]:
    """Match an active COMx under HKLM\\...\\Enum\\USB via CfgMgr32 CM_Locate_DevNodeW."""
    cfg = ctypes.WinDLL("cfgmgr32")
    usb_root = r"SYSTEM\CurrentControlSet\Enum\USB"
    try:
        root_k = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, usb_root)
    except OSError:
        return None, None, None, {}

    with root_k:
        i = 0
        while True:
            try:
                vidpid = winreg.EnumKey(root_k, i)
                i += 1
            except OSError:
                break
            if "VID_0E8D" not in vidpid.upper():
                continue
            with winreg.OpenKey(root_k, vidpid) as vp_k:
                j = 0
                while True:
                    try:
                        inst = winreg.EnumKey(vp_k, j)
                        j += 1
                    except OSError:
                        break
                    inst_id = f"USB\\{vidpid}\\{inst}"
                    devnode = wt.DWORD(0)
                    if cfg.CM_Locate_DevNodeW(ctypes.byref(devnode), inst_id, 0) != 0:
                        continue
                    with winreg.OpenKey(vp_k, inst) as ik:
                        reg_params: dict = {}
                        try:
                            with winreg.OpenKey(ik, "Device Parameters") as pk:
                                k = 0
                                while True:
                                    try:
                                        n, v, _ = winreg.EnumValue(pk, k)
                                        reg_params[n] = v
                                        k += 1
                                    except OSError:
                                        break
                        except OSError:
                            pass
                        if str(reg_params.get("PortName", "")).upper() != com_port.upper():
                            continue
                        parent = wt.DWORD(0)
                        parent_id = None
                        if cfg.CM_Get_Parent(ctypes.byref(parent), devnode, 0) == 0:
                            buf = ctypes.create_unicode_buffer(512)
                            if cfg.CM_Get_Device_IDW(parent, buf, 512, 0) == 0:
                                parent_id = buf.value
                        try:
                            addr, _ = winreg.QueryValueEx(ik, "Address")
                            port_idx = int(addr)
                        except OSError:
                            port_idx = None
                        try:
                            loc, _ = winreg.QueryValueEx(ik, "LocationInformation")
                            reg_params["LocationInformation"] = loc
                        except OSError:
                            pass
                        return inst_id, parent_id, port_idx, reg_params
    return None, None, None, {}


def _hub_ioctl(handle: int, code: int, inbuf: bytes, out_size: int) -> tuple[bool, int, bytes]:
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    out = ctypes.create_string_buffer(out_size)
    ret = wt.DWORD(0)
    ok = k32.DeviceIoControl(handle, code, inbuf, len(inbuf), out, out_size, ctypes.byref(ret), None)
    return bool(ok), ctypes.get_last_error(), out.raw[: ret.value]


def _get_usb_desc(handle: int, port_idx: int, wval: int, widx: int, length: int) -> tuple[bool, int, bytes]:
    req = struct.pack("<IBBHHH", port_idx, 0x80, 6, wval, widx, length) + b"\x00" * length
    ok, err, raw = _hub_ioctl(handle, IOCTL_USB_GET_DESC_FROM_NODE, req, 12 + length)
    return ok, err, raw[12:] if ok and len(raw) > 12 else b""


def query_usb_descriptors(parent_id: str, port_idx: int) -> dict:
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    hub_path = rf"\\.\{parent_id.replace(chr(92), '#')}#{GUID_DEVINTERFACE_USB_HUB}"
    h = k32.CreateFileW(hub_path, 0xC0000000, 3, None, 3, 0, None)
    if h in (-1, 0, 0xFFFFFFFFFFFFFFFF):
        return {"error": f"hub_open_failed_err_{ctypes.get_last_error()}", "hub_path": hub_path}

    res: dict = {"hub_path": hub_path, "port_index": port_idx}
    try:
        ok, err, data = _hub_ioctl(h, IOCTL_USB_GET_NODE_CONN_EX, struct.pack("<I", port_idx) + b"\x00" * 512, 516)
        if ok and len(data) >= 35:
            _, _, bcd_usb, cls, sub, proto, max_pkt0, vid, pid, bcd_dev, i_mfg, i_prod, i_sn, num_cfg = struct.unpack_from(
                "<BBHBBBBHHHBBBB", data, 4
            )
            cur_cfg, speed, is_hub = data[22], data[23], bool(data[24])
            dev_addr, open_pipes, conn_status = struct.unpack_from("<HII", data, 25)
            pipes = []
            off = 35
            for _ in range(min(open_pipes, 8)):
                if off + 11 > len(data):
                    break
                _, _, ep_addr, attr, ep_max, iv, _ = struct.unpack_from("<BBBBHBI", data, off)
                pipes.append({
                    "ep": hex(ep_addr),
                    "dir": "IN" if (ep_addr & 0x80) else "OUT",
                    "type": EP_TYPE_MAP.get(attr & 3, attr & 3),
                    "max_pkt": ep_max,
                    "interval": iv,
                })
                off += 11
            res["connection"] = {
                "speed": SPEED_MAP.get(speed, speed),
                "is_hub": is_hub,
                "dev_addr": dev_addr,
                "cur_cfg": cur_cfg,
                "open_pipes": open_pipes,
                "conn_status": conn_status,
                "bcdUSB": f"{bcd_usb:#06x}",
                "bcdDevice": f"{bcd_dev:#06x}",
                "device_class": f"{cls:02x}/{sub:02x}/{proto:02x}",
                "ep0_max_pkt": max_pkt0,
                "vid_pid": f"{vid:04x}:{pid:04x}",
                "string_indices": {"iMfg": i_mfg, "iProd": i_prod, "iSerialNumber": i_sn},
                "num_configs": num_cfg,
                "pipes": pipes,
            }

        ok_cfg, err_cfg, cfg_raw = _get_usb_desc(h, port_idx, 0x0200, 0, 256)
        if ok_cfg and cfg_raw:
            parsed_cfg = []
            pos = 0
            while pos + 2 <= len(cfg_raw):
                dl, dt = cfg_raw[pos], cfg_raw[pos + 1]
                if dl < 2 or pos + dl > len(cfg_raw):
                    break
                chunk = cfg_raw[pos : pos + dl]
                if dt == 2 and dl >= 9:
                    tot, nif, cfg_val, _, bm_attr, max_pwr = struct.unpack_from("<HBBBBB", chunk, 2)
                    parsed_cfg.append({"type": "Config", "total_len": tot, "num_if": nif, "cfg_val": cfg_val, "bmAttr": hex(bm_attr), "max_power_mA": max_pwr * 2})
                elif dt == 4 and dl >= 9:
                    ifn, alt, nep, c, s, p, iif = struct.unpack_from("<BBBBBBB", chunk, 2)
                    parsed_cfg.append({"type": "Interface", "if": ifn, "alt": alt, "num_ep": nep, "class_sub_proto": f"{c:02x}/{s:02x}/{p:02x}", "iInterface": iif})
                elif dt == 5 and dl >= 7:
                    ep, attr, maxp, iv = struct.unpack_from("<BBHB", chunk, 2)
                    parsed_cfg.append({"type": "Endpoint", "ep": hex(ep), "attr": hex(attr), "max_pkt": maxp, "interval": iv})
                elif dt == 0x24:
                    parsed_cfg.append({"type": "CDC_CS_INTERFACE", "subtype": hex(chunk[2]), "hex": chunk.hex()})
                pos += dl
            res["config_descriptor"] = parsed_cfg
        else:
            res["config_descriptor_error"] = err_cfg

        strings = {}
        for idx, lang in ((0, 0), (1, 0x0409), (2, 0x0409), (3, 0x0409)):
            ok_s, err_s, s_raw = _get_usb_desc(h, port_idx, 0x0300 | idx, lang, 128)
            if ok_s and len(s_raw) >= 2:
                blen, btype = s_raw[0], s_raw[1]
                pay = s_raw[2:blen]
                entry = {"bLength": blen, "bDescriptorType": hex(btype), "hex": pay.hex()}
                if idx > 0:
                    entry["text_preview"] = pay.decode("utf-16le", "replace")
                strings[f"String[{idx}]"] = entry
            else:
                strings[f"String[{idx}]"] = {"stall_or_error": err_s}
        res["strings"] = strings

        ep0_checks = {}
        for name, wval in (("DeviceQualifier_0x06", 0x0600), ("OtherSpeedConfig_0x07", 0x0700)):
            ok_q, err_q, q_raw = _get_usb_desc(h, port_idx, wval, 0, 64)
            ep0_checks[name] = {"ok": ok_q, "win32_err": err_q, "len": len(q_raw)}
        res["ep0_usb2_quirks"] = ep0_checks
    finally:
        k32.CloseHandle(h)
    return res


def probe_serial_behavior(com_port: str) -> dict:
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    s = serial.Serial(com_port, 115200, timeout=0.4, write_timeout=0.4)
    out: dict = {}
    try:
        cp = COMMPROP()
        cp.wPacketLength = ctypes.sizeof(cp)
        if k32.GetCommProperties(s._port_handle, ctypes.byref(cp)):
            out["comm_properties"] = {
                "max_tx_queue": cp.dwMaxTxQueue,
                "max_rx_queue": cp.dwMaxRxQueue,
                "max_baud_hex": hex(cp.dwMaxBaud),
                "prov_subtype": cp.dwProvSubType,
                "caps_hex": hex(cp.dwProvCapabilities),
                "settable_baud_hex": hex(cp.dwSettableBaud),
            }

        # Drain stale input and verify live BROM command responsiveness (0xFD or handshake).
        _ = s.read(64)
        s.write(b"\xFD")
        s.flush()
        probe_fd = s.read(8)
        if probe_fd == b"\xfd\x12\x03\x00\x00":
            out["initial_state"] = "already_synced"
        elif not probe_fd:
            # Attempt fresh 4-byte BROM handshake if device hasn't been synced yet.
            seq = [(0xA0, 0x5F), (0x0A, 0xF5), (0x50, 0xAF), (0x05, 0xFA)]
            hs_ok = False
            s.write(bytes([seq[0][0]]))
            s.flush()
            r0 = s.read(1)
            if r0 == bytes([seq[0][1]]):
                hs_ok = all((s.write(bytes([tx])), s.flush(), s.read(1) == bytes([rx]))[2] for tx, rx in seq[1:])
                out["initial_state"] = "fresh_handshake_completed" if hs_ok else "partial_handshake_fail"
            elif r0 == bytes([seq[0][0]]):
                _ = s.read(16)
                out["initial_state"] = "already_synced_echo"
            else:
                out["initial_state"] = f"unresponsive_rx_{r0.hex() or 'timeout'}"
                return out
        else:
            out["initial_state"] = f"unexpected_0xFD_{probe_fd.hex()}"
            return out

        # Modem control lines & break immunity.
        modem = []
        for dtr, rts in ((True, True), (False, False), (True, False), (False, True), (True, True)):
            s.dtr, s.rts = dtr, rts
            time.sleep(0.02)
            modem.append({"dtr": dtr, "rts": rts, "cts": s.cts, "dsr": s.dsr, "cd": s.cd, "ri": s.ri})
        out["modem_lines_changed"] = any(m["cts"] or m["dsr"] or m["cd"] or m["ri"] for m in modem)

        s.send_break(0.05)
        time.sleep(0.03)
        unsolicited_after_break = s.read(16)

        baud_tests = {}
        for baud in (9600, 115200, 921600):
            s.baudrate = baud
            t0 = time.perf_counter()
            s.write(b"\xFD")
            s.flush()
            r = s.read(5)
            baud_tests[str(baud)] = {"reply": r.hex(), "ms": round((time.perf_counter() - t0) * 1000, 3)}
        s.baudrate = 115200
        out["break_and_baud"] = {
            "unsolicited_after_50ms_break": unsolicited_after_break.hex() if unsolicited_after_break else None,
            "baud_sweep": baud_tests,
        }

        # Sync-echo & 1-byte default echo check.
        echo_probe = {}
        for byte_val in (0xA0, 0x0A, 0x50, 0x05, 0x00):
            s.write(bytes([byte_val]))
            s.flush()
            echo_probe[hex(byte_val)] = s.read(4).hex()
        out["synced_echo_contract"] = echo_probe

        # 20x 0xFD round-trip latency distribution.
        lats = []
        all_ok = True
        for _ in range(20):
            t0 = time.perf_counter()
            s.write(b"\xFD")
            s.flush()
            r = s.read(5)
            lats.append((time.perf_counter() - t0) * 1000)
            if r != b"\xfd\x12\x03\x00\x00":
                all_ok = False
        out["latency_0xFD_x20_ms"] = {
            "all_ok": all_ok,
            "min": round(min(lats), 3),
            "median": round(statistics.median(lats), 3),
            "max": round(max(lats), 3),
        }
    finally:
        s.close()
    return out


def watch_idle(seconds: int) -> list[dict]:
    events = []
    prev = {p.device: p.hwid for p in serial.tools.list_ports.comports() if "0E8D" in (p.hwid or "").upper()}
    start = time.monotonic()
    events.append({"t_s": 0.0, "event": "INITIAL", "ports": prev})
    deadline = start + max(1, seconds)
    while time.monotonic() < deadline:
        cur = {p.device: p.hwid for p in serial.tools.list_ports.comports() if "0E8D" in (p.hwid or "").upper()}
        if cur != prev:
            events.append({"t_s": round(time.monotonic() - start, 3), "event": "CHANGE", "ports": cur})
            prev = cur
        time.sleep(0.05)
    events.append({"t_s": round(time.monotonic() - start, 3), "event": "DONE", "ports": prev})
    return events


def main() -> int:
    ap = argparse.ArgumentParser(description="Read-only USB/CDC/BROM port-behavior profiler for MT6897 degas")
    ap.add_argument("--port", default=None, help="Preferred COM port (auto-detects VID_0E8D if omitted)")
    ap.add_argument("--wait", type=int, default=15, help="Seconds to wait for VID_0E8D COM port")
    ap.add_argument("--watch-idle", type=int, default=0, help="Observe USB COM stability for N seconds WITHOUT opening COM")
    args = ap.parse_args()

    if args.watch_idle > 0:
        print(json.dumps({"watch_idle": watch_idle(args.watch_idle)}, indent=2))
        return 0

    deadline = time.monotonic() + max(0, args.wait)
    port, com_info = find_present_mtk_port(args.port)
    while port is None and time.monotonic() < deadline:
        time.sleep(0.15)
        port, com_info = find_present_mtk_port(args.port)
    if port is None:
        print(json.dumps({"error": "No MediaTek COM port present"}, indent=2))
        return 1

    inst_id, parent_id, port_idx, reg_params = locate_present_usb_instance(port)
    report: dict = {
        "com_info": com_info,
        "usb_instance_id": inst_id,
        "parent_hub": parent_id,
        "hub_port_index": port_idx,
        "registry_device_params": reg_params,
    }
    if parent_id and port_idx is not None:
        report["usb_descriptors"] = query_usb_descriptors(parent_id, port_idx)
    report["serial_behavior"] = probe_serial_behavior(port)
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
