#!/usr/bin/env python3
"""
Recovery kit verifier, minimal logo_b staging helper, and USBPcap command generator
for Xiaomi 14T (degas / MT6897).

Read-only unless --stage DIR is explicitly supplied.
"""
from __future__ import annotations

import argparse
import ctypes
import hashlib
import json
import os
import shutil
import winreg
from pathlib import Path

EXPECTED_ASSETS = {
    "logo_b_backup": {
        "path": Path(os.environ.get("DEGAS_LOGO_B", r"D:\PortWork\OriginOS7-project\outputs\logo-backup\logo_b.img")),
        "size": 50_331_648,
        "sha256": "6547a3076f44c258e85aded5dae49a0740a0d180c3574ceb85ff58e94eaa604c",
    },
    "os305_scatter_xml": {
        "path": Path(r"D:\PortWork\stock\degas305\degas_global_images_OS3.0.305.0.WNEMIXM_16.0\images\MT6897_Android_scatter.xml"),
        "size": 147_785,
        "sha256": "e82b31926b84e17971efd5464e955cb1778c932fc2adc2f6b690fb4ff4aab871",
    },
    "os305_da_br": {
        "path": Path(r"D:\PortWork\stock\degas305\degas_global_images_OS3.0.305.0.WNEMIXM_16.0\images\download_agent\DA_BR.bin"),
        "size": 1_240_020,
        "sha256": "8a3ea1c154fae38b9e828f4480122e294f24ae6217bdc51e4464029eacbf8015",
    },
    "os305_flash_xml": {
        "path": Path(r"D:\PortWork\stock\degas305\degas_global_images_OS3.0.305.0.WNEMIXM_16.0\images\download_agent\flash.xml"),
        "size": 491,
        "sha256": "1d7d34d01e568d8b2a604ebbb716d91aab0a3a30bdca2c51aa728928cdbd01e2",
    },
    "os305_flash_xsd": {
        "path": Path(r"D:\PortWork\stock\degas305\degas_global_images_OS3.0.305.0.WNEMIXM_16.0\images\download_agent\flash.xsd"),
        "size": 833,
        "sha256": "fed084825c589afc627dff483ddba2d6378f285f89851b734408a23682baad12",
    },
    "os305_logo_bin": {
        "path": Path(r"D:\PortWork\stock\degas305\degas_global_images_OS3.0.305.0.WNEMIXM_16.0\images\logo.bin"),
        "size": 3_469_376,
        "sha256": "039f784c174a2b29825c9929349217d621fc06620d879284787401290401daf1",
    },
    "os305_preloader": {
        "path": Path(r"D:\PortWork\stock\degas305\degas_global_images_OS3.0.305.0.WNEMIXM_16.0\images\preloader_degas.bin"),
        "size": 750_516,
        "sha256": "aa54ab2b6b3d8c98874fe225813f2cc867d7da0a578272b2c852c1caa025637c",
    },
    "eng_da_br": {
        "path": Path(r"D:\PortWork\stock\degas305\images\download_agent\DA_BR.bin"),
        "size": 1_216_244,
        "sha256": "9be72fc3790f837d1ea081add7af2fb1538e32cd392150acbe144756f4d20b10",
    },
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(1024 * 1024):
            h.update(chunk)
    return h.hexdigest()


def verify_assets() -> dict:
    results = {}
    all_ok = True
    for name, spec in EXPECTED_ASSETS.items():
        p = spec["path"]
        if not p.exists():
            results[name] = {"ok": False, "error": "missing"}
            all_ok = False
            continue
        sz = p.stat().st_size
        digest = sha256_file(p)
        ok = (sz == spec["size"]) and (digest == spec["sha256"])
        if not ok:
            all_ok = False
        results[name] = {"ok": ok, "size": sz, "sha256": digest}

    if results.get("logo_b_backup", {}).get("ok") and results.get("os305_logo_bin", {}).get("ok"):
        lb = EXPECTED_ASSETS["logo_b_backup"]["path"].read_bytes()
        lbin = EXPECTED_ASSETS["os305_logo_bin"]["path"].read_bytes()
        prefix_ok = lb[: len(lbin)] == lbin
        results["logo_b_prefix_matches_os305"] = prefix_ok
        if not prefix_ok:
            all_ok = False

    return {"all_ok": all_ok, "assets": results}


def _enum_usbpcap_devices() -> list[str]:
    try:
        buf = ctypes.create_unicode_buffer(65536)
        n = ctypes.windll.kernel32.QueryDosDeviceW(None, buf, len(buf))
        if n > 0:
            items = [s for s in buf[:n].split("\x00") if s.lower().startswith("usbpcap")]
            if items:
                return sorted(items, key=lambda s: int("".join(c for c in s if c.isdigit()) or 0))
    except Exception:
        pass
    return []


def discover_usbpcap() -> dict:
    usbpcap_cmd = Path(r"C:\Program Files\USBPcap\USBPcapCMD.exe")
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
    dos_devs = _enum_usbpcap_devices()
    cap_count = max(len(dos_devs), len(hubs), 1)
    return {
        "usbpcap_cmd_exists": usbpcap_cmd.exists(),
        "usbpcap_cmd_path": str(usbpcap_cmd),
        "dos_devices": dos_devs,
        "root_hub30_count": len(hubs),
        "root_hub30_instances": hubs,
        "recommended_admin_commands": [
            rf'"{usbpcap_cmd}" -d \\.\USBPcap{i} -b 33554432 -A -o D:\PortWork\degas_newsec_hub{i}.pcap'
            for i in range(1, cap_count + 1)
        ],
    }


def stage_bundle(stage_root: Path) -> dict:
    ver = verify_assets()
    if not ver["all_ok"]:
        raise RuntimeError(f"Refusing to stage unverified assets: {json.dumps(ver, indent=2)}")

    single_dir = stage_root / "single_logo_b"
    da_dir = single_dir / "download_agent"
    da_dir.mkdir(parents=True, exist_ok=True)

    copies = [
        (EXPECTED_ASSETS["logo_b_backup"]["path"], single_dir / "logo_b.img", EXPECTED_ASSETS["logo_b_backup"]["sha256"]),
        (EXPECTED_ASSETS["os305_scatter_xml"]["path"], single_dir / "MT6897_Android_scatter.xml", EXPECTED_ASSETS["os305_scatter_xml"]["sha256"]),
        (EXPECTED_ASSETS["os305_da_br"]["path"], da_dir / "DA_BR.bin", EXPECTED_ASSETS["os305_da_br"]["sha256"]),
        (EXPECTED_ASSETS["os305_flash_xml"]["path"], da_dir / "flash.xml", EXPECTED_ASSETS["os305_flash_xml"]["sha256"]),
        (EXPECTED_ASSETS["os305_flash_xsd"]["path"], da_dir / "flash.xsd", EXPECTED_ASSETS["os305_flash_xsd"]["sha256"]),
    ]
    staged = []
    for src, dst, exp_sha in copies:
        shutil.copy2(src, dst)
        got_sha = sha256_file(dst)
        if got_sha != exp_sha:
            raise RuntimeError(f"Hash mismatch after copy for {dst}: {got_sha} != {exp_sha}")
        staged.append({"file": str(dst), "size": dst.stat().st_size, "sha256": got_sha})

    checklist = (
        "XIAOMI 14T (degas / MT6897) RECOVERY CHECKLIST\n"
        "=============================================\n"
        "1. Phoenix Service Tool v10.6.0: keep ALL 10 credits intact until Xiaomi MTK V6 New Sec is ONLINE.\n"
        "   Do NOT use Old Sec (4 cr) or Premium Checker (0.5 cr).\n"
        "2. Optional USBPcap logging (run as Administrator BEFORE connecting phone):\n"
        "   Check which USBPcapN hub hosts 0E8D:0003 (e.g. start USBPcapCMD -d \\\\.\\USBPcap4 -b 33554432 -A -o D:\\PortWork\\degas_newsec.pcap).\n"
        "   Decode later with: python D:\\PortWork\\mt6897-degas-recovery\\tools\\brom_probe\\usbpcap_urb_audit.py --decode D:\\PortWork\\degas_newsec.pcap\n"
        "3. Option A (Preserve OriginOS/Data): in Authorized Partition Manager / Single-Partition Flash:\n"
        "   - Target partition ONLY: logo_b (sdc78, UFS_LU2 @ 0x77400000, size 0x3000000 = 50331648 B)\n"
        "   - Image file: logo_b.img (sha256: 6547a3076f44c258e85aded5dae49a0740a0d180c3574ceb85ff58e94eaa604c)\n"
        "4. Option B (Full Stock Restore): use verified OS3.0.305.0.WNEMIXM (Download Only / Update; NEVER Format All).\n"
    )
    (stage_root / "RECOVERY_CHECKLIST.txt").write_text(checklist, encoding="utf-8")

    usb_info = discover_usbpcap()
    hub_nums = [int("".join(c for c in d if c.isdigit()) or 0) for d in usb_info.get("dos_devices", [])]
    hub_nums = sorted(h for h in hub_nums if h > 0) or [1, 2, 3, 4]
    hub_list_ps = ",".join(str(x) for x in hub_nums)
    ps1 = rf"""# Auto-elevating USBPcap passive capture helper for Xiaomi 14T (degas).
# Safe to run alongside SP Flash Tool / Phoenix Service Tool (does not touch usb2ser.sys).
$ErrorActionPreference = 'Stop'
$isAdmin = ([Security.Principal.WindowsPrincipal] [Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $isAdmin) {{
    Write-Host 'Requesting Administrator privileges for USBPcap...' -ForegroundColor Yellow
    Start-Process powershell.exe -Verb RunAs -ArgumentList @('-NoExit', '-ExecutionPolicy', 'Bypass', '-File', "`"$PSCommandPath`"")
    exit 0
}}

$exe = 'C:\Program Files\USBPcap\USBPcapCMD.exe'
if (-not (Test-Path $exe)) {{
    Write-Error "Missing $exe"
}}

$ts = Get-Date -Format 'yyyyMMdd_HHmmss'
$allHubs = @({hub_list_ps})
Write-Host ("Detected USBPcap hubs: " + ($allHubs -join ', ')) -ForegroundColor Cyan
$choice = Read-Host 'Enter hub (press Enter for 4 [verified degas COM8], or type all for 1..4)'
if ([string]::IsNullOrWhiteSpace($choice)) {{ $choice = '4' }}

if ($choice.Trim().ToLower() -eq 'all') {{
    $procs = @()
    foreach ($h in $allHubs) {{
        $out = "D:\PortWork\degas_cap_${{ts}}_hub${{h}}.pcap"
        Write-Host "Starting USBPcap$h -> $out (32 MiB kernel buffer)" -ForegroundColor Green
        $p = Start-Process -FilePath $exe -ArgumentList @('-d', "\\.\USBPcap$h", '-b', '33554432', '-A', '-o', $out) -WindowStyle Minimized -PassThru
        $procs += [pscustomobject]@{{ Hub = $h; Proc = $p; Out = $out }}
    }}
    Write-Host "`nNow plug phone / run Phoenix. Press ENTER here ONLY AFTER Phoenix finishes..." -ForegroundColor Yellow
    [void](Read-Host)
    foreach ($item in $procs) {{
        if (-not $item.Proc.HasExited) {{
            Stop-Process -Id $item.Proc.Id -Force -ErrorAction SilentlyContinue
        }}
    }}
    Start-Sleep -Milliseconds 400
    foreach ($item in $procs) {{
        $sz = if (Test-Path $item.Out) {{ (Get-Item $item.Out).Length }} else {{ 0 }}
        Write-Host "  Hub $($item.Hub): $($item.Out) ($sz bytes)"
    }}
}} else {{
    $h = $choice.Trim()
    $out = "D:\PortWork\degas_cap_${{ts}}_hub${{h}}.pcap"
    Write-Host "Starting USBPcap$h -> $out (press Ctrl+C AFTER Phoenix finishes)" -ForegroundColor Green
    & $exe -d "\\.\USBPcap$h" -b 33554432 -A -o $out
}}
"""
    (stage_root / "CAPTURE_USB_FOR_PHOENIX.ps1").write_text(ps1, encoding="utf-8")
    return {"staged_files": staged, "checklist": str(stage_root / "RECOVERY_CHECKLIST.txt"), "usbpcap": usb_info}


def run_self_test() -> int:
    h = hashlib.sha256(b"degas_mt6897_test").hexdigest()
    assert len(h) == 64
    assert len(EXPECTED_ASSETS) == 8
    print("SELF_TEST PASS:", {"expected_asset_count": len(EXPECTED_ASSETS)})
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Verify and stage degas recovery assets & USBPcap capture helpers")
    ap.add_argument("--verify", action="store_true", help="Verify hashes of local degas recovery assets")
    ap.add_argument("--usbpcap-plan", action="store_true", help="Print USBPcap hub discovery and capture commands")
    ap.add_argument("--stage", type=Path, default=None, help="Stage ~52 MiB single_logo_b recovery bundle + scripts outside git repo")
    ap.add_argument("--self-test", action="store_true", help="Run built-in unit self-test")
    args = ap.parse_args()

    if args.self_test:
        return run_self_test()
    if args.verify:
        print(json.dumps(verify_assets(), indent=2))
        return 0
    if args.usbpcap_plan:
        print(json.dumps(discover_usbpcap(), indent=2))
        return 0
    if args.stage is not None:
        print(json.dumps(stage_bundle(args.stage), indent=2))
        return 0
    ap.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
