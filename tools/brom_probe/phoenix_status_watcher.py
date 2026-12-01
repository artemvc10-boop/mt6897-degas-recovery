#!/usr/bin/env python3
"""
Phoenix Service Tool Server Watcher & Interactive Telegram Bot.

Monitors both:
  1) Desktop "Phoenix Service Tool" window via Windows UIAutomation + Win32 PrintWindow + WinRT OCR
     (catches "Xiaomi MTK V6 New Sec" status that is omitted from the public website widget).
  2) Public https://phoenixservicetool.com/ Server Status cards (web mode).

Provides full remote control and auto-updating status messages via Telegram Bot API
with strict chat_id allowlisting, local pairing support, and offline --self-test verification.
"""
from __future__ import annotations

import argparse
import ctypes
import ctypes.wintypes as wt
import datetime as dt
import io
import json
import logging
import os
import re
import subprocess
import tempfile
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import requests
from bs4 import BeautifulSoup

try:
    import win32gui
    import win32process
    import win32ui
    from PIL import Image
    HAS_WIN32 = True
except Exception:
    HAS_WIN32 = False


DEFAULT_CONFIG_PATH = Path(r"D:\PortWork\degas_recovery_ready\phoenix_watcher_config.json")
DEFAULT_WEB_URL = "https://phoenixservicetool.com/"
STATUS_TOKENS = {"ONLINE", "OFFLINE", "MAINTENANCE", "BUSY", "DEGRADED"}


def setup_logger(log_path: Path | None) -> logging.Logger:
    logger = logging.getLogger("phoenix_watcher")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()
    fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s", "%Y-%m-%d %H:%M:%S")
    sh = logging.StreamHandler()
    sh.setFormatter(fmt)
    logger.addHandler(sh)
    if log_path is not None:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        fh = logging.FileHandler(log_path, encoding="utf-8")
        fh.setFormatter(fmt)
        logger.addHandler(fh)
    return logger


def parse_web_status_html(html: str) -> dict[str, Any]:
    """Extract Server Status summary and service cards from phoenixservicetool.com HTML."""
    soup = BeautifulSoup(html, "lxml") if _has_lxml() else BeautifulSoup(html, "html.parser")
    raw_lines = [ln.strip() for ln in soup.get_text("\n").splitlines() if ln.strip()]

    summary: dict[str, Any] = {
        "headline": None,
        "online_ratio": None,
        "uptime": None,
        "updated_at": None,
        "services": {},
        "raw_count": 0,
    }

    for idx, line in enumerate(raw_lines):
        low = line.lower()
        if any(k in low for k in ("partial service disruption", "all systems", "service disruption", "operational")) and not summary["headline"]:
            summary["headline"] = line
        m_ratio = re.search(r"\b(\d+\s+of\s+\d+\s+services\s+online)\b", line, re.I)
        if m_ratio and not summary["online_ratio"]:
            summary["online_ratio"] = m_ratio.group(1)
        if low.startswith("updated ") and not summary["updated_at"]:
            summary["updated_at"] = line
        if re.fullmatch(r"\d{1,3}%", line) and idx > 0 and "uptime" in raw_lines[idx - 1].lower():
            summary["uptime"] = line

        up = line.upper()
        if up in STATUS_TOKENS and idx >= 1:
            # Typical card layout: "<Service Name>" / "<X.XX credits>" / "ONLINE|OFFLINE"
            credits_txt = None
            svc_name = None
            if idx >= 2 and "credit" in raw_lines[idx - 1].lower():
                credits_txt = raw_lines[idx - 1]
                svc_name = raw_lines[idx - 2]
            elif "credit" not in raw_lines[idx - 1].lower() and len(raw_lines[idx - 1]) >= 3:
                svc_name = raw_lines[idx - 1]
            if svc_name and svc_name.upper() not in STATUS_TOKENS and "server status" not in svc_name.lower():
                summary["services"][svc_name] = {
                    "status": up,
                    "credits": credits_txt or "",
                }

    summary["raw_count"] = len(summary["services"])
    return summary


def _has_lxml() -> bool:
    try:
        import lxml  # noqa: F401
        return True
    except Exception:
        return False


def _build_target_regex(target: str) -> re.Pattern[str]:
    """Compile tolerant whitespace/OCR-glyph pattern while keeping service tiers distinct."""
    parts: list[str] = []
    for tok in target.split():
        up = tok.upper()
        if up == "MTK":
            parts.append(r"(?:[MN]TK)?")
        elif up == "V5":
            parts.append(r"(?:V5|VS)")
        elif up == "NEW":
            parts.append(r"Ne[wu]")
        else:
            parts.append(re.escape(tok))
    expr = r"\s*".join(parts)
    expr = expr.replace(r"(?:[MN]TK)?\s*", r"(?:[MN]TK\s*)?")
    return re.compile(expr, re.I)


def _group_ocr_words_by_row(raw_word_lines: list[str]) -> str:
    """Reassemble WinRT OCR words into left-to-right table rows by Y coordinate."""
    words: list[tuple[int, int, int, str]] = []
    for ln in raw_word_lines:
        parts = ln.split("|", 3)
        if len(parts) != 4:
            continue
        try:
            words.append((int(parts[0]), int(parts[1]), int(parts[2]), parts[3]))
        except ValueError:
            continue
    if not words:
        return "\n".join(raw_word_lines)
    words.sort(key=lambda t: t[0])
    rows: list[dict[str, Any]] = []
    for y, h, x, txt in words:
        cy = y + max(1, h) * 0.5
        if rows and abs(cy - rows[-1]["cy"]) <= max(8.0, h * 0.65):
            rows[-1]["items"].append((x, txt))
            n = rows[-1]["n"]
            rows[-1]["cy"] = (rows[-1]["cy"] * n + cy) / (n + 1)
            rows[-1]["n"] = n + 1
        else:
            rows.append({"cy": cy, "n": 1, "items": [(x, txt)]})
    return "\n".join(
        " ".join(t for _x, t in sorted(r["items"], key=lambda it: it[0]))
        for r in rows
    )


def parse_desktop_text_for_targets(text: str, targets: list[str]) -> dict[str, Any]:
    """
    Interpret UIAutomation + OCR text captured from Phoenix Service Tool window.
    Masks credential lines while extracting target service availability and error banners.
    """
    lines = [re.sub(r"\s+", " ", ln).strip() for ln in text.splitlines() if ln.strip()]
    found_targets: dict[str, str] = {}
    joined = "\n".join(lines)

    for target in targets:
        # Prefer status token on the same OCR line before scanning a tight 60-char continuation
        rx = _build_target_regex(target)
        for m in rx.finditer(joined):
            nl = joined.find("\n", m.start())
            same_line = joined[m.start() : (len(joined) if nl == -1 else nl)]
            tight_win = joined[m.start() : min(len(joined), m.end() + 70)]
            for scope in (same_line.upper(), tight_win.upper()):
                if re.search(r"ONL[I1L]NE|ONUNE", scope) and not re.search(r"OFFL[I1L]NE|OFFUNE", scope):
                    found_targets[target] = "ONLINE"
                    break
                if re.search(r"OFFL[I1L]NE|OFFUNE|SERVER\s*OFFL[I1L]NE", scope):
                    found_targets[target] = "OFFLINE"
                    break
                if "MAINTENANCE" in scope:
                    found_targets[target] = "MAINTENANCE"
                    break
            else:
                found_targets.setdefault(target, "SEEN_UNKNOWN")

    server_fail = bool(re.search(r"FAIL\s*[\(\[C]?\s*Server\s*Offl[i1l]ne", joined, re.I))
    server_ok = bool(re.search(r"Checking\s+server\.{0,3}\s*(OK|ONL[I1L]NE|Connected)", joined, re.I))
    degas_seen = bool(re.search(r"\b(degas|Xiaomi\s+14T)\b", joined, re.I))
    loading_user_cnt = len(re.findall(r"Loading\s+User\s+Infor[a-z0-9]{1,4}tion[\s.]*(?:OK|0K)", joined, re.I))
    loading_server_cnt = len(re.findall(r"Loading\s+Server\s+Infor[a-z0-9]{1,4}tion[\s.]*(?:OK|0K)", joined, re.I))

    safe_excerpt: list[str] = []
    for ln in lines:
        if any(k in ln.lower() for k in ("new sec", "neu sec", "old sec", "offline", "online", "checking server", "loading user information", "loading server information", "degas", "14t", "mtk v6", "mtk v5", "credit")):
            masked = re.sub(r"(?i)(user(?:name)?|account|login)\s*[:=]\s*\S+", r"\1: <REDACTED>", ln)
            safe_excerpt.append(masked)

    return {
        "targets": found_targets,
        "server_fail_banner": server_fail,
        "server_ok_banner": server_ok,
        "loading_user_ok": loading_user_cnt > 0,
        "loading_user_ok_count": loading_user_cnt,
        "loading_server_ok": loading_server_cnt > 0,
        "loading_server_ok_count": loading_server_cnt,
        "degas_visible": degas_seen,
        "excerpt": safe_excerpt[:15],
        "line_count": len(lines),
    }


def winrt_ocr_image_bytes(png_bytes: bytes) -> str:
    """Run native Windows 10/11 WinRT OCR (en-US primary) and group word boxes by row."""
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tf:
        tf.write(png_bytes)
        tmp_path = Path(tf.name)
    try:
        ps_code = rf'''
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Storage.StorageFile, Windows.Storage, ContentType=WindowsRuntime]
$null = [Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics.Imaging, ContentType=WindowsRuntime]
$null = [Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType=WindowsRuntime]
$null = [Windows.Globalization.Language, Windows.Globalization, ContentType=WindowsRuntime]
$asTaskGeneric = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {{
    $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'
}})[0]
function Await($WinRtTask, $ResultType) {{
    $netTask = $asTaskGeneric.MakeGenericMethod($ResultType).Invoke($null, @($WinRtTask))
    $netTask.Wait(-1) | Out-Null
    $netTask.Result
}}
$file = Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync("{tmp_path}")) ([Windows.Storage.StorageFile])
$stream = Await ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
$decoder = Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
$bitmap = Await ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
$engine = $null
try {{
    $lang = New-Object Windows.Globalization.Language("en-US")
    $engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage($lang)
}} catch {{}}
if ($null -eq $engine) {{
    $engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
}}
$res = Await ($engine.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult])
foreach ($ln in $res.Lines) {{
    foreach ($w in $ln.Words) {{
        Write-Output ("{{0}}|{{1}}|{{2}}|{{3}}" -f [int]$w.BoundingRect.Y, [int]$w.BoundingRect.Height, [int]$w.BoundingRect.X, $w.Text)
    }}
}}
$stream.Dispose()
'''
        r = subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps_code],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=20
        )
        if r.returncode != 0:
            raise RuntimeError(r.stderr.strip() or f"WinRT OCR failed rc={r.returncode}")
        return _group_ocr_words_by_row(r.stdout.splitlines())
    finally:
        tmp_path.unlink(missing_ok=True)


def _is_blank_png(png_bytes: bytes) -> bool:
    """Return True if captured window bitmap is effectively all-black (e.g. UIPI blocked)."""
    if not HAS_WIN32:
        return False
    img = Image.open(io.BytesIO(png_bytes)).convert("RGB")
    extrema = img.getextrema()
    return all(hi <= 4 for (_lo, hi) in extrema)


def _enhance_dark_ui_png_for_ocr(png_bytes: bytes, crop_left_ratio: float | None = None) -> bytes:
    """Maximize RGB channel luminance, invert dark background, optionally crop left pane, and upscale 3x."""
    from PIL import ImageChops, ImageOps
    img = Image.open(io.BytesIO(png_bytes)).convert("RGB")
    if crop_left_ratio and 0.1 < crop_left_ratio < 1.0:
        img = img.crop((0, 0, int(img.width * crop_left_ratio), img.height))
    r, g, b = img.split()
    max_ch = ImageChops.lighter(ImageChops.lighter(r, g), b)
    inv = ImageOps.invert(max_ch)
    inv = ImageOps.autocontrast(inv, cutoff=1)
    resample = Image.Resampling.LANCZOS if hasattr(Image, "Resampling") else Image.LANCZOS
    scaled = inv.resize((max(1, inv.width * 3), max(1, inv.height * 3)), resample=resample)
    buf = io.BytesIO()
    scaled.save(buf, format="PNG")
    return buf.getvalue()


def extract_text_from_window_png(png_bytes: bytes, targets: list[str] | None = None) -> tuple[str, bool]:
    """Run WinRT OCR on captured PNG plus a 3x inverted left-pane pass for Phoenix logs."""
    if _is_blank_png(png_bytes):
        return "", True
    img = Image.open(io.BytesIO(png_bytes))
    crop_ratio = 0.46 if (img.width >= 700 and img.height >= 450) else None
    raw_txt = winrt_ocr_image_bytes(png_bytes)

    if crop_ratio is None and targets:
        parsed_raw = parse_desktop_text_for_targets(raw_txt, targets)
        if len(parsed_raw["targets"]) >= min(2, len(targets)) and parsed_raw["loading_user_ok"]:
            return raw_txt, False

    enh_txt = winrt_ocr_image_bytes(_enhance_dark_ui_png_for_ocr(png_bytes, crop_left_ratio=crop_ratio))
    if crop_ratio is not None:
        # Left pane OCR is primary for counts/statuses; keep only model/device hints from full raw OCR
        merged = [ln.strip() for ln in enh_txt.splitlines() if ln.strip()]
        degas_m = re.search(r"\b(?:degas|Xiaomi\s+14T)\b", raw_txt, re.I)
        if degas_m and not re.search(r"\b(?:degas|Xiaomi\s+14T)\b", enh_txt, re.I):
            merged.append(f"Model: {degas_m.group(0)}")
        return "\n".join(merged), False

    # Small synthetic/cropped PNGs: prefer enhanced OCR if it found targets, avoiding line duplicates
    merged = [ln.strip() for ln in enh_txt.splitlines() if ln.strip()]
    if not merged:
        return raw_txt, False
    return "\n".join(merged), False


def is_self_elevated() -> bool:
    """Return True when the current Python process holds Administrator privileges."""
    if os.name != "nt":
        return False
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def is_pid_elevated(pid: int) -> bool | None:
    """Inspect TokenElevation for another local PID without requiring full VM access."""
    if os.name != "nt" or not pid:
        return None
    PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
    TOKEN_QUERY = 0x0008
    TokenElevation = 20
    k32 = ctypes.windll.kernel32
    adv = ctypes.windll.advapi32
    h_proc = k32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, int(pid))
    if not h_proc:
        return None
    h_tok = wt.HANDLE()
    try:
        if not adv.OpenProcessToken(h_proc, TOKEN_QUERY, ctypes.byref(h_tok)):
            return None
        elev = wt.DWORD(0)
        ret_len = wt.DWORD(0)
        if not adv.GetTokenInformation(h_tok, TokenElevation, ctypes.byref(elev), ctypes.sizeof(elev), ctypes.byref(ret_len)):
            return None
        return bool(elev.value)
    finally:
        if h_tok.value:
            k32.CloseHandle(h_tok)
        k32.CloseHandle(h_proc)


def check_uipi_blocked(pid: int) -> bool:
    """True if target PID runs elevated while this watcher process runs non-elevated."""
    return bool(is_pid_elevated(pid) and not is_self_elevated())


def find_phoenix_window(title_hint: str = "Phoenix Service Tool") -> tuple[int, int, str] | None:
    """Locate visible or minimized Phoenix Service Tool HWND and PID on the active desktop."""
    if not HAS_WIN32:
        return None
    found: list[tuple[int, int, str]] = []

    def cb(hwnd: int, _arg: Any) -> bool:
        title = win32gui.GetWindowText(hwnd)
        if title_hint.lower() in title.lower():
            _, pid = win32process.GetWindowThreadProcessId(hwnd)
            found.append((hwnd, pid, title))
        return True

    win32gui.EnumWindows(cb, None)
    if not found:
        return None
    # Prefer visible non-zero area windows first
    for hwnd, pid, title in found:
        if win32gui.IsWindowVisible(hwnd):
            return hwnd, pid, title
    return found[0]


def read_uia_text_for_pid(pid: int) -> str:
    """Collect visible control strings from a running window PID via .NET UIAutomationClient."""
    ps_code = rf'''
Add-Type -AssemblyName UIAutomationClient
$root = [System.Windows.Automation.AutomationElement]::RootElement
$cond = New-Object System.Windows.Automation.PropertyCondition([System.Windows.Automation.AutomationElement]::ProcessIdProperty, {pid})
$wins = $root.FindAll([System.Windows.Automation.TreeScope]::Children, $cond)
foreach ($w in $wins) {{
    $all = $w.FindAll([System.Windows.Automation.TreeScope]::Descendants, [System.Windows.Automation.Condition]::TrueCondition)
    foreach ($el in $all) {{
        $nm = $el.Current.Name
        if ($nm) {{ Write-Output $nm }}
        try {{
            $vp = $el.GetCurrentPattern([System.Windows.Automation.ValuePattern]::Pattern)
            if ($vp -and $vp.Current.Value) {{ Write-Output $vp.Current.Value }}
        }} catch {{}}
    }}
}}
'''
    r = subprocess.run(
        ["powershell", "-NoProfile", "-Command", ps_code],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=15
    )
    return r.stdout.strip() if r.returncode == 0 else ""


def _draw_coordinate_grid(
    img: "Image.Image",
    origin_x: int = 0,
    origin_y: int = 0,
    safe_top_offset: int = 6,
) -> "Image.Image":
    """Overlay a pixel coordinate grid anchored at window client origin (0, 0)."""
    from PIL import ImageDraw, ImageFont

    out = img.copy()
    w, h = out.size
    draw = ImageDraw.Draw(out)
    font = ImageFont.load_default(size=13) if hasattr(ImageFont, "load_default") else None

    for dx in range(0, max(0, w - origin_x), 50):
        x = origin_x + dx
        is_major = (dx % 100 == 0)
        color = (0, 215, 255) if is_major else (85, 95, 110)
        draw.line([(x, 0), (x, h - 1)], fill=color, width=2 if is_major else 1)
        if is_major:
            lbl = str(dx)
            ly = origin_y + safe_top_offset if (dx < 360 and safe_top_offset > 10) else origin_y + 6
            ly = min(max(2, ly), max(2, h - 20))
            lx = min(x + 3, max(2, w - 34))
            draw.rectangle([lx - 2, ly - 1, lx + 28, ly + 15], fill=(10, 14, 22))
            draw.text((lx, ly), lbl, fill=(0, 235, 255), font=font)

    for dy in range(0, max(0, h - origin_y), 50):
        y = origin_y + dy
        is_major = (dy % 100 == 0)
        color = (255, 195, 45) if is_major else (85, 95, 110)
        draw.line([(0, y), (w - 1, y)], fill=color, width=2 if is_major else 1)
        if is_major and dy >= (60 if safe_top_offset > 10 else 0):
            lbl = str(dy)
            lx = min(origin_x + 4, max(2, w - 34))
            ly = min(y + 2, max(2, h - 18))
            draw.rectangle([lx - 2, ly - 1, lx + 28, ly + 15], fill=(10, 14, 22))
            draw.text((lx, ly), lbl, fill=(255, 215, 80), font=font)

    return out


def capture_window_png(
    hwnd: int,
    redact_top_banner: bool = False,
    overlay_grid: bool = False,
) -> bytes:
    """Capture an open Win32 window via PrintWindow (PW_RENDERFULLCONTENT) into PNG bytes."""
    if not HAS_WIN32:
        raise RuntimeError("pywin32/PIL required for window capture")
    left, top, right, bottom = win32gui.GetWindowRect(hwnd)
    w, h = right - left, bottom - top
    if w <= 20 or h <= 20:
        raise RuntimeError(f"Window minimized or zero-sized ({w}x{h}); restore window to capture")

    try:
        cx_screen, cy_screen = win32gui.ClientToScreen(hwnd, (0, 0))
        origin_x = max(0, min(w - 1, cx_screen - left))
        origin_y = max(0, min(h - 1, cy_screen - top))
    except Exception:
        origin_x, origin_y = 0, 0

    hwnd_dc = win32gui.GetWindowDC(hwnd)
    mfc_dc = win32ui.CreateDCFromHandle(hwnd_dc)
    save_dc = mfc_dc.CreateCompatibleDC()
    bmp = win32ui.CreateBitmap()
    bmp.CreateCompatibleBitmap(mfc_dc, w, h)
    save_dc.SelectObject(bmp)
    try:
        # PW_RENDERFULLCONTENT = 2 works even if partially occluded on Win10/11
        res = ctypes.windll.user32.PrintWindow(hwnd, save_dc.GetSafeHdc(), 2)
        if res == 0:
            ctypes.windll.user32.PrintWindow(hwnd, save_dc.GetSafeHdc(), 0)
        bmp_info = bmp.GetInfo()
        bmp_bits = bmp.GetBitmapBits(True)
        img = Image.frombuffer("RGB", (bmp_info["bmWidth"], bmp_info["bmHeight"]), bmp_bits, "raw", "BGRX", 0, 1)
    finally:
        win32gui.DeleteObject(bmp.GetHandle())
        save_dc.DeleteDC()
        mfc_dc.DeleteDC()
        win32gui.ReleaseDC(hwnd, hwnd_dc)

    if redact_top_banner:
        from PIL import ImageDraw
        draw = ImageDraw.Draw(img)
        draw.rectangle([0, 0, min(w, 340), min(h, 60)], fill=(20, 20, 24))

    if overlay_grid:
        img = _draw_coordinate_grid(
            img,
            origin_x=origin_x,
            origin_y=origin_y,
            safe_top_offset=64 if redact_top_banner else 6,
        )

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _console_pane_diff_pct(png_a: bytes, png_b: bytes) -> float:
    """Fast PIL histogram diff (%) on Phoenix left console pane [0..43% W, 18%..90% H]."""
    if not HAS_WIN32:
        return 0.0
    from PIL import ImageChops
    ia = Image.open(io.BytesIO(png_a)).convert("RGB")
    ib = Image.open(io.BytesIO(png_b)).convert("RGB")
    if ia.size != ib.size:
        return 100.0
    w, h = ia.size
    box = (0, int(h * 0.18), max(1, int(w * 0.43)), max(2, int(h * 0.90)))
    ca = ia.crop(box).convert("L")
    cb = ib.crop(box).convert("L")
    diff = ImageChops.difference(ca, cb)
    hist = diff.histogram()
    total = max(1, ca.width * ca.height)
    unchanged = sum(hist[:18])
    return round((total - unchanged) * 100.0 / total, 2)


def classify_reload_state(pre_user_cnt: int, post_user_cnt: int, console_diff_pct: float) -> str:
    """Classify whether post-click console output shows a fresh Loading User Information...OK reload."""
    if post_user_cnt > pre_user_cnt:
        return "appended"
    if post_user_cnt >= 1 and console_diff_pct >= 0.35:
        return "reprinted"
    if post_user_cnt >= 1:
        return "unchanged"
    return "not_seen"


class _MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", wt.LONG),
        ("dy", wt.LONG),
        ("mouseData", wt.DWORD),
        ("dwFlags", wt.DWORD),
        ("time", wt.DWORD),
        ("dwExtraInfo", ctypes.c_size_t),
    ]


class _KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wt.WORD),
        ("wScan", wt.WORD),
        ("dwFlags", wt.DWORD),
        ("time", wt.DWORD),
        ("dwExtraInfo", ctypes.c_size_t),
    ]


class _HARDWAREINPUT(ctypes.Structure):
    _fields_ = [("uMsg", wt.DWORD), ("wParamL", wt.WORD), ("wParamH", wt.WORD)]


class _INPUT_UNION(ctypes.Union):
    _fields_ = [("mi", _MOUSEINPUT), ("ki", _KEYBDINPUT), ("hi", _HARDWAREINPUT)]


class _WIN_INPUT(ctypes.Structure):
    _fields_ = [("type", wt.DWORD), ("u", _INPUT_UNION)]


class _LASTINPUTINFO(ctypes.Structure):
    _fields_ = [("cbSize", wt.UINT), ("dwTime", wt.DWORD)]


def _send_mouse_flag(user32: Any, flags: int) -> int:
    inp = _WIN_INPUT(type=0, u=_INPUT_UNION(mi=_MOUSEINPUT(0, 0, 0, flags, 0, 0)))
    return int(user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(_WIN_INPUT)))


def _wait_brief_user_idle(user32: Any, k32: Any, min_idle_ms: int = 600, max_wait_sec: float = 2.0) -> bool:
    """Wait briefly if user just clicked/typed so SendInput doesn't interrupt mid-drag."""
    lii = _LASTINPUTINFO(cbSize=ctypes.sizeof(_LASTINPUTINFO), dwTime=0)
    deadline = time.monotonic() + max_wait_sec
    while time.monotonic() < deadline:
        if user32.GetLastInputInfo(ctypes.byref(lii)):
            idle_ms = (k32.GetTickCount() - lii.dwTime) & 0xFFFFFFFF
            if idle_ms >= min_idle_ms:
                return True
        else:
            return True
        time.sleep(0.2)
    return False


def _switch_foreground_safe(user32: Any, k32: Any, target_hwnd: int) -> None:
    """Temporarily attach thread input to reliably bring target_hwnd in front on Win10/11."""
    if not target_hwnd or not win32gui.IsWindow(target_hwnd):
        return
    fg = user32.GetForegroundWindow()
    if fg == target_hwnd:
        return
    cur_tid = k32.GetCurrentThreadId()
    fg_tid = user32.GetWindowThreadProcessId(fg, None) if fg else 0
    attached = False
    if fg_tid and fg_tid != cur_tid:
        attached = bool(user32.AttachThreadInput(cur_tid, fg_tid, True))
    try:
        user32.BringWindowToTop(target_hwnd)
        user32.SetForegroundWindow(target_hwnd)
    finally:
        if attached:
            user32.AttachThreadInput(cur_tid, fg_tid, False)


def send_safe_click(hwnd: int, rel_x: int, rel_y: int, method: str = "sendinput") -> dict[str, Any]:
    """
    Click client coordinates (rel_x, rel_y) ONLY inside verified Phoenix Service Tool HWND.
    - 'sendinput' (default): waits for brief idle, activates Phoenix, verifies WindowFromPoint PID,
      clicks via Win32 SendInput (required for Delphi VCL TscButton), then restores cursor & focus.
    - 'postmessage': quiet background WM_MOUSEMOVE + WM_LBUTTONDOWN/UP fallback.
    """
    if not HAS_WIN32:
        raise RuntimeError("pywin32 required")
    if not (0 <= rel_x < 4096 and 0 <= rel_y < 4096):
        raise ValueError(f"Click coordinates out of range: ({rel_x}, {rel_y})")
    title = win32gui.GetWindowText(hwnd)
    if "phoenix" not in title.lower():
        raise RuntimeError(f"Refusing click: window title mismatch ({title!r})")

    # Resolve nested Win32/VCL child control under client point when present
    target_hwnd = hwnd
    pt = wt.POINT(rel_x, rel_y)
    user32 = ctypes.windll.user32
    k32 = ctypes.windll.kernel32
    CWP_SKIPINVISIBLE_DISABLED = 0x0003
    for _ in range(16):
        child = user32.ChildWindowFromPointEx(target_hwnd, pt, CWP_SKIPINVISIBLE_DISABLED)
        if not child or child == target_hwnd:
            break
        mapped = wt.POINT(pt.x, pt.y)
        user32.MapWindowPoints(target_hwnd, child, ctypes.byref(mapped), 1)
        target_hwnd = int(child)
        pt = mapped

    try:
        cls_name = win32gui.GetClassName(target_hwnd)
    except Exception:
        cls_name = ""

    meta: dict[str, Any] = {
        "clicked_xy": [rel_x, rel_y],
        "target_hwnd": hex(int(target_hwnd)),
        "target_class": cls_name,
        "client_xy": [int(pt.x), int(pt.y)],
        "method": method,
        "dispatched": False,
    }

    if method == "postmessage":
        WM_MOUSEMOVE = 0x0200
        WM_LBUTTONDOWN = 0x0201
        WM_LBUTTONUP = 0x0202
        lparam = ((pt.y & 0xFFFF) << 16) | (pt.x & 0xFFFF)
        user32.PostMessageW(target_hwnd, WM_MOUSEMOVE, 0, lparam)
        time.sleep(0.03)
        user32.PostMessageW(target_hwnd, WM_LBUTTONDOWN, 1, lparam)
        time.sleep(0.05)
        user32.PostMessageW(target_hwnd, WM_LBUTTONUP, 0, lparam)
        meta["dispatched"] = True
        return meta

    # Real hardware SendInput path (for TscButton / VCL custom controls)
    if not _wait_brief_user_idle(user32, k32):
        meta["aborted_reason"] = "user_active"
        return meta

    old_pt = wt.POINT()
    has_old_pt = bool(user32.GetCursorPos(ctypes.byref(old_pt)))
    old_fg = user32.GetForegroundWindow()
    try:
        _switch_foreground_safe(user32, k32, hwnd)
        time.sleep(0.09)

        sx, sy = win32gui.ClientToScreen(hwnd, (rel_x, rel_y))
        _, expected_pid = win32process.GetWindowThreadProcessId(hwnd)
        hit_hwnd = user32.WindowFromPoint(wt.POINT(sx, sy))
        _, hit_pid = win32process.GetWindowThreadProcessId(hit_hwnd) if hit_hwnd else (0, 0)
        root_hit = user32.GetAncestor(hit_hwnd, 2) if hit_hwnd else 0  # GA_ROOT = 2
        root_title = win32gui.GetWindowText(root_hit) if root_hit else ""
        if not hit_hwnd or hit_pid != expected_pid or ("phoenix" not in root_title.lower() and root_hit != hwnd):
            meta["aborted_reason"] = "covered_or_locked"
            return meta

        user32.SetCursorPos(sx, sy)
        time.sleep(0.05)
        MOUSEEVENTF_LEFTDOWN = 0x0002
        MOUSEEVENTF_LEFTUP = 0x0004
        n1 = _send_mouse_flag(user32, MOUSEEVENTF_LEFTDOWN)
        time.sleep(0.07)
        n2 = _send_mouse_flag(user32, MOUSEEVENTF_LEFTUP)
        time.sleep(0.08)
        meta["dispatched"] = (n1 == 1 and n2 == 1)
        if not meta["dispatched"]:
            meta["aborted_reason"] = "sendinput_zero"
        return meta
    finally:
        if has_old_pt:
            user32.SetCursorPos(old_pt.x, old_pt.y)
        if old_fg and old_fg != hwnd:
            _switch_foreground_safe(user32, k32, old_fg)


@dataclass
class WatcherConfig:
    telegram_bot_token: str
    allowed_chat_ids: list[int] = field(default_factory=list)
    pair_on_first_start: bool = True
    poll_interval_sec: int = 60
    mode: str = "desktop"
    auto_update_status_msg: bool = True
    web_url: str = DEFAULT_WEB_URL
    desktop_window_title: str = "Phoenix Service Tool"
    desktop_process_hint: str = "Phoenix_Service_Tool"
    watch_targets: list[str] = field(default_factory=lambda: [
        "Xiaomi MTK V6 New Sec",
        "Xiaomi MTK V6 Old Sec",
        "Xiaomi MTK V5 Auth",
        "Xiaomi QC Auth",
    ])
    safe_refresh_click_xy: list[int] | None = None
    safe_click_method: str = "sendinput"
    state_file: str = r"D:\PortWork\degas_recovery_ready\phoenix_watcher_state.json"
    log_file: str = r"D:\PortWork\degas_recovery_ready\phoenix_watcher.log"

    @classmethod
    def load(cls, path: Path) -> "WatcherConfig":
        raw = json.loads(path.read_text(encoding="utf-8"))
        cm = raw.get("safe_click_method", "sendinput")
        return cls(
            telegram_bot_token=raw.get("telegram_bot_token", os.environ.get("TELEGRAM_BOT_TOKEN", "")),
            allowed_chat_ids=[int(x) for x in raw.get("allowed_chat_ids", [])],
            pair_on_first_start=bool(raw.get("pair_on_first_start", True)),
            poll_interval_sec=max(15, int(raw.get("poll_interval_sec", 60))),
            mode=raw.get("mode", "desktop") if raw.get("mode") in ("both", "web", "desktop") else "desktop",
            auto_update_status_msg=bool(raw.get("auto_update_status_msg", True)),
            web_url=raw.get("web_url", DEFAULT_WEB_URL),
            desktop_window_title=raw.get("desktop_window_title", "Phoenix Service Tool"),
            desktop_process_hint=raw.get("desktop_process_hint", "Phoenix_Service_Tool"),
            watch_targets=list(raw.get("watch_targets", [
                "Xiaomi MTK V6 New Sec",
                "Xiaomi MTK V6 Old Sec",
                "Xiaomi MTK V5 Auth",
                "Xiaomi QC Auth",
            ])),
            safe_refresh_click_xy=raw.get("safe_refresh_click_xy"),
            safe_click_method=cm if cm in ("sendinput", "postmessage") else "sendinput",
            state_file=raw.get("state_file", r"D:\PortWork\degas_recovery_ready\phoenix_watcher_state.json"),
            log_file=raw.get("log_file", r"D:\PortWork\degas_recovery_ready\phoenix_watcher.log"),
        )

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({
            "telegram_bot_token": self.telegram_bot_token,
            "allowed_chat_ids": self.allowed_chat_ids,
            "pair_on_first_start": self.pair_on_first_start,
            "poll_interval_sec": self.poll_interval_sec,
            "mode": self.mode,
            "auto_update_status_msg": self.auto_update_status_msg,
            "web_url": self.web_url,
            "desktop_window_title": self.desktop_window_title,
            "desktop_process_hint": self.desktop_process_hint,
            "watch_targets": self.watch_targets,
            "safe_refresh_click_xy": self.safe_refresh_click_xy,
            "safe_click_method": self.safe_click_method,
            "state_file": self.state_file,
            "log_file": self.log_file,
        }, indent=2, ensure_ascii=False), encoding="utf-8")


class TelegramClient:
    """Thin Telegram Bot API wrapper using persistent requests.Session."""

    def __init__(self, token: str, timeout: int = 35):
        self.base = f"https://api.telegram.org/bot{token}"
        self.sess = requests.Session()
        self.timeout = timeout

    def call(self, method: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        r = self.sess.post(f"{self.base}/{method}", json=payload or {}, timeout=self.timeout)
        try:
            data = r.json()
        except Exception:
            r.raise_for_status()
            raise
        if not data.get("ok"):
            raise RuntimeError(f"Telegram API error on {method}: {data.get('description')} ({data})")
        return data

    def send_message(self, chat_id: int, text: str, reply_markup: dict | None = None, silent: bool = False) -> int:
        payload: dict[str, Any] = {
            "chat_id": chat_id,
            "text": text,
            "parse_mode": "HTML",
            "disable_notification": silent,
        }
        if reply_markup:
            payload["reply_markup"] = reply_markup
        res = self.call("sendMessage", payload)
        return int(res["result"]["message_id"])

    def edit_message(self, chat_id: int, message_id: int, text: str, reply_markup: dict | None = None) -> None:
        payload: dict[str, Any] = {
            "chat_id": chat_id,
            "message_id": message_id,
            "text": text,
            "parse_mode": "HTML",
        }
        if reply_markup:
            payload["reply_markup"] = reply_markup
        try:
            self.call("editMessageText", payload)
        except Exception as exc:
            if "message is not modified" not in str(exc).lower():
                raise

    def send_photo(self, chat_id: int, png_bytes: bytes, caption: str = "") -> int:
        files = {"photo": ("phoenix.png", png_bytes, "image/png")}
        data = {"chat_id": str(chat_id), "caption": caption[:1024]}
        r = self.sess.post(f"{self.base}/sendPhoto", data=data, files=files, timeout=self.timeout)
        r.raise_for_status()
        res = r.json()
        if not res.get("ok"):
            raise RuntimeError(f"Telegram sendPhoto error: {res}")
        return int(res["result"]["message_id"])

    def answer_callback(self, callback_id: str, text: str = "") -> None:
        try:
            self.call("answerCallbackQuery", {"callback_query_id": callback_id, "text": text[:180]})
        except Exception:
            pass

    def get_updates(self, offset: int, poll_sec: int = 20) -> list[dict[str, Any]]:
        res = self.call("getUpdates", {
            "offset": offset,
            "timeout": poll_sec,
            "allowed_updates": ["message", "callback_query"],
        })
        return list(res.get("result", []))


class PhoenixWatcher:
    """Coordinates periodic web/desktop status probes, diff alerts, and Telegram bot UI."""

    def __init__(self, cfg: WatcherConfig, cfg_path: Path | None, tg: TelegramClient | None, logger: logging.Logger):
        self.cfg = cfg
        self.cfg_path = cfg_path
        self.tg = tg
        self.log = logger
        self.lock = threading.Lock()
        self.watching = True
        self.stop_event = threading.Event()
        self.force_check_event = threading.Event()
        self.last_web: dict[str, Any] = {}
        self.last_desktop: dict[str, Any] = {}
        self.last_check_ts: str = "ещё не выполнялась"
        self.last_error: str | None = None
        self.history: list[str] = []
        self.status_msg_ids: dict[int, int] = {}
        self._load_state()

    def _load_state(self) -> None:
        sp = Path(self.cfg.state_file)
        if not sp.exists():
            return
        try:
            st = json.loads(sp.read_text(encoding="utf-8"))
            self.watching = bool(st.get("watching", True))
            self.last_web = st.get("last_web", {})
            self.last_desktop = st.get("last_desktop", {})
            self.last_check_ts = st.get("last_check_ts", self.last_check_ts)
            self.history = list(st.get("history", []))[-20:]
            self.status_msg_ids = {int(k): int(v) for k, v in st.get("status_msg_ids", {}).items()}
        except Exception as exc:
            self.log.warning("Failed to restore state file: %s", exc)

    def _save_state(self) -> None:
        sp = Path(self.cfg.state_file)
        sp.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "watching": self.watching,
            "last_web": self.last_web,
            "last_desktop": self.last_desktop,
            "last_check_ts": self.last_check_ts,
            "history": self.history[-20:],
            "status_msg_ids": {str(k): v for k, v in self.status_msg_ids.items()},
        }
        sp.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    def build_keyboard(self) -> dict[str, Any]:
        watch_btn = {"text": "⏸ Пауза" if self.watching else "▶ Вкл вотчер", "callback_data": "toggle_watch"}
        auto_btn = {"text": f"🔄 Авто-апдейт: {'ON' if self.cfg.auto_update_status_msg else 'OFF'}", "callback_data": "toggle_autoupdate"}
        return {
            "inline_keyboard": [
                [{"text": "🔍 Проверить сейчас", "callback_data": "check_now"}, watch_btn],
                [{"text": "📸 Скрин Phoenix", "callback_data": "snap"}, auto_btn],
                [
                    {"text": f"📡 Режим: {self.cfg.mode}", "callback_data": "cycle_mode"},
                    {"text": f"⏱ {self.cfg.poll_interval_sec}с", "callback_data": "cycle_interval"},
                ],
                [
                    {"text": "📐 Сетка координат", "callback_data": "grid"},
                    {"text": "📜 История изменений", "callback_data": "history"},
                ],
            ]
        }

    def fetch_web_snapshot(self) -> dict[str, Any]:
        r = requests.get(
            self.cfg.web_url,
            timeout=15,
            headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) PhoenixWatcher/1.0"},
        )
        if r.status_code == 403 and (
            "challenge" in r.headers.get("cf-mitigated", "").lower()
            or "just a moment" in r.text[:500].lower()
        ):
            return {
                "cloudflare_blocked": True,
                "headline": "Cloudflare challenge (403)",
                "services": {},
                "raw_count": 0,
            }
        r.raise_for_status()
        return parse_web_status_html(r.text)

    def fetch_desktop_snapshot(self) -> tuple[dict[str, Any], bytes | None]:
        win = find_phoenix_window(self.cfg.desktop_window_title)
        if not win:
            return {"window_found": False, "targets": {}, "excerpt": []}, None
        hwnd, pid, title = win

        uipi_blocked = check_uipi_blocked(pid)
        minimized = bool(HAS_WIN32 and win32gui.IsIconic(hwnd))
        if uipi_blocked:
            self.log.warning("UIPI access mismatch: PID %s runs elevated while watcher is non-admin", pid)
            return {
                "window_found": True,
                "pid": pid,
                "window_title": title,
                "uipi_blocked": True,
                "minimized": minimized,
                "targets": {},
                "excerpt": [],
                "line_count": 0,
            }, None

        if minimized:
            self.log.warning("Phoenix window PID %s is minimized; cannot capture bitmap", pid)
            return {
                "window_found": True,
                "pid": pid,
                "window_title": title,
                "uipi_blocked": False,
                "minimized": True,
                "targets": {},
                "excerpt": [],
                "line_count": 0,
            }, None

        pre_png: bytes | None = None
        mid_png: bytes | None = None
        pre_user_cnt = 0
        click_meta: dict[str, Any] | None = None
        click_ts: str | None = None

        if self.cfg.safe_refresh_click_xy and len(self.cfg.safe_refresh_click_xy) == 2:
            cx, cy = int(self.cfg.safe_refresh_click_xy[0]), int(self.cfg.safe_refresh_click_xy[1])
            try:
                pre_png = capture_window_png(hwnd, redact_top_banner=False)
                pre_uia = read_uia_text_for_pid(pid)
                pre_ocr, pre_blank = extract_text_from_window_png(pre_png, self.cfg.watch_targets)
                if not pre_blank:
                    pre_parsed = parse_desktop_text_for_targets("\n".join(x for x in (pre_uia, pre_ocr) if x), self.cfg.watch_targets)
                    pre_user_cnt = int(pre_parsed.get("loading_user_ok_count", 0))
            except Exception as exc:
                self.log.warning("Pre-click capture skipped for PID %s: %s", pid, exc)

            click_meta = send_safe_click(hwnd, cx, cy, method=self.cfg.safe_click_method)
            click_ts = dt.datetime.now().strftime("%H:%M:%S")
            if click_meta.get("dispatched"):
                time.sleep(0.65)
                try:
                    mid_png = capture_window_png(hwnd, redact_top_banner=False)
                except Exception:
                    mid_png = None
                time.sleep(1.85)
            else:
                self.log.warning("Click skipped (%s) for PID %s", click_meta.get("aborted_reason"), pid)

        uia_txt = read_uia_text_for_pid(pid)
        png_bytes: bytes | None = None
        ocr_txt = ""
        blank_capture = False
        capture_error: str | None = None
        try:
            png_bytes = capture_window_png(hwnd, redact_top_banner=False)
            ocr_txt, blank_capture = extract_text_from_window_png(png_bytes, self.cfg.watch_targets)
            if blank_capture:
                self.log.warning("PrintWindow returned blank/black bitmap for PID %s", pid)
        except Exception as exc:
            capture_error = str(exc)
            self.log.warning("Window capture/OCR failed for PID %s: %s", pid, exc)

        combined = "\n".join(x for x in (uia_txt, ocr_txt) if x)
        parsed = parse_desktop_text_for_targets(combined, self.cfg.watch_targets)
        parsed["window_found"] = True
        parsed["pid"] = pid
        parsed["window_title"] = title
        parsed["uipi_blocked"] = False
        parsed["minimized"] = False
        parsed["blank_capture"] = blank_capture
        if capture_error:
            parsed["capture_error"] = capture_error

        if click_meta and png_bytes and not blank_capture:
            diffs = []
            if pre_png:
                diffs.append(_console_pane_diff_pct(pre_png, png_bytes))
                if mid_png:
                    diffs.append(_console_pane_diff_pct(pre_png, mid_png))
            if mid_png:
                diffs.append(_console_pane_diff_pct(mid_png, png_bytes))
            max_diff = max(diffs) if diffs else 0.0
            post_user_cnt = int(parsed.get("loading_user_ok_count", 0))
            reloaded_state = (
                classify_reload_state(pre_user_cnt, post_user_cnt, max_diff)
                if click_meta.get("dispatched")
                else "skipped"
            )
            parsed["click_verify"] = {
                "xy": click_meta["clicked_xy"],
                "ts": click_ts or dt.datetime.now().strftime("%H:%M:%S"),
                "target_hwnd": click_meta["target_hwnd"],
                "target_class": click_meta.get("target_class", ""),
                "method": click_meta.get("method", "sendinput"),
                "dispatched": bool(click_meta.get("dispatched")),
                "aborted_reason": click_meta.get("aborted_reason", ""),
                "loading_user_ok": bool(parsed.get("loading_user_ok")),
                "loading_server_ok": bool(parsed.get("loading_server_ok")),
                "prev_user_ok_count": pre_user_cnt,
                "user_ok_count": post_user_cnt,
                "console_diff_pct": max_diff,
                "reloaded_state": reloaded_state,
            }

        return parsed, png_bytes

    def compute_changes(self, prev_web: dict, new_web: dict, prev_desk: dict, new_desk: dict) -> tuple[list[str], bool]:
        changes: list[str] = []
        critical_new_sec = False

        # 1. Compare web services
        old_svcs = prev_web.get("services", {})
        new_svcs = new_web.get("services", {})
        for svc, info in new_svcs.items():
            st = info.get("status")
            old_st = old_svcs.get(svc, {}).get("status")
            if old_st is not None and old_st != st:
                changes.append(f"[WEB] {svc}: {old_st} -> {st}")
                if "new sec" in svc.lower() and st == "ONLINE":
                    critical_new_sec = True
            elif old_st is None and prev_web:
                changes.append(f"[WEB NEW] {svc}: {st} ({info.get('credits', '')})")
                if "new sec" in svc.lower() and st == "ONLINE":
                    critical_new_sec = True

        # 2. Compare desktop Phoenix window targets
        old_dt = prev_desk.get("targets", {})
        new_dt = new_desk.get("targets", {})
        for t, st in new_dt.items():
            old_st = old_dt.get(t)
            if old_st is not None and old_st != st:
                changes.append(f"[APP] {t}: {old_st} -> {st}")
                if "new sec" in t.lower() and st == "ONLINE":
                    critical_new_sec = True
            elif old_st is None and prev_desk and st == "ONLINE":
                changes.append(f"[APP] {t} обнаружен как {st}")
                if "new sec" in t.lower():
                    critical_new_sec = True

        if prev_desk.get("server_fail_banner") and new_desk.get("server_ok_banner"):
            changes.append("[APP] Исчез баннер FAIL (Server Offline) -> сервер ответил OK!")
            critical_new_sec = True

        return changes, critical_new_sec

    def run_once(self) -> tuple[list[str], bool, bytes | None]:
        now = dt.datetime.now().strftime("%H:%M:%S %d.%m")
        errs: list[str] = []
        new_web = dict(self.last_web)
        new_desk = dict(self.last_desktop)
        latest_png: bytes | None = None

        if self.cfg.mode in ("both", "web"):
            try:
                new_web = self.fetch_web_snapshot()
            except Exception as exc:
                errs.append(f"web: {exc}")

        if self.cfg.mode in ("both", "desktop"):
            try:
                new_desk, latest_png = self.fetch_desktop_snapshot()
            except Exception as exc:
                errs.append(f"desktop: {exc}")

        with self.lock:
            changes, critical = self.compute_changes(self.last_web, new_web, self.last_desktop, new_desk)
            self.last_web = new_web
            self.last_desktop = new_desk
            self.last_check_ts = now
            self.last_error = "; ".join(errs) if errs else None
            for ch in changes:
                self.history.append(f"{now} | {ch}")
            self.history = self.history[-20:]
            self._save_state()

        return changes, critical, latest_png

    def format_status_message(self) -> str:
        state_lbl = "🟢 Активен" if self.watching else "⏸ На паузе"
        lines = [
            f"<b>Phoenix Server Watcher</b> | {state_lbl}",
            f"🕒 Проверка: <code>{self.last_check_ts}</code> | ⏱ <code>{self.cfg.poll_interval_sec}с</code> | Режим: <code>{self.cfg.mode}</code>",
        ]

        if self.cfg.mode in ("both", "desktop"):
            lines.append("\n<b>🖥 Окно Phoenix (десктоп):</b>")
            if not self.last_desktop.get("window_found"):
                lines.append("• Окно <code>Phoenix Service Tool</code> не найдено (запусти на рабочем столе и не сворачивай в трей).")
            else:
                lines.append(f"• Окно активно (PID <code>{self.last_desktop.get('pid')}</code>)")
                tmap = self.last_desktop.get("targets", {})
                if self.last_desktop.get("uipi_blocked"):
                    lines.append(
                        "  🔒 <b>Нет доступа (UIPI):</b> Phoenix запущен от Администратора, а бот — нет. "
                        "Перезапусти <code>RUN_PHOENIX_WATCHER.ps1</code> от Администратора."
                    )
                elif self.last_desktop.get("minimized"):
                    lines.append("  🪟 Окно Phoenix свёрнуто в панель задач — разверни его на рабочем столе.")
                elif self.last_desktop.get("capture_error"):
                    lines.append(f"  ⚠️ Ошибка чтения окна: <code>{_html_esc(str(self.last_desktop['capture_error'])[:140])}</code>")
                elif self.last_desktop.get("blank_capture"):
                    lines.append("  ⚠️ Получен чёрный кадр (<code>PrintWindow</code>) — проверь права Администратора и видимость окна.")
                elif tmap:
                    for t, st in tmap.items():
                        icon = "🟢" if st == "ONLINE" else ("🔴" if st == "OFFLINE" else "🟡")
                        lines.append(f"  {icon} <b>{_html_esc(t)}</b>: <code>{st}</code>")
                else:
                    lc = int(self.last_desktop.get("line_count", 0))
                    lines.append(f"  ℹ️ Распознано строк: <code>{lc}</code>, но New/Old Sec не найдены (открой вкладку Flash с Xiaomi).")
                if self.last_desktop.get("server_fail_banner"):
                    lines.append("  🔴 Обнаружен лог: <code>FAIL ( Server Offline )</code>")

        if self.cfg.mode in ("both", "web"):
            lines.append("\n<b>🌐 Сайт phoenixservicetool.com:</b>")
            if not self.last_web:
                lines.append("• Данных сайта пока нет.")
            elif self.last_web.get("cloudflare_blocked"):
                lines.append("• Сайт закрыт Cloudflare-проверкой (<code>403 challenge</code>). Карточки <code>Xiaomi MTK V6 New Sec</code> на сайте всё равно нет — используй <code>/mode desktop</code>.")
            else:
                hd = self.last_web.get("headline") or "—"
                rt = self.last_web.get("online_ratio") or "?"
                up = self.last_web.get("uptime") or "?"
                upd = self.last_web.get("updated_at") or "?"
                lines.append(f"• {_html_esc(hd)} (<code>{_html_esc(rt)}</code>, { _html_esc(up) }, { _html_esc(upd) })")
                svcs = self.last_web.get("services", {})
                for name, info in svcs.items():
                    if any(k in name.lower() for k in ("xiaomi", "new sec")):
                        icon = "🟢" if info["status"] == "ONLINE" else "🔴"
                        lines.append(f"  {icon} {_html_esc(name)}: <code>{info['status']}</code> ({_html_esc(info.get('credits', ''))})")
                has_new_sec_web = any("new sec" in k.lower() for k in svcs)
                if not has_new_sec_web:
                    lines.append("  ⚠️ <i>На веб-витрине карточка Xiaomi MTK V6 New Sec отсутствует.</i>")

        if self.last_error:
            lines.append(f"\n⚠️ Ошибка опроса: <code>{_html_esc(self.last_error[:180])}</code>")

        if self.cfg.safe_refresh_click_xy and len(self.cfg.safe_refresh_click_xy) == 2:
            cx, cy = int(self.cfg.safe_refresh_click_xy[0]), int(self.cfg.safe_refresh_click_xy[1])
            cv = self.last_desktop.get("click_verify")
            if isinstance(cv, dict):
                ts = _html_esc(str(cv.get("ts", "")))
                diff_pct = cv.get("console_diff_pct", 0.0)
                pre_c = cv.get("prev_user_ok_count", 0)
                post_c = cv.get("user_ok_count", 0)
                rst = cv.get("reloaded_state", "")
                mth = _html_esc(str(cv.get("method", "sendinput")))
                cls_tag = f", <code>{_html_esc(cv['target_class'])}</code>" if cv.get("target_class") else ""
                if not cv.get("dispatched", True):
                    why = _html_esc(str(cv.get("aborted_reason", "skipped")))
                    lines.append(f"\n🖱 Авто-клик <code>{cx}, {cy}</code> (<code>{ts}</code>, <code>{mth}</code>): ⏭ пропущен (<code>{why}</code>)")
                else:
                    lines.append(f"\n🖱 Авто-клик <code>{cx}, {cy}</code> (<code>{ts}</code>, <code>{mth}</code>{cls_tag}): ✅ отправлен")
                    srv_badge = " + <code>Loading Server Information...OK</code>" if cv.get("loading_server_ok") else ""
                    if rst in ("appended", "reprinted"):
                        lines.append(
                            f"  ✅ <b>Консоль обновилась заново:</b> <code>Loading User Information...OK</code>{srv_badge} "
                            f"(Δ <code>{diff_pct}%</code>, повторов: <code>{pre_c}→{post_c}</code>)"
                        )
                    elif rst == "unchanged":
                        lines.append(
                            f"  ⚠️ <code>Loading User Information...OK</code> видна, но консоль не обновилась "
                            f"(Δ <code>{diff_pct}%</code>)"
                        )
                    else:
                        lines.append(
                            f"  ❌ <code>Loading User Information...OK</code> не обнаружена после клика (Δ <code>{diff_pct}%</code>)"
                        )
            else:
                lines.append(f"\n🖱 Авто-клик обновления: <code>{cx}, {cy}</code> (/setclick off)")

        return "\n".join(lines)

    def handle_command(self, chat_id: int, text: str) -> str:
        cmd_parts = text.strip().split()
        cmd = cmd_parts[0].lower().split("@")[0]

        if cmd in ("/start", "/menu", "/help", "/status"):
            if cmd == "/help":
                return (
                    "<b>Команды управления:</b>\n"
                    "/status — текущий статус и панель кнопок\n"
                    "/check — проверить прямо сейчас\n"
                    "/watch on|off — включить/поставить на паузу\n"
                    "/autoupdate on|off — автообновление одного сообщения\n"
                    "/interval 60 — интервал опроса в секундах (&gt;=15)\n"
                    "/mode both|web|desktop — источник мониторинга\n"
                    "/snap — скриншот окна Phoenix + OCR\n"
                    "/grid — скриншот с координатной сеткой (клиентские X, Y)\n"
                    "/setclick X Y | off — настроить клик по кнопке обновления\n"
                    "/history — последние изменения статусов"
                )
            return self.format_status_message()

        if cmd == "/check":
            self.run_once()
            return self.format_status_message()

        if cmd == "/watch":
            arg = cmd_parts[1].lower() if len(cmd_parts) > 1 else ""
            if arg in ("on", "1", "true", "вкл"):
                self.watching = True
            elif arg in ("off", "0", "false", "пауза"):
                self.watching = False
            else:
                self.watching = not self.watching
            self._save_state()
            return self.format_status_message()

        if cmd == "/autoupdate":
            arg = cmd_parts[1].lower() if len(cmd_parts) > 1 else ""
            if arg in ("on", "1", "true"):
                self.cfg.auto_update_status_msg = True
            elif arg in ("off", "0", "false"):
                self.cfg.auto_update_status_msg = False
            else:
                self.cfg.auto_update_status_msg = not self.cfg.auto_update_status_msg
            if self.cfg_path:
                self.cfg.save(self.cfg_path)
            return self.format_status_message()

        if cmd == "/interval":
            if len(cmd_parts) < 2 or not cmd_parts[1].isdigit():
                return "Укажи число секунд (>= 15), например: <code>/interval 60</code>"
            sec = max(15, min(3600, int(cmd_parts[1])))
            self.cfg.poll_interval_sec = sec
            if self.cfg_path:
                self.cfg.save(self.cfg_path)
            return f"⏱ Интервал опроса обновлён: <code>{sec}</code> сек.\n\n" + self.format_status_message()

        if cmd == "/mode":
            arg = cmd_parts[1].lower() if len(cmd_parts) > 1 else ""
            if arg not in ("both", "web", "desktop"):
                return "Доступные режимы: <code>both</code>, <code>web</code>, <code>desktop</code>"
            self.cfg.mode = arg
            if self.cfg_path:
                self.cfg.save(self.cfg_path)
            return self.format_status_message()

        if cmd == "/history":
            if not self.history:
                return "📜 История смены статусов пока пуста."
            return "<b>📜 Последние изменения:</b>\n" + "\n".join(f"• <code>{_html_esc(x)}</code>" for x in self.history[-10:])

        if cmd == "/setclick":
            if len(cmd_parts) == 2 and cmd_parts[1].lower() in ("off", "none", "reset", "сброс"):
                self.cfg.safe_refresh_click_xy = None
                if self.cfg_path:
                    self.cfg.save(self.cfg_path)
                return "🖱 Авто-клик обновления отключён.\n\n" + self.format_status_message()
            if len(cmd_parts) == 3 and cmd_parts[1].isdigit() and cmd_parts[2].isdigit():
                x, y = int(cmd_parts[1]), int(cmd_parts[2])
                if not (0 <= x < 4096 and 0 <= y < 4096):
                    return "⚠️ Координаты должны быть в диапазоне 0..4095."
                self.cfg.safe_refresh_click_xy = [x, y]
                if self.cfg_path:
                    self.cfg.save(self.cfg_path)
                if self.tg is not None and self.cfg.mode in ("both", "desktop"):
                    self.run_once()
                return (
                    f"🖱 Назначен авто-клик обновления: <code>{x}, {y}</code>\n"
                    "⚠️ <b>Безопасность:</b> проверяй по <code>/grid</code>, что точка (X, Y) указывает ТОЛЬКО на кнопку Refresh/Status, и никогда на FLASH при подключённом телефоне.\n\n"
                    + self.format_status_message()
                )
            return "Использование: <code>/setclick X Y</code> (по сетке из <code>/grid</code>) или <code>/setclick off</code>"

        if cmd in ("/snap", "/grid"):
            win = find_phoenix_window(self.cfg.desktop_window_title)
            if not win:
                return "⚠️ Окно <code>Phoenix Service Tool</code> не найдено на рабочем столе."
            hwnd, pid, _title = win
            if check_uipi_blocked(pid):
                return (
                    f"🔒 <b>Нет доступа к окну PID {pid} (UIPI):</b> "
                    "Phoenix запущен от Администратора, а вотчер — без прав администратора.\n"
                    "Перезапусти <code>RUN_PHOENIX_WATCHER.ps1</code> — он сам запросит права Администратора."
                )
            if HAS_WIN32 and win32gui.IsIconic(hwnd):
                return "🪟 Окно <code>Phoenix Service Tool</code> свёрнуто в панель задач — разверни его на рабочем столе."
            use_grid = (cmd == "/grid")
            png_bytes = capture_window_png(hwnd, redact_top_banner=True, overlay_grid=use_grid)
            if _is_blank_png(png_bytes):
                return "⚠️ Захвачен пустой (чёрный) кадр. Проверь, что окно Phoenix не свёрнуто и бот запущен от Администратора."
            if use_grid:
                cap = (
                    "📐 Сетка координат Phoenix (клиентские X=голуб., Y=жёлт.)\n"
                    "Назначь точку обновления: /setclick X Y\n"
                    "НЕ наводи клик на FLASH при подключённом USB!"
                )
            else:
                ocr_txt = ""
                try:
                    ocr_txt, _ = extract_text_from_window_png(png_bytes, self.cfg.watch_targets)
                except Exception as exc:
                    self.log.warning("/snap OCR error: %s", exc)
                parsed = parse_desktop_text_for_targets(ocr_txt, self.cfg.watch_targets)
                cap = "📸 Phoenix Service Tool"
                if parsed["excerpt"]:
                    cap += "\n" + " | ".join(parsed["excerpt"][:4])
            if self.tg:
                self.tg.send_photo(chat_id, png_bytes, caption=cap)
                return ""
            return cap

        return "Неизвестная команда. Набери /help"

    def _is_authorized(self, chat_id: int, text: str) -> bool:
        if chat_id in self.cfg.allowed_chat_ids:
            return True
        if not self.cfg.allowed_chat_ids and self.cfg.pair_on_first_start and text.strip().startswith("/start"):
            self.cfg.allowed_chat_ids.append(chat_id)
            if self.cfg_path:
                self.cfg.save(self.cfg_path)
            self.log.info("Paired new allowed Telegram chat_id=%s", chat_id)
            return True
        return False

    def _push_status_update(self, force_send: bool = False) -> None:
        if not self.tg:
            return
        body = self.format_status_message()
        kb = self.build_keyboard()
        for cid in list(self.cfg.allowed_chat_ids):
            try:
                mid = self.status_msg_ids.get(cid)
                if not force_send and self.cfg.auto_update_status_msg and mid:
                    self.tg.edit_message(cid, mid, body, kb)
                elif force_send or not mid:
                    new_id = self.tg.send_message(cid, body, kb, silent=True)
                    self.status_msg_ids[cid] = new_id
            except Exception as exc:
                self.log.warning("Telegram update error for %s: %s", cid, exc)
                if "message to edit not found" in str(exc).lower():
                    try:
                        self.status_msg_ids[cid] = self.tg.send_message(cid, body, kb, silent=True)
                    except Exception:
                        pass
        self._save_state()

    def _monitor_loop(self) -> None:
        while not self.stop_event.is_set():
            if self.watching or self.force_check_event.is_set():
                self.force_check_event.clear()
                changes, critical, _ = self.run_once()
                if changes:
                    self.log.info("Detected status changes: %s", changes)
                    if self.tg:
                        prefix = "🚨 <b>СЕРВЕР ПОЯВИЛСЯ ОНЛАЙН!</b>\n" if critical else "🔔 <b>Изменение статуса Phoenix:</b>\n"
                        msg = prefix + "\n".join(f"• <code>{_html_esc(c)}</code>" for c in changes)
                        for cid in list(self.cfg.allowed_chat_ids):
                            try:
                                self.tg.send_message(cid, msg, silent=not critical)
                            except Exception as exc:
                                self.log.warning("Alert send failed: %s", exc)
                self._push_status_update(force_send=False)

            # Wait interruptibly so /check or stop wakes immediately
            waited = 0.0
            step = 1.0
            while waited < self.cfg.poll_interval_sec and not self.stop_event.is_set() and not self.force_check_event.is_set():
                time.sleep(step)
                waited += step

    def run_forever(self) -> None:
        if not self.tg or not self.cfg.telegram_bot_token or "PASTE_BOT_TOKEN" in self.cfg.telegram_bot_token:
            raise RuntimeError("Missing valid telegram_bot_token in config")

        t = threading.Thread(target=self._monitor_loop, daemon=True)
        t.start()
        self.log.info("Phoenix watcher started (mode=%s, interval=%ss)", self.cfg.mode, self.cfg.poll_interval_sec)

        if self.cfg.allowed_chat_ids:
            self.run_once()
            self._push_status_update(force_send=True)

        offset = 0
        while not self.stop_event.is_set():
            try:
                updates = self.tg.get_updates(offset=offset, poll_sec=20)
                for upd in updates:
                    offset = max(offset, int(upd["update_id"]) + 1)
                    if "message" in upd:
                        msg = upd["message"]
                        cid = int(msg["chat"]["id"])
                        txt = msg.get("text", "")
                        if not txt or not self._is_authorized(cid, txt):
                            continue
                        reply = self.handle_command(cid, txt)
                        if reply:
                            mid = self.tg.send_message(cid, reply, self.build_keyboard(), silent=True)
                            if txt.strip().split()[0].lower() in ("/start", "/menu", "/status", "/check"):
                                self.status_msg_ids[cid] = mid
                                self._save_state()
                    elif "callback_query" in upd:
                        cq = upd["callback_query"]
                        cid = int(cq["message"]["chat"]["id"])
                        mid = int(cq["message"]["message_id"])
                        data = cq.get("data", "")
                        if cid not in self.cfg.allowed_chat_ids:
                            self.tg.answer_callback(cq["id"], "Access denied")
                            continue
                        self.status_msg_ids[cid] = mid
                        if data == "check_now":
                            self.tg.answer_callback(cq["id"], "Проверяю...")
                            self.run_once()
                            self.tg.edit_message(cid, mid, self.format_status_message(), self.build_keyboard())
                        elif data == "toggle_watch":
                            self.watching = not self.watching
                            self._save_state()
                            self.tg.answer_callback(cq["id"], "Активен" if self.watching else "На паузе")
                            self.tg.edit_message(cid, mid, self.format_status_message(), self.build_keyboard())
                        elif data == "toggle_autoupdate":
                            self.cfg.auto_update_status_msg = not self.cfg.auto_update_status_msg
                            if self.cfg_path:
                                self.cfg.save(self.cfg_path)
                            self.tg.answer_callback(cq["id"], f"Авто-апдейт: {self.cfg.auto_update_status_msg}")
                            self.tg.edit_message(cid, mid, self.format_status_message(), self.build_keyboard())
                        elif data == "cycle_mode":
                            order = ["both", "desktop", "web"]
                            self.cfg.mode = order[(order.index(self.cfg.mode) + 1) % len(order)]
                            if self.cfg_path:
                                self.cfg.save(self.cfg_path)
                            self.tg.answer_callback(cq["id"], f"Режим: {self.cfg.mode}")
                            self.tg.edit_message(cid, mid, self.format_status_message(), self.build_keyboard())
                        elif data == "cycle_interval":
                            choices = [30, 60, 120, 300]
                            nxt = choices[(choices.index(self.cfg.poll_interval_sec) + 1) % len(choices)] if self.cfg.poll_interval_sec in choices else 60
                            self.cfg.poll_interval_sec = nxt
                            if self.cfg_path:
                                self.cfg.save(self.cfg_path)
                            self.tg.answer_callback(cq["id"], f"Интервал: {nxt}с")
                            self.tg.edit_message(cid, mid, self.format_status_message(), self.build_keyboard())
                        elif data in ("snap", "grid"):
                            self.tg.answer_callback(cq["id"], "Строю сетку..." if data == "grid" else "Снимаю окно...")
                            resp = self.handle_command(cid, f"/{data}")
                            if resp:
                                self.tg.send_message(cid, resp, silent=True)
                        elif data == "history":
                            self.tg.answer_callback(cq["id"])
                            self.tg.send_message(cid, self.handle_command(cid, "/history"), silent=True)
            except KeyboardInterrupt:
                self.stop_event.set()
            except Exception as exc:
                self.log.warning("Bot polling error: %s", exc)
                time.sleep(5)


def _html_esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def run_self_test() -> int:
    # 1. Test Web HTML parser + change diff detection
    sample_html = """
    <html><body>
      <h2>Server Status</h2>
      <div>Partial Service Disruption</div>
      <div>9 of 15 services online</div>
      <div>Uptime</div><div>60%</div>
      <div>Updated 16:24:18</div>
      <div>Xiaomi MTK V6 Old Sec</div><div>4.00 credits</div><div>ONLINE</div>
      <div>Xiaomi MTK V5 Auth</div><div>6.00 credits</div><div>OFFLINE</div>
      <div>Xiaomi QC Auth</div><div>6.00 credits</div><div>ONLINE</div>
    </body></html>
    """
    parsed = parse_web_status_html(sample_html)
    assert parsed["online_ratio"] == "9 of 15 services online"
    assert parsed["uptime"] == "60%"
    assert parsed["services"]["Xiaomi MTK V6 Old Sec"]["status"] == "ONLINE"
    assert parsed["services"]["Xiaomi MTK V5 Auth"]["status"] == "OFFLINE"

    updated_html = sample_html.replace("</body>", "<div>Xiaomi MTK V6 New Sec</div><div>10.00 credits</div><div>ONLINE</div></body>")
    parsed2 = parse_web_status_html(updated_html)
    assert parsed2["services"]["Xiaomi MTK V6 New Sec"]["status"] == "ONLINE"

    # 2. Test Desktop UIA+OCR parser + credential masking
    sample_ui = (
        "Loading User Information.. .OK\n"
        "Username: SecretUser123 Credit: 10\n"
        "Loading Server Information... 0K\n"
        "Model: Xiaomi 14T (degas)\n"
        "Service: Xiaomi MTK V6 New Sec  OFFLINE\n"
        "Checking server... FAIL ( Server Offline )\n"
    )
    d1 = parse_desktop_text_for_targets(sample_ui, ["Xiaomi MTK V6 New Sec", "Xiaomi MTK V6 Old Sec"])
    assert d1["targets"]["Xiaomi MTK V6 New Sec"] == "OFFLINE"
    assert d1["server_fail_banner"] is True
    assert d1["loading_user_ok"] is True and d1["loading_user_ok_count"] == 1
    assert d1["loading_server_ok"] is True and d1["loading_server_ok_count"] == 1
    assert d1["degas_visible"] is True
    assert all("SecretUser123" not in line for line in d1["excerpt"])
    assert classify_reload_state(1, 2, 0.0) == "appended"
    assert classify_reload_state(1, 1, 2.4) == "reprinted"
    assert classify_reload_state(1, 1, 0.0) == "unchanged"
    assert classify_reload_state(1, 0, 5.0) == "not_seen"

    d2 = parse_desktop_text_for_targets("Xiaomi MTK V6 New Sec  ONLINE\nChecking server... OK\n", ["Xiaomi MTK V6 New Sec"])

    # 3. Test Watcher diff alerts & chat_id authorization
    with tempfile.TemporaryDirectory() as td:
        cfg = WatcherConfig(telegram_bot_token="TEST", allowed_chat_ids=[111222], state_file=str(Path(td) / "state.json"))
        w = PhoenixWatcher(cfg, None, None, setup_logger(None))
        ch, crit = w.compute_changes(parsed, parsed2, d1, d2)
        assert crit is True and len(ch) >= 2, (ch, crit)
        assert w._is_authorized(111222, "/status") is True
        assert w._is_authorized(999999, "/status") is False
        assert "120" in w.handle_command(111222, "/interval 120")
        assert cfg.poll_interval_sec == 120
        setclick_resp = w.handle_command(111222, "/setclick 420 180")
        assert cfg.safe_refresh_click_xy == [420, 180] and "420, 180" in setclick_resp
        w.handle_command(111222, "/setclick 9999 1")
        assert cfg.safe_refresh_click_xy == [420, 180]
        w.handle_command(111222, "/setclick off")
        assert cfg.safe_refresh_click_xy is None
        assert cfg.mode == "desktop"
        w.last_desktop = {"window_found": True, "pid": 999, "uipi_blocked": True, "targets": {}, "excerpt": []}
        assert "UIPI" in w.format_status_message()
        w.cfg.safe_refresh_click_xy = [985, 36]
        w.last_desktop = {
            "window_found": True,
            "pid": 999,
            "targets": {"Xiaomi MTK V6 New Sec": "OFFLINE"},
            "click_verify": {
                "xy": [985, 36],
                "ts": "19:25:00",
                "target_hwnd": "0x1234",
                "target_class": "TscButton",
                "method": "sendinput",
                "dispatched": True,
                "loading_user_ok": True,
                "loading_server_ok": True,
                "prev_user_ok_count": 1,
                "user_ok_count": 1,
                "console_diff_pct": 11.4,
                "reloaded_state": "reprinted",
            },
        }
        assert cfg.safe_click_method == "sendinput"
        click_msg = w.format_status_message()
        assert "Консоль обновилась заново" in click_msg and "sendinput" in click_msg
        w.last_desktop["click_verify"] = {
            "xy": [985, 36],
            "ts": "19:25:10",
            "method": "sendinput",
            "dispatched": False,
            "aborted_reason": "covered_or_locked",
            "reloaded_state": "skipped",
        }
        assert "covered_or_locked" in w.format_status_message()
        w.last_web = {"cloudflare_blocked": True}
        w.cfg.mode = "both"
        assert "Cloudflare" in w.format_status_message()
        kb_flat = [btn["callback_data"] for row in w.build_keyboard()["inline_keyboard"] for btn in row]
        assert "grid" in kb_flat and "check_now" in kb_flat

    # 4. Test native Windows WinRT OCR, dark-UI 2x contrast boost, blank detection & grid overlay
    ocr_tested = False
    dark_ocr_tested = False
    grid_tested = False
    console_diff_tested = False
    if HAS_WIN32:
        from PIL import ImageDraw, ImageFont
        blank = Image.new("RGB", (64, 64), color=(0, 0, 0))
        b_buf = io.BytesIO()
        blank.save(b_buf, format="PNG")
        assert _is_blank_png(b_buf.getvalue()) is True

        img = Image.new("RGB", (680, 160), color=(18, 22, 28))
        draw = ImageDraw.Draw(img)
        font = ImageFont.load_default(size=24) if hasattr(ImageFont, "load_default") else None
        draw.text((20, 20), "Xiaomi MTK V6 New Sec ONLINE", fill=(240, 240, 240), font=font)
        draw.text((20, 65), "Checking server OK degas", fill=(120, 255, 160), font=font)
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        raw_png = buf.getvalue()
        assert _is_blank_png(raw_png) is False
        ocr_out, is_blank = extract_text_from_window_png(raw_png, ["Xiaomi MTK V6 New Sec"])
        assert not is_blank and "xiaomi" in ocr_out.lower() and "online" in ocr_out.lower(), ocr_out
        ocr_tested = True

        # Phoenix-like dark theme small red text test for 2x inverted OCR booster
        dark = Image.new("RGB", (520, 90), color=(12, 12, 14))
        dd = ImageDraw.Draw(dark)
        small_font = ImageFont.load_default(size=12) if hasattr(ImageFont, "load_default") else None
        dd.text((16, 18), "Xiaomi MTK V6 New Sec   Credit: 10   OFFLINE", fill=(220, 50, 50), font=small_font)
        d_buf = io.BytesIO()
        dark.save(d_buf, format="PNG")
        dark_txt, dark_blank = extract_text_from_window_png(d_buf.getvalue(), ["Xiaomi MTK V6 New Sec"])
        assert not dark_blank and "offline" in dark_txt.lower(), dark_txt
        dark_ocr_tested = True

        # Console diff helper test across pre/post left-pane draws
        pan_a = Image.new("RGB", (1000, 600), color=(12, 12, 14))
        pan_b = pan_a.copy()
        ImageDraw.Draw(pan_b).text((20, 140), "Loading User Information...OK", fill=(120, 255, 140), font=font)
        ba, bb = io.BytesIO(), io.BytesIO()
        pan_a.save(ba, format="PNG")
        pan_b.save(bb, format="PNG")
        assert _console_pane_diff_pct(ba.getvalue(), ba.getvalue()) == 0.0
        assert _console_pane_diff_pct(ba.getvalue(), bb.getvalue()) >= 0.35
        console_diff_tested = True

        grid_img = _draw_coordinate_grid(img, origin_x=8, origin_y=32, safe_top_offset=64)
        assert grid_img.size == img.size and grid_img.tobytes() != img.tobytes()
        grid_tested = True

    elev_self = is_pid_elevated(os.getpid())
    assert elev_self is None or isinstance(elev_self, bool)
    expected_input_sz = 40 if ctypes.sizeof(ctypes.c_void_p) == 8 else 28
    assert ctypes.sizeof(_WIN_INPUT) == expected_input_sz, ctypes.sizeof(_WIN_INPUT)

    print("SELF_TEST PASS:", json.dumps({
        "web_services_parsed": parsed["raw_count"],
        "diff_events": ch,
        "critical_alert": crit,
        "winrt_ocr_e2e_ok": ocr_tested,
        "dark_ui_2x_ocr_ok": dark_ocr_tested,
        "console_diff_ok": console_diff_tested,
        "grid_overlay_ok": grid_tested,
        "sendinput_struct_bytes": ctypes.sizeof(_WIN_INPUT),
        "token_elevation_api_ok": isinstance(elev_self, bool),
    }, ensure_ascii=False))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Phoenix Service Tool server status watcher & Telegram bot")
    ap.add_argument("--config", type=Path, default=DEFAULT_CONFIG_PATH, help="Path to local JSON config (outside git repo)")
    ap.add_argument("--init-config", action="store_true", help="Write starter config outside git repo if missing")
    ap.add_argument("--check-once", action="store_true", help="Run one local/web check and print summary without Telegram")
    ap.add_argument("--self-test", action="store_true", help="Run offline unit & WinRT OCR self-tests")
    args = ap.parse_args()

    if args.self_test:
        return run_self_test()

    if args.init_config:
        cfg = WatcherConfig(telegram_bot_token=os.environ.get("TELEGRAM_BOT_TOKEN", "PASTE_BOT_TOKEN_FROM_BOTFATHER_HERE"))
        if not args.config.exists():
            cfg.save(args.config)
            print(f"Created starter config: {args.config}")
        else:
            print(f"Config already exists: {args.config}")
        return 0

    cfg = WatcherConfig.load(args.config) if args.config.exists() else WatcherConfig(telegram_bot_token="")
    logger = setup_logger(Path(cfg.log_file) if cfg.log_file else None)

    if args.check_once:
        w = PhoenixWatcher(cfg, args.config, None, logger)
        changes, crit, _ = w.run_once()
        print(w.format_status_message())
        print("CHANGES:", changes, "CRITICAL:", crit)
        return 0

    tg = TelegramClient(cfg.telegram_bot_token)
    w = PhoenixWatcher(cfg, args.config, tg, logger)
    w.run_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
