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
import re
import shutil
import winreg
import xml.etree.ElementTree as ET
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


STOCK_IMAGES_DIR = Path(r"D:\PortWork\stock\degas305\degas_global_images_OS3.0.305.0.WNEMIXM_16.0\images")


def _set_child_text(node: ET.Element, tag: str, value: str) -> None:
    child = node.find(tag)
    if child is not None:
        child.text = value


def build_single_logo_b_scatter_xml(xml_text: str) -> str:
    """Return scatter XML enabling ONLY logo_b -> logo_b.img (leaving everything else INVISIBLE)."""
    root = ET.fromstring(xml_text)
    found_ufs_logo_b = False
    for storage in root.findall("storage_type"):
        st_name = storage.attrib.get("name", "")
        for p in storage.findall("partition_index"):
            pname = (p.findtext("partition_name") or "").strip()
            if pname == "logo_b":
                _set_child_text(p, "file_name", "logo_b.img")
                _set_child_text(p, "is_download", "true")
                _set_child_text(p, "operation_type", "UPDATE")
                _set_child_text(p, "is_upgradable", "true")
                if st_name == "UFS":
                    found_ufs_logo_b = True
            else:
                _set_child_text(p, "file_name", "NONE")
                _set_child_text(p, "is_download", "false")
                _set_child_text(p, "operation_type", "INVISIBLE")
                _set_child_text(p, "is_upgradable", "false")
    if not found_ufs_logo_b:
        raise RuntimeError("UFS logo_b partition_index not found in scatter XML")
    ET.indent(root, space="  ")
    return ET.tostring(root, encoding="utf-8", xml_declaration=True).decode("utf-8") + "\n"


def build_full_ab_scatter_xml(xml_text: str, images_dir: Path | None = None) -> tuple[str, list[dict]]:
    """
    Return (scatter_xml_text, ufs_enabled_entries) enabling BOTH _a and _b slots
    from OS3.0.305.0 while keeping misc disabled (file_name=NONE, is_download=false).
    """
    root = ET.fromstring(xml_text)
    ufs_enabled: list[dict] = []
    for storage in root.findall("storage_type"):
        st_name = storage.attrib.get("name", "")
        parts = storage.findall("partition_index")
        by_name = {(p.findtext("partition_name") or "").strip(): p for p in parts}
        for pname, node_a in list(by_name.items()):
            if not pname.endswith("_a") or (node_a.findtext("is_download") or "").strip().lower() != "true":
                continue
            b_name = pname[:-2] + "_b"
            node_b = by_name.get(b_name)
            if node_b is None:
                raise RuntimeError(f"Missing _b sibling in {st_name} for {pname}")
            fname = (node_a.findtext("file_name") or "").strip()
            op_type = (node_a.findtext("operation_type") or "UPDATE").strip()
            upgr = (node_a.findtext("is_upgradable") or "true").strip()
            ebn = (node_a.findtext("empty_boot_needed") or "false").strip()
            if (node_b.findtext("is_download") or "").strip().lower() != "true":
                if images_dir is not None and st_name == "UFS":
                    img_path = images_dir / fname
                    if not img_path.is_file():
                        raise RuntimeError(f"Missing image {img_path} for {b_name}")
                    part_sz = int((node_b.findtext("partition_size") or "0").strip(), 16)
                    if img_path.stat().st_size > part_sz:
                        raise RuntimeError(f"Image {fname} ({img_path.stat().st_size} B) exceeds {b_name} size (0x{part_sz:x})")
                _set_child_text(node_b, "file_name", fname)
                _set_child_text(node_b, "is_download", "true")
                _set_child_text(node_b, "operation_type", op_type)
                _set_child_text(node_b, "is_upgradable", upgr)
                _set_child_text(node_b, "empty_boot_needed", ebn)
        if st_name == "UFS":
            for p in parts:
                if (p.findtext("is_download") or "").strip().lower() == "true":
                    ufs_enabled.append({
                        "partition_name": (p.findtext("partition_name") or "").strip(),
                        "file_name": (p.findtext("file_name") or "").strip(),
                        "operation_type": (p.findtext("operation_type") or "").strip(),
                    })
    ET.indent(root, space="  ")
    return ET.tostring(root, encoding="utf-8", xml_declaration=True).decode("utf-8") + "\n", ufs_enabled


def build_full_ab_scatter_txt(txt_text: str) -> str:
    """Enable all matching _b siblings in legacy TXT scatter symmetrically with _a."""
    blocks = re.split(r"(?m)(?=^  - partition_index:)", txt_text)
    a_info: dict[str, tuple[str, str, str, str]] = {}
    for blk in blocks:
        m_name = re.search(r"^\s*partition_name:\s*(\S+)", blk, re.M)
        m_dl = re.search(r"^\s*is_download:\s*(\S+)", blk, re.M)
        m_fn = re.search(r"^\s*file_name:\s*(\S+)", blk, re.M)
        m_op = re.search(r"^\s*operation_type:\s*(\S+)", blk, re.M)
        m_up = re.search(r"^\s*is_upgradable:\s*(\S+)", blk, re.M)
        m_eb = re.search(r"^\s*empty_boot_needed:\s*(\S+)", blk, re.M)
        if m_name and m_dl and m_dl.group(1) == "true" and m_name.group(1).endswith("_a"):
            a_info[m_name.group(1)[:-2]] = (
                m_fn.group(1) if m_fn else "NONE",
                m_op.group(1) if m_op else "UPDATE",
                m_up.group(1) if m_up else "true",
                m_eb.group(1) if m_eb else "false",
            )
    out = []
    for blk in blocks:
        m_name = re.search(r"^\s*partition_name:\s*(\S+)", blk, re.M)
        m_dl = re.search(r"^\s*is_download:\s*(\S+)", blk, re.M)
        if m_name and m_dl and m_dl.group(1) == "false" and m_name.group(1).endswith("_b"):
            stem = m_name.group(1)[:-2]
            if stem in a_info:
                fn, op, up, eb = a_info[stem]
                blk = re.sub(r"(^\s*file_name:\s*)\S+", rf"\g<1>{fn}", blk, count=1, flags=re.M)
                blk = re.sub(r"(^\s*is_download:\s*)\S+", r"\g<1>true", blk, count=1, flags=re.M)
                blk = re.sub(r"(^\s*operation_type:\s*)\S+", rf"\g<1>{op}", blk, count=1, flags=re.M)
                blk = re.sub(r"(^\s*is_upgradable:\s*)\S+", rf"\g<1>{up}", blk, count=1, flags=re.M)
                blk = re.sub(r"(^\s*empty_boot_needed:\s*)\S+", rf"\g<1>{eb}", blk, count=1, flags=re.M)
        out.append(blk)
    return "".join(out)


def build_full_ab_metadata(stock_images_dir: Path, ufs_enabled: list[dict]) -> tuple[str, str]:
    """Build updated scatter_checksum.xml and crclist.txt covering all enabled _a and _b partitions."""
    sc_root = ET.fromstring((stock_images_dir / "scatter_checksum.xml").read_text(encoding="utf-8"))
    by_file_chk: dict[str, tuple[str, str]] = {}
    for fnode in sc_root.findall("./images/file"):
        fname = fnode.attrib.get("name", "")
        if fname and fname not in by_file_chk:
            by_file_chk[fname] = (fnode.attrib.get("chk_method", "ADD"), fnode.attrib.get("checksum", "0x0"))
    imgs_el = sc_root.find("images")
    assert imgs_el is not None
    imgs_el.clear()
    for row in ufs_enabled:
        fn = row["file_name"]
        if fn not in by_file_chk:
            raise RuntimeError(f"Missing checksum entry for {fn} in scatter_checksum.xml")
        chk_method, chk_val = by_file_chk[fn]
        ET.SubElement(imgs_el, "file", {"name": fn, "chk_method": chk_method, "checksum": chk_val})
    ET.indent(sc_root, space="\t")
    new_sc = '<?xml version="1.0" encoding="UTF-8" ?>\n' + ET.tostring(sc_root, encoding="unicode")

    crc_lines = [ln.strip() for ln in (stock_images_dir / "crclist.txt").read_text(encoding="utf-8").splitlines() if ln.strip()]
    seen_parts = {ln.split()[0] for ln in crc_lines[1:] if " " in ln}
    extra_b = []
    for ln in crc_lines[1:]:
        parts = ln.split()
        if len(parts) == 2 and parts[0].endswith("_a"):
            b_name = parts[0][:-2] + "_b"
            if b_name not in seen_parts:
                extra_b.append(f"{b_name} {parts[1]}")
                seen_parts.add(b_name)
    new_crc = "\n".join(crc_lines + extra_b) + "\n"
    return new_sc, new_crc


def _link_or_copy(src: Path, dst: Path) -> str:
    if dst.exists() or dst.is_symlink():
        dst.unlink()
    try:
        os.link(src, dst)
        return "hardlink"
    except OSError:
        shutil.copy2(src, dst)
        return "copy"


def stage_bundle(stage_root: Path) -> dict:
    ver = verify_assets()
    if not ver["all_ok"]:
        raise RuntimeError(f"Refusing to stage unverified assets: {json.dumps(ver, indent=2)}")

    single_dir = stage_root / "single_logo_b"
    da_dir = single_dir / "download_agent"
    da_dir.mkdir(parents=True, exist_ok=True)

    copies = [
        (EXPECTED_ASSETS["logo_b_backup"]["path"], single_dir / "logo_b.img", EXPECTED_ASSETS["logo_b_backup"]["sha256"]),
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

    stock_scatter_text = EXPECTED_ASSETS["os305_scatter_xml"]["path"].read_text(encoding="utf-8")
    single_scatter_dst = single_dir / "MT6897_Android_scatter.xml"
    single_scatter_dst.write_text(build_single_logo_b_scatter_xml(stock_scatter_text), encoding="utf-8")
    staged.append({"file": str(single_scatter_dst), "size": single_scatter_dst.stat().st_size, "sha256": sha256_file(single_scatter_dst)})

    # Stage full_ab_os305/images via NTFS hardlinks (0 extra bytes for ~10.8 GiB stock ROM)
    ab_dir = stage_root / "full_ab_os305" / "images"
    ab_da_dir = ab_dir / "download_agent"
    ab_da_dir.mkdir(parents=True, exist_ok=True)
    generated_names = {
        "MT6897_Android_scatter.xml",
        "MT6897_Android_scatter.txt",
        "scatter_full_ab.txt",
        "scatter_checksum.xml",
        "crclist.txt",
    }
    link_counts = {"hardlink": 0, "copy": 0}
    for src in sorted(STOCK_IMAGES_DIR.iterdir()):
        if src.is_file() and src.name not in generated_names:
            kind = _link_or_copy(src, ab_dir / src.name)
            link_counts[kind] += 1
    for src in sorted((STOCK_IMAGES_DIR / "download_agent").iterdir()):
        if src.is_file():
            kind = _link_or_copy(src, ab_da_dir / src.name)
            link_counts[kind] += 1

    ab_xml_text, ufs_enabled = build_full_ab_scatter_xml(stock_scatter_text, STOCK_IMAGES_DIR)
    (ab_dir / "MT6897_Android_scatter.xml").write_text(ab_xml_text, encoding="utf-8")
    (ab_dir / "MT6897_Android_scatter.txt").write_text(
        build_full_ab_scatter_txt((STOCK_IMAGES_DIR / "MT6897_Android_scatter.txt").read_text(encoding="utf-8")),
        encoding="utf-8",
    )
    new_sc, new_crc = build_full_ab_metadata(STOCK_IMAGES_DIR, ufs_enabled)
    (ab_dir / "scatter_checksum.xml").write_text(new_sc, encoding="utf-8")
    (ab_dir / "crclist.txt").write_text(new_crc, encoding="utf-8")

    checklist = (
        "XIAOMI 14T (degas / MT6897) RECOVERY CHECKLIST\n"
        "=============================================\n"
        "1. Phoenix Service Tool v10.6.0: keep ALL 10 credits intact until Xiaomi MTK V6 New Sec is ONLINE.\n"
        "   Do NOT use Old Sec (4 cr) or Premium Checker (0.5 cr).\n"
        "   Verify Model = Xiaomi 14T (degas) BEFORE clicking FLASH.\n"
        "2. Optional USBPcap logging (run CAPTURE_USB_FOR_PHOENIX.ps1 as Administrator BEFORE connecting phone):\n"
        "   Press Enter for USBPcap4 (verified COM8 degas root hub); press Ctrl+C AFTER Phoenix finishes.\n"
        "   Decode later with: python D:\\PortWork\\mt6897-degas-recovery\\tools\\brom_probe\\usbpcap_urb_audit.py --decode D:\\PortWork\\degas_cap_...pcap\n"
        "3. Option A (Minimal logo_b only, keep OriginOS/userdata): Partition Manager -> Load or Flash (Download Only) from:\n"
        f"   {single_dir}\n"
        "   Target partition ONLY: logo_b (UFS_LU2 @ 0x77400000) <- logo_b.img\n"
        "4. Option B (RECOMMENDED Full Stock Restock BOTH SLOTS _a + _b, stock preloader, no misc): Flash (Download Only / Firmware Upgrade) from:\n"
        f"   {ab_dir}\n"
        f"   Enabled partitions ({len(ufs_enabled)}): preloader_a/b + all 28 _a and 28 _b pairs + efuse + super + countrycode_a/b + rescue + userdata.\n"
        "   NEVER choose Format All + Download.\n"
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
    return {
        "staged_files": staged,
        "full_ab_os305": {
            "images_dir": str(ab_dir),
            "enabled_ufs_partitions": len(ufs_enabled),
            "link_counts": link_counts,
        },
        "checklist": str(stage_root / "RECOVERY_CHECKLIST.txt"),
        "usbpcap": usb_info,
    }


def run_self_test() -> int:
    h = hashlib.sha256(b"degas_mt6897_test").hexdigest()
    assert len(h) == 64
    assert len(EXPECTED_ASSETS) == 8
    sample_xml = """<?xml version="1.0" encoding="utf-8"?>
<root>
  <storage_type name="UFS">
    <partition_index name="SYS3">
      <partition_name>misc</partition_name>
      <file_name>NONE</file_name>
      <is_download>false</is_download>
      <partition_size>0x400000</partition_size>
      <operation_type>INVISIBLE</operation_type>
      <is_upgradable>false</is_upgradable>
      <empty_boot_needed>false</empty_boot_needed>
    </partition_index>
    <partition_index name="SYS49">
      <partition_name>logo_a</partition_name>
      <file_name>logo.bin</file_name>
      <is_download>true</is_download>
      <partition_size>0x3700000</partition_size>
      <operation_type>UPDATE</operation_type>
      <is_upgradable>true</is_upgradable>
      <empty_boot_needed>true</empty_boot_needed>
    </partition_index>
    <partition_index name="SYS80">
      <partition_name>logo_b</partition_name>
      <file_name>NONE</file_name>
      <is_download>false</is_download>
      <partition_size>0x3000000</partition_size>
      <operation_type>INVISIBLE</operation_type>
      <is_upgradable>false</is_upgradable>
      <empty_boot_needed>true</empty_boot_needed>
    </partition_index>
  </storage_type>
</root>
"""
    s_xml = build_single_logo_b_scatter_xml(sample_xml)
    s_root = ET.fromstring(s_xml)
    s_dl = [p.findtext("partition_name") for p in s_root.findall(".//partition_index") if p.findtext("is_download") == "true"]
    assert s_dl == ["logo_b"], f"Expected only logo_b, got {s_dl}"

    ab_xml, enabled = build_full_ab_scatter_xml(sample_xml, None)
    ab_root = ET.fromstring(ab_xml)
    by_n = {p.findtext("partition_name"): p for p in ab_root.findall(".//partition_index")}
    assert by_n["logo_a"].findtext("is_download") == "true"
    assert by_n["logo_b"].findtext("is_download") == "true"
    assert by_n["logo_b"].findtext("file_name") == "logo.bin"
    assert by_n["logo_b"].findtext("operation_type") == "UPDATE"
    assert by_n["misc"].findtext("is_download") == "false"
    assert len(enabled) == 2

    sample_txt = (
        "  - partition_index: SYS49\n    partition_name: logo_a\n    file_name: logo.bin\n    is_download: true\n    operation_type: UPDATE\n    is_upgradable: true\n    empty_boot_needed: true\n"
        "  - partition_index: SYS80\n    partition_name: logo_b\n    file_name: NONE\n    is_download: false\n    operation_type: INVISIBLE\n    is_upgradable: false\n    empty_boot_needed: true\n"
    )
    ab_txt = build_full_ab_scatter_txt(sample_txt)
    assert ab_txt.count("file_name: logo.bin") == 2
    assert ab_txt.count("is_download: true") == 2

    print("SELF_TEST PASS:", {"expected_asset_count": len(EXPECTED_ASSETS), "single_dl": s_dl, "ab_enabled": len(enabled)})
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Verify and stage degas recovery assets & USBPcap capture helpers")
    ap.add_argument("--verify", action="store_true", help="Verify hashes of local degas recovery assets")
    ap.add_argument("--usbpcap-plan", action="store_true", help="Print USBPcap hub discovery and capture commands")
    ap.add_argument("--stage", type=Path, default=None, help="Stage single_logo_b + hardlinked full_ab_os305 recovery bundles + scripts outside git repo")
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
