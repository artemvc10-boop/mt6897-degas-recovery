#!/usr/bin/env python3
"""
High-frequency Windows USB / COM port watcher for Xiaomi 14T (degas / MT6897).
Detects transient MediaTek BROM (0E8D:0003), Preloader (0E8D:2000), DA (0E8D:2001),
and Android Fastboot (18D1:D00D) enumerations using fast COM + Windows registry/SetupAPI polling.

Read-only enumeration watcher: sends zero bytes to any device.
"""
from __future__ import annotations

import argparse
import ctypes
import time
import winreg
from datetime import datetime
import serial.tools.list_ports


TARGET_VIDS = ("VID_0E8D", "VID_18D1")
LABELS = {
    "PID_0003": "MediaTek BootROM (BROM)",
    "PID_2000": "MediaTek PreLoader VCOM",
    "PID_2001": "MediaTek DA VCOM",
    "PID_D00D": "Android Fastboot",
    ":0003": "MediaTek BootROM (BROM)",
    ":2000": "MediaTek PreLoader VCOM",
    ":2001": "MediaTek DA VCOM",
    ":D00D": "Android Fastboot",
}

DIGCF_PRESENT = 0x02
DIGCF_ALLCLASSES = 0x04
SPDRP_DEVICEDESC = 0x00000000
SPDRP_FRIENDLYNAME = 0x0000000C
SPDRP_HARDWAREID = 0x00000001


def _ts() -> str:
    return datetime.now().strftime("%H:%M:%S.%f")[:-3]


def _classify(id_str: str) -> str:
    up = id_str.upper()
    for pid, label in LABELS.items():
        if pid in up:
            return label
    return "Other USB/Port"


def snapshot_comports() -> dict[str, tuple[str, str]]:
    out = {}
    for p in serial.tools.list_ports.comports():
        hwid = p.hwid or ""
        if any(v in hwid.upper() for v in TARGET_VIDS) or "MEDIATEK" in (p.description or "").upper():
            out[f"COM:{p.device}"] = (p.description or "", hwid)
    return out


def _setupapi():
    sa = ctypes.windll.setupapi
    sa.SetupDiGetClassDevsW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_void_p, ctypes.c_uint32]
    sa.SetupDiGetClassDevsW.restype = ctypes.c_void_p
    sa.SetupDiEnumDeviceInfo.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_void_p]
    sa.SetupDiEnumDeviceInfo.restype = ctypes.c_bool
    sa.SetupDiGetDeviceInstanceIdW.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_uint32, ctypes.c_void_p]
    sa.SetupDiGetDeviceInstanceIdW.restype = ctypes.c_bool
    sa.SetupDiGetDeviceRegistryPropertyW.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint32, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint32, ctypes.c_void_p]
    sa.SetupDiGetDeviceRegistryPropertyW.restype = ctypes.c_bool
    sa.SetupDiDestroyDeviceInfoList.argtypes = [ctypes.c_void_p]
    sa.SetupDiDestroyDeviceInfoList.restype = ctypes.c_bool
    return sa


def snapshot_pnp_setupapi() -> dict[str, str]:
    """Enumerate present USB devices via Windows SetupAPI without spawning PowerShell."""
    setupapi = _setupapi()
    hdev = setupapi.SetupDiGetClassDevsW(None, "USB", None, DIGCF_PRESENT | DIGCF_ALLCLASSES)
    if hdev == ctypes.c_void_p(-1).value or not hdev:
        return {}
    found: dict[str, str] = {}
    try:
        class SP_DEVINFO_DATA(ctypes.Structure):
            _fields_ = [
                ("cbSize", ctypes.c_uint32),
                ("ClassGuid", ctypes.c_byte * 16),
                ("DevInst", ctypes.c_uint32),
                ("Reserved", ctypes.c_void_p),
            ]

        devinfo = SP_DEVINFO_DATA()
        devinfo.cbSize = ctypes.sizeof(SP_DEVINFO_DATA)
        idx = 0
        buf = ctypes.create_unicode_buffer(512)
        while setupapi.SetupDiEnumDeviceInfo(hdev, idx, ctypes.byref(devinfo)):
            idx += 1
            req = ctypes.c_uint32(0)
            if not setupapi.SetupDiGetDeviceInstanceIdW(hdev, ctypes.byref(devinfo), buf, 512, ctypes.byref(req)):
                continue
            inst = buf.value
            if not any(v in inst.upper() for v in TARGET_VIDS):
                continue
            desc = ctypes.create_unicode_buffer(512)
            name = inst
            if setupapi.SetupDiGetDeviceRegistryPropertyW(hdev, ctypes.byref(devinfo), SPDRP_FRIENDLYNAME, None, ctypes.byref(desc), ctypes.sizeof(desc), None):
                name = desc.value
            elif setupapi.SetupDiGetDeviceRegistryPropertyW(hdev, ctypes.byref(devinfo), SPDRP_DEVICEDESC, None, ctypes.byref(desc), ctypes.sizeof(desc), None):
                name = desc.value
            found[inst] = name
    finally:
        setupapi.SetupDiDestroyDeviceInfoList(hdev)
    return found


def inspect_usb_instance_details(inst: str) -> dict[str, str]:
    """Read driver, port, location, UpperFilters, and parent Hub for a USB PnP instance."""
    info: dict[str, str] = {}
    base_key = rf"SYSTEM\CurrentControlSet\Enum\{inst}"
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, base_key) as k:
            for val in ("FriendlyName", "LocationInformation", "Mfg", "Service", "UpperFilters"):
                try:
                    raw, _ = winreg.QueryValueEx(k, val)
                    info[val] = ",".join(raw) if isinstance(raw, list) else str(raw)
                except OSError:
                    pass
    except OSError:
        pass
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, base_key + r"\Device Parameters") as dk:
            raw, _ = winreg.QueryValueEx(dk, "PortName")
            info["PortName"] = str(raw)
    except OSError:
        pass
    try:
        cfg = ctypes.windll.cfgmgr32
        devinst = ctypes.c_uint32(0)
        parent = ctypes.c_uint32(0)
        if cfg.CM_Locate_DevNodeW(ctypes.byref(devinst), inst, 0) == 0:
            if cfg.CM_Get_Parent(ctypes.byref(parent), devinst, 0) == 0:
                pbuf = ctypes.create_unicode_buffer(512)
                if cfg.CM_Get_Device_IDW(parent, pbuf, 512, 0) == 0:
                    info["ParentHub"] = pbuf.value
                    gparent = ctypes.c_uint32(0)
                    if cfg.CM_Get_Parent(ctypes.byref(gparent), parent, 0) == 0:
                        gbuf = ctypes.create_unicode_buffer(512)
                        if cfg.CM_Get_Device_IDW(gparent, gbuf, 512, 0) == 0:
                            info["ParentController"] = gbuf.value
    except Exception:
        pass
    return info


def list_historical_mtk_ports() -> list[str]:
    entries = []
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Enum\USB") as root:
            i = 0
            while True:
                try:
                    sub = winreg.EnumKey(root, i)
                    i += 1
                except OSError:
                    break
                if any(v in sub.upper() for v in TARGET_VIDS):
                    entries.append(f"{sub} ({_classify(sub)})")
    except OSError:
        pass
    return sorted(entries)


def main() -> int:
    ap = argparse.ArgumentParser(description="High-frequency USB arrival watcher for MT6897 degas")
    ap.add_argument("--seconds", type=int, default=45, help="Watch duration in seconds (default: 45)")
    ap.add_argument("--interval-ms", type=int, default=40, help="Polling interval in ms (default: 40)")
    ap.add_argument("--settle-after-arrive", type=int, default=0, help="Stop N seconds after first new arrival (0 = disabled)")
    ap.add_argument("--history", action="store_true", help="Print historical VID_0E8D / VID_18D1 registry keys and exit")
    args = ap.parse_args()

    if args.history:
        for h in list_historical_mtk_ports():
            print("HIST:", h)
        return 0

    print(f"[{_ts()}] Watching USB\\VID_0E8D & USB\\VID_18D1 for {args.seconds}s (step={args.interval_ms}ms)...")
    print("  Test order: (1) normal plug NO buttons -> (2) Vol- only -> (3) Vol+ only -> (4) Vol+ + Vol-")
    prev_usb = snapshot_pnp_setupapi()
    prev_com = snapshot_comports()

    for inst, name in sorted(prev_usb.items()):
        print(f"[{_ts()}] INITIAL  USB  [{_classify(inst)}] {name} | {inst}")
    for key, (desc, hwid) in sorted(prev_com.items()):
        print(f"[{_ts()}] INITIAL  {key} [{_classify(hwid)}] {desc} | {hwid}")

    deadline = time.time() + max(1, args.seconds)
    interval_s = max(0.01, args.interval_ms / 1000.0)
    settle_deadline: float | None = None
    try:
        while time.time() < deadline:
            if settle_deadline is not None and time.time() >= settle_deadline:
                print(f"[{_ts()}] Settle window elapsed after arrival; stopping cleanly.")
                break
            cur_usb = snapshot_pnp_setupapi()
            cur_com = snapshot_comports()

            for inst in sorted(set(cur_usb) - set(prev_usb)):
                print(f"[{_ts()}] ARRIVE   USB  [{_classify(inst)}] {cur_usb[inst]} | {inst}")
                det = inspect_usb_instance_details(inst)
                if det:
                    print(f"[{_ts()}] DETAILS  {det}")
                if args.settle_after_arrive > 0 and settle_deadline is None:
                    settle_deadline = time.time() + args.settle_after_arrive
            for inst in sorted(set(prev_usb) - set(cur_usb)):
                print(f"[{_ts()}] REMOVE   USB  [{_classify(inst)}] {prev_usb[inst]} | {inst}")

            for k in sorted(set(cur_com) - set(prev_com)):
                desc, hwid = cur_com[k]
                print(f"[{_ts()}] ARRIVE   {k} [{_classify(hwid)}] {desc} | {hwid}")
                if args.settle_after_arrive > 0 and settle_deadline is None:
                    settle_deadline = time.time() + args.settle_after_arrive
            for k in sorted(set(prev_com) - set(cur_com)):
                desc, hwid = prev_com[k]
                print(f"[{_ts()}] REMOVE   {k} [{_classify(hwid)}] {desc} | {hwid}")

            prev_usb, prev_com = cur_usb, cur_com
            time.sleep(interval_s)
    except KeyboardInterrupt:
        print(f"\n[{_ts()}] Stopped by user.")

    print(f"[{_ts()}] Watch finished.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
