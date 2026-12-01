# UFS Logically Wiped vs Hardware-Dead Diagnostics (`degas` / `MT6897`)

**Date / Time:** 2026-12-01 13:27 (local time, `27-13-01-12-2026`)
**Scope:** Clarifying whether an erased UFS flash prevents `Phoenix Service Tool` (`MTK V6 New Sec`) from rewriting partitions, and documenting how UFS health vs wiped-Preloader states can be verified.

---

## 1. Can an Erased UFS Prevent Tool Flashing? (`Reasoned` + `Observed`)

- **Case A — Logically Wiped / Corrupted UFS (Preloader / GPT / partitions erased, UFS IC healthy):**
  **Phoenix Service Tool (`MTK V6 New Sec`) CAN rewrite Preloader, GPT, and all firmware partitions.**
  - Mask BootROM (`0E8D:0003`) runs strictly from on-chip CPU ROM, independent of UFS contents.
  - Once `0xE3` SLA passes, Download Agent loads into CPU SRAM (`DA1` `reg[0] load=0x2000000`) and LPDDR DRAM (`DA2` `reg[2] load=0x40000000`), verified in `DA_BR.bin`.
  - `DA2` initializes the UFS controller and LUNs from scratch and writes `preloader_degas.bin` + scatter partitions cleanly. (Only unbacked unique factory partitions like `nvram`/`nvdata`/`persist`/`proinfo` would be permanently lost if zeroed beforehand, not flashability).
- **Case B — Hardware UFS Failure (Dead IC, cracked BGA, dead PMIC `VCC`/`VCCQ`, or UFS Read-Only/EOL):**
  Phoenix will still upload `DA` after `0xE3`, then fail inside `DA` during UFS initialization / LUN enumeration / write (`UFS init fail` / `STATUS_DEVICE_CTRL_EXCEPTION` / I/O timeout).

---

## 2. How to Distinguish Case A vs Case B (`Observed` Limits + Verification Paths)

1. **Software USB BROM Limit (Pre-`0xE3`):**
   - Before `0xE3` SLA + `DA` execution, USB BROM provides **no** UFS probe/read command (`0xD0`/`0xD1 -> 0x1D08`, `0xDA -> 0x1D1A`).
   - `0xDF` `BROM_LOG` (`F0: 102B 0000` / `F7: 0000 0000` / `V0: 0000 0000 [0001]` / `DC: 0000 0000`, consistent across SPFT logs `00:30` and `14:41`) occurs identically whether UFS Boot LUN is erased, UFS fails to respond, or hardware forces BROM.
2. **Non-Invasive Software Check (Once `Xiaomi MTK V6 New Sec` Returns Online):**
   - Run `Phoenix Service Tool`: if `DA` uploads after `0xE3` and proceeds past UFS storage detection to partition writes, the UFS chip is healthy; if it aborts on storage init/write right after DA handoff, UFS hardware/power needs board-level repair.
3. **Hardware-Level Pre-Server Check (Repair Bench):**
   - Board inspection / PMIC UFS rail voltage checks (`VCC`, `VCCQ`), or direct UFS ISP / chip-off socket inspection (`EasyJTAG Plus` / `UFI` / `Medusa Pro II`) to read UFS descriptors and SMART/EOL health flags directly from the flash IC.
