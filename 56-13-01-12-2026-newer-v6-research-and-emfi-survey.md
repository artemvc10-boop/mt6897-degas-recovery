# Survey of Public V6 / "New Sec" Research Across `MT6878`–`MT6993` (`degas` Comparison)

**Date / Time:** 2026-12-01 13:56 (local time, `56-13-01-12-2026`)
**Scope:** Auditing remaining open-source projects (`Penumbra`, `mtkclient` legacy exploits, `brom_config.py` newer Dimensity targets), public security advisories, and hardware fault-injection disclosures (`NCC Group`, `Ledger Donjon`) across `MT6895`–`MT6993`.

---

## 1. Newer Dimensity Chips in `mtkclient` & `Penumbra` (`Observed`)

Inspecting `mtkclient/config/brom_config.py` and `mtkclient/Library/Exploit/`:

1. **Every modern Dimensity V6 SoC has no active public BROM loader/exploit in `mtkclient`:**
   - `0x1172` (`MT6895` Dimensity 8200), `0x1203` (`MT6897` Dimensity 8300 Ultra), `0x1229` (`MT6886` Dimensity 7200 Ultra), `0x1296` (`MT6985` Dimensity 9200+), `0x1236` (`MT6989W` Dimensity 9300+), `0x1375` (`MT6878` Dimensity 7300), `0x6899` (`MT6899` Dimensity 8400), `0x1357` (`MT6991` Dimensity 9400 Ultra), and `0x1471` (`MT6993` Dimensity 9500) all have `# loader=...` and `# brom_register_access=...` commented out or `None`.
2. **All `mtkclient` Exploit Classes Checked:**
   - `amonet.py`, `hashimoto.py`, `kamakiri.py`: legacy `0xD1`/`0xD4` & WDT pointer chains for older MT67xx/MT81xx chips (blocked on `0x1203` by `0x1D08`).
   - `kamakiri2.py`: `0xDA` `brom_register_access` vector (verified patched on live `COM8`: `0x0` zero-stub, `0x1D1A` elsewhere).
   - `kamakiripl.py`: disabled/unusable on `0x1203`.
   - `carbonara.py` & `heapbait.py`: also implemented in Rust project **`shomykohai/Penumbra`** (V5/V6 CLI/TUI); both execute post-DA1 (`upload_da1`), which `0x1203` blocks upfront at `0xD7 -> 0x1D0D` (`0xE3` SLA).

---

## 2. Public Hardware Fault-Injection Research (`Observed` via Public Disclosures)

1. **NCC Group (2020) — `"There's A Hole In Your SoC"` (`MT8163V`):**
   Demonstrated physical core voltage (`VPROC`) glitching against MediaTek BootROM signature verification (`EL3`).
2. **Ledger Donjon (`MT6878` / Dimensity 7300, Nothing CMF Phone 1):**
   Demonstrated physical **Electromagnetic Fault Injection (EMFI)** pulsing the exposed SoC silicon die during cold-boot BootROM signature verification (`EL3`) under dedicated lab hardware; MediaTek stated physical EMFI sits outside consumer mobile SoC threat models.
3. **Practical Relevance to `degas`:**
   Confirms why software USB-only BROM exploits stopped working across modern Dimensity V6 generations (`MT6895`..`MT6993`): BootROM USB handlers were locked down in mask ROM, leaving only **OEM server SLA (`0xE3`)**, **undisclosed commercial tooling**, **UFS ISP/chip-off**, or **specialized lab EMFI hardware** (impractical/high-risk compared to waiting for `Xiaomi MTK V6 New Sec`).
