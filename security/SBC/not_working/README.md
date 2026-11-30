# SBC & Pre-DA Exploit Boundaries (`MT6897`)

- `GET_TARGET_CONFIG` (`0xD8`) returns `0x000000E7` (`SBC=True`, `SLA=True`, `DAA=True`).
- Public `mtkclient 2.1.4` `Heapbait` executes strictly **after** Stage-1/Stage-2 DA upload (`upload_da1()`), so it cannot cross the pre-DA `0x1D0D` SLA gate.
- `CVE-2026-20553` (MediaTek November 2026 Bulletin, CWE-787 Out-of-bounds Write in **DA**, `ALPS11468968` / `MSV-10166`) is also post-`DA` and therefore unreachable while BROM blocks `0xD7` at `0x1D0D`.
- Dormant `KamakiriPl` in `mtkclient` (`xflash_lib.py` lines 69-70) is commented out and untested/unsupported on `MT6897`.
