#!/usr/bin/env python3
"""
Offline diagnostic and verification suite for:
1) D:\\PortWork\\stock ENG ROM (degas FACTORY-DEGAS-0801) vs Retail HyperOS 3 (OS3.0.305.0)
2) RSA-PSS SHA-256 verification of DA_BR.bin regions against .auth public keys
3) SP_Flash_Tool_V6 host_0.log trace + flash.dll / account_auth.exe binary checks
4) Archive integrity checks on degas_eng_parts and degas_eea_global*.tgz

Read-only verification; makes no network requests and requires no live device.
"""
from __future__ import annotations

import hashlib
import math
import os
import struct
import tarfile
from pathlib import Path


STOCK_ROOT = Path(os.environ.get("DEGAS_STOCK_ROOT", r"D:\PortWork\stock\degas305"))
SPFT_DIR = Path(os.environ.get("SPFT_V6_ROOT", r"D:\MiFlashPro\SP_Flash_Tool_V6"))
CF_AUTH_DIR = Path.home() / "CF-Tools" / "bin" / "DA" / "Auth"

ENG_DA = STOCK_ROOT / "images" / "download_agent" / "DA_BR.bin"
STOCK_DA = STOCK_ROOT / "degas_global_images_OS3.0.305.0.WNEMIXM_16.0" / "images" / "download_agent" / "DA_BR.bin"
ENG_PL = STOCK_ROOT / "images" / "preloader_degas.bin"
STOCK_PL = STOCK_ROOT / "degas_global_images_OS3.0.305.0.WNEMIXM_16.0" / "images" / "preloader_degas.bin"
ENG_XML = STOCK_ROOT / "images" / "download_agent" / "flash.xml"
STOCK_XML = STOCK_ROOT / "degas_global_images_OS3.0.305.0.WNEMIXM_16.0" / "images" / "download_agent" / "flash.xml"
TGZ_PATH = STOCK_ROOT.parent / "degas_eea_global_images_OS1.0.12.0.UNEEUXM_20241115.0000.00_14.0_eea_1ac4b87319.tgz"
ENG_PARTS_DIR = STOCK_ROOT.parent / "degas_eng" / "degas_eng_parts"
HOST_LOG = Path(r"C:\ProgramData\SP_FT_V6_Logs\SP_FT_V6_Dump_11-30-2026-14-41-15\20261130T144115\host_0.log")

AUTH_PATHS = {
    "spft6_auth_sv5": SPFT_DIR / "auth_sv5.auth",
    "cf_auth_sv5": CF_AUTH_DIR / "auth_sv5.auth",
    "cf_old_auth_sv5": CF_AUTH_DIR / "old_auth_sv5.auth",
    "cf_new_auth_sv5": CF_AUTH_DIR / "new_auth_sv5.auth",
}


def xor16_le(data: bytes) -> int:
    acc = 0
    for i in range(0, len(data) - 1, 2):
        acc ^= data[i] | (data[i + 1] << 8)
    if len(data) & 1:
        acc ^= data[-1]
    return acc & 0xFFFF


def mgf1_sha256(seed: bytes, mask_len: int) -> bytes:
    out = bytearray()
    for c in range(math.ceil(mask_len / 32)):
        out.extend(hashlib.sha256(seed + struct.pack(">I", c)).digest())
    return bytes(out[:mask_len])


def verify_pss_sha256(msg: bytes, sig: bytes, n_int: int, e_int: int = 65537) -> bool:
    em = pow(int.from_bytes(sig, "big"), e_int, n_int).to_bytes(256, "big")
    if em[-1] != 0xBC:
        return False
    masked_db = em[:223]
    h = em[223:255]
    if masked_db[0] & 0x80:
        return False
    db_mask = mgf1_sha256(h, len(masked_db))
    db = bytes(a ^ b for a, b in zip(masked_db, db_mask))
    db = bytes([db[0] & 0x7F]) + db[1:]
    try:
        idx = db.index(b"\x01")
    except ValueError:
        return False
    if any(b != 0 for b in db[:idx]):
        return False
    salt = db[idx + 1 :]
    m_hash = hashlib.sha256(msg).digest()
    return h == hashlib.sha256(b"\x00" * 8 + m_hash + salt).digest()


def parse_da_regions(path: Path) -> tuple[str, list[dict]]:
    b = path.read_bytes()
    tag = b[0x20:0x40].split(b"\x00", 1)[0].decode("ascii", "replace")
    cnt = struct.unpack_from("<I", b, 0x68)[0]
    regions = []
    for i in range(cnt):
        base = 0x6C + i * 0xDC
        _magic, hw, sub, hwv, _swv, _r1, _pg, _r3, entry_idx, reg_cnt = struct.unpack_from("<HHHHHHHHHH", b, base)
        for r in range(reg_cnt):
            off, ln, load, m_off, sig = struct.unpack_from("<IIIII", b, base + 20 + r * 20)
            regions.append({
                "entry": i,
                "reg": r,
                "hw": hw,
                "sub": sub,
                "hwv": hwv,
                "entry_idx": entry_idx,
                "off": off,
                "len": ln,
                "load": load,
                "m_off": m_off,
                "sig": sig,
                "msg": b[off : off + ln - sig],
                "sig_bytes": b[m_off : m_off + sig],
            })
    return tag, regions


def check_da_and_auth() -> int:
    print("[1/4] Checking .auth files and DA_BR.bin RSA-PSS signatures...")
    keys = []
    for name, path in AUTH_PATHS.items():
        b = path.read_bytes()
        chk = xor16_le(b)
        print(f"  {name:16s}: size={len(b)} xor16={chk:#06x} sha256={hashlib.sha256(b).hexdigest()[:16]}")
        for off in (0x2B8, 0x4C4, 0x6D0):
            keys.append((name, off, int.from_bytes(b[off : off + 256], "big")))

    spft_xor = xor16_le(AUTH_PATHS["spft6_auth_sv5"].read_bytes())
    assert spft_xor == 0x30DA, f"Expected spft6 auth_sv5 xor16 == 0x30DA, got {spft_xor:#x}"

    for label, dp, expected_signer in [
        ("ENG_DA", ENG_DA, ("spft6_auth_sv5", 0x6D0)),
        ("STOCK_DA", STOCK_DA, ("cf_new_auth_sv5", 0x6D0)),
    ]:
        tag, regs = parse_da_regions(dp)
        print(f"  {label}: tag={tag!r} total_regions={len(regs)}")
        for r_idx in (0, 2):
            reg = regs[r_idx]
            matched = [(n, off) for n, off, n_int in keys if verify_pss_sha256(reg["msg"], reg["sig_bytes"], n_int)]
            print(f"    reg[{r_idx}] load={reg['load']:#x} -> verified_by={[(n, hex(o)) for n, o in matched]}")
            assert expected_signer in matched, f"{label} reg[{r_idx}] missing expected signer {expected_signer}"

    eng_da_bytes = ENG_DA.read_bytes()
    stk_da_bytes = STOCK_DA.read_bytes()
    eng_xml_txt = ENG_XML.read_text(errors="replace")
    stk_xml_txt = STOCK_XML.read_text(errors="replace")
    assert "sla_ex_cmd" not in eng_xml_txt and "sla_ex_cmd" in stk_xml_txt
    assert b"SECURITY-SET-FLASH-POLICY" not in eng_da_bytes and b"SECURITY-SET-FLASH-POLICY" in stk_da_bytes
    assert b"usbdl_vfy_da:disabled" in ENG_PL.read_bytes()
    assert b"usbdl_vfy_da:disabled" not in STOCK_PL.read_bytes()
    print("  PASS: ENG DA lacks Stage-2 DA SLA and is signed by spft6_auth_sv5@0x6d0; STOCK DA has Stage-2 DA SLA and is signed by cf_new_auth_sv5@0x6d0.")
    return 0


def check_spft_and_host_log() -> int:
    print("[2/4] Checking SPFT V6 binaries and host_0.log trace...")
    log_txt = HOST_LOG.read_bytes().decode("utf-8", errors="replace")
    assert "Tx->: 0x000008D0" in log_txt
    assert "<-Rx: 0x00000002 Hex[30 DA ]" in log_txt
    assert "<-Rx: 0x00000004 Hex[00 00 00 E7 ]" in log_txt
    assert "Tx->: 0x00000004 Hex[00 00 00 04 ]" in log_txt
    assert "BROM_SCMD_SLA error. code 0x701E" in log_txt

    flash_bytes = (SPFT_DIR / "flash.dll").read_bytes()
    pattern = bytes.fromhex("FFD085C07411B804000000C745B824470E10")
    off = flash_bytes.find(pattern)
    assert off != -1, "Expected SLA fallback pattern in flash.dll not found"
    assert b"\x00SLA\x00" in flash_bytes[0xE3320:0xE3330]

    acc_bytes = (SPFT_DIR / "mi" / "account_auth.exe").read_bytes()
    for ep in [b"https://ru-unlock.update.intl.miui.com", b"userStatus", b"ahaFlash", b"certifiedUser"]:
        assert ep in acc_bytes, f"Missing expected marker {ep!r} in account_auth.exe"

    sla0 = (SPFT_DIR / "SLA_Challenge-0.dll").read_bytes()
    assert len(sla0) == 24576
    print(f"  PASS: flash.dll SLA fallback pattern verified at raw offset {off:#x}; host_0.log 0xE2 (0x30DA/0x0000) and 0xE3 (0x00000004 -> 0x701E) verified.")
    return 0


def check_archives() -> int:
    print("[3/4] Checking degas_eng_parts and OS1.0.12.0 EEA .tgz archives...")
    parts = sorted(ENG_PARTS_DIR.glob("*.part"))
    has_eocd = bool(parts) and (b"PK\x05\x06" in parts[-1].read_bytes())
    print(f"  degas_eng_parts count={len(parts)}, last={parts[-1].name if parts else None}, EOCD_present={has_eocd}")
    assert len(parts) == 54 and not has_eocd

    tgz_err = None
    try:
        with tarfile.open(TGZ_PATH, "r:gz") as tf:
            for _ in tf:
                pass
    except Exception as exc:
        tgz_err = f"{type(exc).__name__}: {exc}"
    print(f"  EEA .tgz integrity result: {tgz_err}")
    assert tgz_err is not None and "-3" in tgz_err
    print("  PASS: Archive checks confirmed expected incomplete/corrupt states.")
    return 0


def check_live_com8_script() -> int:
    print("[4/4] Syntax/parser self-check on test_com8_eng_da.py...")
    import test_com8_eng_da as live_mod

    da_eng = live_mod.parse_da_stage1(ENG_DA)
    da_stk = live_mod.parse_da_stage1(STOCK_DA)
    assert da_eng["load_addr"] == 0x2000000 and da_eng["sig_len"] == 0x100
    assert da_stk["load_addr"] == 0x2000000 and da_stk["sig_len"] == 0x100
    assert live_mod.xor16(AUTH_PATHS["spft6_auth_sv5"].read_bytes()) == 0x30DA
    print(f"  PASS: test_com8_eng_da.parse_da_stage1 ENG={da_eng['tag']} ({da_eng['length']} B), STOCK={da_stk['tag']} ({da_stk['length']} B).")
    return 0


def main() -> int:
    rc = 0
    for fn in (check_da_and_auth, check_spft_and_host_log, check_archives, check_live_com8_script):
        rc |= fn()
    print("\nALL OFFLINE VERIFICATION TESTS PASSED.")
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
