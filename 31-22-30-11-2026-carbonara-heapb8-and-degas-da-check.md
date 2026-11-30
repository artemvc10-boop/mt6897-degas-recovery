# `Carbonara` / `heapb8` (`HeapBait`) & `R0rt1z2` Architecture Check on `degas` DA Binaries

**Timestamp:** `2026-11-30 22:31 (+07:00)`
**Scope:** Stage-order analysis of [`blog.r0rt1z2.com/posts/exploiting-mediatek-datwo/`](https://blog.r0rt1z2.com/posts/exploiting-mediatek-datwo/) (`Carbonara`, `heapb8`, `fenrir`, `kaeru`) and static vulnerability-status checks against local `degas` `ENG` and `Stock` `DA_BR.bin` images.

---

## 1. Stage Ordering Verification (`Observed` in `mtkclient` & `R0rt1z2`)

Inspecting `DAXML.upload_da()` (`xml_lib.py` lines 624–654), `carbonara.py`, and `heapbait.py`:

| Technique / Project | Target Stage | Exact Precondition | Blocked on Bricked `degas` (`0E8D:0003`)? |
| --- | --- | --- | --- |
| **Carbonara** | `DA1 -> DA2` (`boot_to`) | `upload_da1()` must succeed and boot `DA1` first | **Yes** — BROM `0xD7` halts with `0x1D0D` before byte 0 of `DA1`; also patched in `DA1` |
| **heapb8 (`HeapBait`)** | `DA2` USB download handler | `DA1` and `DA2` must already be loaded (`xml_lib.py:639-640`) | **Yes** — unreachable pre-`0xE3` SLA; patched in `STOCK_DA` (`2025-07-14`) |
| **`R0rt1z2/fenrir`** | `Preloader -> bl2_ext` | Preloader running + bootloader already unlocked (`seccfg`) | **Yes** — device does not boot Preloader (`F0: 102B 0000`) |
| **`R0rt1z2/kaeru`** | `LK` (Little Kernel) | Legacy ARMv7 MTK Little Kernel | **Yes** — `MT6897` is AArch64 and fails before LK/Preloader |

---

## 2. Static Check on `degas` `DA_BR.bin` Pair (`Executed`)

Executed non-destructive Python check (`Carbonara` signature scan + `mtkclient` `Heapbait.is_vulnerable()` pattern check on `hwcode=0x1203`, `hwver=0xca00`):

| Binary | Build Tag | `Carbonara` (`DA1`) | `Heapbait.is_vulnerable()` (`DA2`) | Notes |
| --- | --- | --- | --- | --- |
| `ENG DA_BR.bin` (`FACTORY-DEGAS-0801`) | `MTK_DA_v6_2024-04-24 18:16:16` | **PATCHED** (`0800a852ff0208eb`, `"2nd DA address is invalid"`) | `True` (pre-patch `2024` build) | Also lacks Stage-2 `sla_ex_cmd` altogether |
| `STOCK DA_BR.bin` (`OS3.0.305.0`) | `MTK_DA_v6_2025-07-14 14:04:57` | **PATCHED** (`0800a852ff0208eb`, `"2nd DA address is invalid"`) | `False` (`Device is patched against HeapBait`) | Patched against both `Carbonara` and `heapb8` |

---

## 3. Architectural Takeaway Regarding Commercial BROM Support

- Publicly reversed V6 exploits such as `Carbonara` and `heapb8` (`exploiting-mediatek-datwo`) bypass **DA-stage security (`DA1`/`DA2`)** — typically reachable when a device boots into **Preloader (`0E8D:2000`)** without hardware BROM `0xE3` SLA gating.
- When `MT6897` enumerates solely in hardware **BootROM (`0E8D:0003`)** with `0xD8 = 0xE7` and `0xD7 -> 0x1D0D`, neither `Carbonara` nor `heapb8` can execute. Any tool that operates from BROM on `0x1203` relies on an undisclosed pre-DA1 entry vector rather than `Carbonara`/`heapb8` alone.
