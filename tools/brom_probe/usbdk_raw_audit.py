#!/usr/bin/env python3
"""
Per-open dynamic UsbDk raw USB driver override & timing auditor for MT6897 (degas) BootROM.

Instead of replacing oem63.inf (usb2ser.sys) permanently or requiring unsigned kernel drivers
(blocked under Windows 11 HVCI), this tool uses the signed UsbDk kernel filter driver
via libusb-1.0.dll (LIBUSB_OPTION_USE_USBDK = 1) to:
1. Detach usb2ser.sys dynamically when VID_0E8D arrives (1ms poll loop).
2. Read CDC GET_LINE_CODING (0xA1/0x21) and poll EP 0x83 Interrupt IN before configuring.
3. Claim Interface 0 & 1 cleanly, test raw EP0 SET_LINE_CODING / SET_CONTROL_LINE_STATE,
   run read-only BROM handshake & info commands (0xFE, 0xFF, 0xFD, 0xFC, 0xD8),
   and benchmark raw Bulk IN/OUT (0x81/0x01) round-trip timing vs usb2ser.sys.
4. Optionally trigger USB_RESET_PORT (--test-reset) and measure post-reset state.
5. Release UsbDk cleanly on close and measure usb2ser.sys (COMx) re-attach latency.
"""
from __future__ import annotations

import argparse
import ctypes
import json
import os
import statistics
import struct
import time
from ctypes import c_int, c_void_p
from pathlib import Path

import serial.tools.list_ports
import usb.backend.libusb1 as l1
import usb.core
import usb.util


DEFAULT_LIBUSB_DLL = Path(
    os.environ.get(
        "MTK_LIBUSB1_DLL",
        r"D:\PortWork\tools\mtkclient-src\mtkclient\Windows\libusb-1.0.dll",
    )
)

CDC_SET_LINE_CODING = 0x20
CDC_GET_LINE_CODING = 0x21
CDC_SET_CONTROL_LINE_STATE = 0x22


def init_usbdk_backend(dll_path: Path):
    if not dll_path.exists():
        raise FileNotFoundError(f"libusb-1.0.dll not found at {dll_path}")
    backend = l1.get_backend(find_library=lambda _name: str(dll_path))
    if backend is None:
        raise RuntimeError(f"Failed to load libusb1 backend from {dll_path}")
    backend.lib.libusb_set_option.argtypes = [c_void_p, c_int]
    rc = backend.lib.libusb_set_option(backend.ctx, 1)  # LIBUSB_OPTION_USE_USBDK = 1
    if rc != 0:
        raise RuntimeError(f"libusb_set_option(USE_USBDK) returned {rc}")
    return backend


def wait_for_usb_device(backend, vid: int, pid: int, timeout_s: float) -> tuple[object | None, float]:
    t0 = time.perf_counter()
    deadline = t0 + max(0.0, timeout_s)
    while True:
        dev = usb.core.find(idVendor=vid, idProduct=pid, backend=backend)
        if dev is not None:
            return dev, round((time.perf_counter() - t0) * 1000, 3)
        if time.perf_counter() >= deadline:
            return None, round((time.perf_counter() - t0) * 1000, 3)
        time.sleep(0.002)


def _decode_line_coding(raw: bytes) -> dict:
    if len(raw) != 7:
        return {"raw_hex": raw.hex()}
    baud, stop, parity, bits = struct.unpack("<IBBB", raw)
    return {"baud": baud, "stopbits_code": stop, "parity": parity, "databits": bits, "raw_hex": raw.hex()}


def _bulk_tx(ep_out, data: bytes, timeout_ms: int = 1000) -> None:
    wrote = ep_out.write(data, timeout=timeout_ms)
    if wrote != len(data):
        raise IOError(f"Short bulk write: {wrote} != {len(data)}")


def _bulk_rx(ep_in, n: int, timeout_ms: int = 800) -> bytes:
    buf = bytearray()
    deadline = time.perf_counter() + timeout_ms / 1000.0
    while len(buf) < n:
        rem_ms = max(20, int((deadline - time.perf_counter()) * 1000))
        try:
            chunk = bytes(ep_in.read(max(n - len(buf), ep_in.wMaxPacketSize), timeout=rem_ms))
        except usb.core.USBTimeoutError:
            break
        if chunk:
            buf.extend(chunk)
        if time.perf_counter() >= deadline:
            break
    return bytes(buf[:n])


def claim_cdc_device(dev) -> tuple[object, object, object | None, dict]:
    timings: dict = {}
    t0 = time.perf_counter()
    detached = []
    for ifnum in (0, 1):
        try:
            if dev.is_kernel_driver_active(ifnum):
                dev.detach_kernel_driver(ifnum)
                detached.append(ifnum)
        except Exception as exc:
            timings[f"detach_if{ifnum}_note"] = str(exc)
    timings["detach_ms"] = round((time.perf_counter() - t0) * 1000, 3)
    timings["detached_interfaces"] = detached

    t1 = time.perf_counter()
    try:
        cfg = dev.get_active_configuration()
    except usb.core.USBError:
        dev.set_configuration()
        cfg = dev.get_active_configuration()
    for ifnum in (0, 1):
        usb.util.claim_interface(dev, ifnum)
    timings["claim_ms"] = round((time.perf_counter() - t1) * 1000, 3)

    if0 = usb.util.find_descriptor(cfg, bInterfaceNumber=0)
    if1 = usb.util.find_descriptor(cfg, bInterfaceNumber=1)
    ep_int = usb.util.find_descriptor(if0, custom_match=lambda e: usb.util.endpoint_direction(e.bEndpointAddress) == usb.util.ENDPOINT_IN)
    ep_in = usb.util.find_descriptor(if1, custom_match=lambda e: usb.util.endpoint_direction(e.bEndpointAddress) == usb.util.ENDPOINT_IN)
    ep_out = usb.util.find_descriptor(if1, custom_match=lambda e: usb.util.endpoint_direction(e.bEndpointAddress) == usb.util.ENDPOINT_OUT)
    return ep_out, ep_in, ep_int, timings


def poll_interrupt_ep(ep_int, timeout_ms: int = 25) -> dict:
    if ep_int is None:
        return {"present": False}
    try:
        data = bytes(ep_int.read(ep_int.wMaxPacketSize, timeout=timeout_ms))
        return {"present": True, "hex": data.hex(), "len": len(data)}
    except usb.core.USBTimeoutError:
        return {"present": True, "timeout_no_notification": True}
    except Exception as exc:
        return {"present": True, "error": str(exc)}


def run_brom_readonly_raw(ep_out, ep_in) -> dict:
    out: dict = {}
    seq = [(0xA0, 0x5F), (0x0A, 0xF5), (0x50, 0xAF), (0x05, 0xFA)]
    hs = "no_reply"
    for _ in range(10):
        _bulk_tx(ep_out, bytes([seq[0][0]]))
        r = _bulk_rx(ep_in, 1, 250)
        if r == bytes([seq[0][1]]):
            ok = True
            for tx, rx in seq[1:]:
                _bulk_tx(ep_out, bytes([tx]))
                if _bulk_rx(ep_in, 1, 250) != bytes([rx]):
                    ok = False
                    break
            hs = "fresh_4byte" if ok else "failed_seq"
            break
        if r == bytes([seq[0][0]]):
            _ = _bulk_rx(ep_in, 16, 40)
            hs = "already_synced_echo"
            break
    out["handshake"] = hs
    if hs not in ("fresh_4byte", "already_synced_echo"):
        return out

    # 0xFE & 0xFF
    _bulk_tx(ep_out, b"\xFE")
    out["cmd_0xFE"] = _bulk_rx(ep_in, 1, 300).hex()
    _bulk_tx(ep_out, b"\xFF")
    out["cmd_0xFF"] = _bulk_rx(ep_in, 1, 300).hex()

    # 20x 0xFD bulk latency
    lats = []
    hw_reply = b""
    for _ in range(20):
        t0 = time.perf_counter()
        _bulk_tx(ep_out, b"\xFD")
        hw_reply = _bulk_rx(ep_in, 5, 300)
        lats.append((time.perf_counter() - t0) * 1000)
    out["hw_code_0xFD_raw"] = hw_reply.hex()
    out["bulk_0xFD_x20_ms"] = {
        "min": round(min(lats), 3),
        "median": round(statistics.median(lats), 3),
        "max": round(max(lats), 3),
    }

    # 0xFC & 0xD8
    _bulk_tx(ep_out, b"\xFC")
    if _bulk_rx(ep_in, 1, 300) == b"\xFC":
        ver_raw = _bulk_rx(ep_in, 8, 300)
        out["hw_sw_ver_0xFC_raw"] = ver_raw.hex()
    _bulk_tx(ep_out, b"\xD8")
    if _bulk_rx(ep_in, 1, 300) == b"\xD8":
        cfg_raw = _bulk_rx(ep_in, 6, 300)
        out["target_config_0xD8_raw"] = cfg_raw.hex()
    return out


def wait_for_com_reattach(vid_hex: str, timeout_s: float = 5.0) -> dict:
    t0 = time.perf_counter()
    deadline = t0 + timeout_s
    while time.perf_counter() < deadline:
        for p in serial.tools.list_ports.comports():
            if vid_hex.upper() in (p.hwid or "").upper():
                return {"reattached": True, "port": p.device, "ms": round((time.perf_counter() - t0) * 1000, 2)}
        time.sleep(0.02)
    return {"reattached": False, "waited_ms": round((time.perf_counter() - t0) * 1000, 2)}


def main() -> int:
    ap = argparse.ArgumentParser(description="UsbDk dynamic raw USB driver bridge & timing audit for MT6897 BROM")
    ap.add_argument("--vid", default="0e8d", help="Hex VID (default: 0e8d)")
    ap.add_argument("--pid", default="0003", help="Hex PID (default: 0003)")
    ap.add_argument("--wait", type=int, default=45, help="Wait seconds for target USB device")
    ap.add_argument("--dll", type=Path, default=DEFAULT_LIBUSB_DLL, help="Path to libusb-1.0.dll with UsbDk support")
    ap.add_argument("--test-reset", action="store_true", help="Issue USB_RESET_PORT via UsbDk and check post-reset handshake")
    ap.add_argument("--check-reattach", action="store_true", help="Measure usb2ser.sys COM port re-attach latency after UsbDk release")
    args = ap.parse_args()

    vid, pid = int(args.vid, 16), int(args.pid, 16)
    backend = init_usbdk_backend(args.dll)
    report: dict = {"backend_dll": str(args.dll), "target": f"{vid:04x}:{pid:04x}"}

    dev, detect_ms = wait_for_usb_device(backend, vid, pid, args.wait)
    report["usb_wait_ms"] = detect_ms
    if dev is None:
        report["error"] = "device_not_found"
        print(json.dumps(report, indent=2))
        return 1

    report["bus"] = dev.bus
    report["address"] = dev.address
    report["bcdUSB"] = hex(dev.bcdUSB)

    ep_out, ep_in, ep_int, claim_timings = claim_cdc_device(dev)
    report["claim_timings"] = claim_timings

    try:
        # Read initial CDC line coding BEFORE host modifies anything
        try:
            init_lc = bytes(dev.ctrl_transfer(0xA1, CDC_GET_LINE_CODING, 0, 0, 7, timeout=300))
            report["initial_cdc_line_coding"] = _decode_line_coding(init_lc)
        except Exception as exc:
            report["initial_cdc_line_coding"] = {"error": str(exc)}

        report["ep_0x83_int_before_ctrl"] = poll_interrupt_ep(ep_int, 25)

        # Configure CDC ACM like a standard host without usb2ser.sys
        try:
            lc = struct.pack("<IBBB", 115200, 0, 0, 8)
            dev.ctrl_transfer(0x21, CDC_SET_LINE_CODING, 0, 0, lc, timeout=300)
            dev.ctrl_transfer(0x21, CDC_SET_CONTROL_LINE_STATE, 3, 0, None, timeout=300)  # DTR=1, RTS=1
            report["cdc_ctrl_after_set"] = {"set_line_coding_115200": True, "dtr_rts_3": True}
        except Exception as exc:
            report["cdc_ctrl_after_set"] = {"error": str(exc)}

        report["ep_0x83_int_after_ctrl"] = poll_interrupt_ep(ep_int, 25)
        report["brom_raw_bulk"] = run_brom_readonly_raw(ep_out, ep_in)

        if args.test_reset:
            t_rst = time.perf_counter()
            try:
                dev.reset()
                reset_note = "ok"
            except Exception as exc:
                reset_note = f"reset_exc: {exc}"
            usb.util.dispose_resources(dev)
            time.sleep(0.15)
            dev2, redet_ms = wait_for_usb_device(backend, vid, pid, 10)
            post: dict = {"reset_call": reset_note, "reset_and_redetect_ms": round((time.perf_counter() - t_rst) * 1000, 3), "redetect_wait_ms": redet_ms}
            if dev2 is not None:
                ep_out2, ep_in2, _, c2 = claim_cdc_device(dev2)
                post["post_reset_claim"] = c2
                post["post_reset_brom"] = run_brom_readonly_raw(ep_out2, ep_in2)
                usb.util.dispose_resources(dev2)
            report["usb_port_reset_test"] = post
    finally:
        try:
            usb.util.dispose_resources(dev)
        except Exception:
            pass

    if args.check_reattach:
        report["usb2ser_reattach"] = wait_for_com_reattach(f"{vid:04X}")

    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
