# MANDATORY INSTRUCTIONS FOR SESSIONS & CONTRIBUTORS

Follow these rules in every session working on `mt6897-degas-recovery`.

---

## 0. Standing Rules

1. **Read `MASTERPROGRESS.md` first** — never repeat dead ends already proven here or in [`k4lp/mt6897-unlock-attempt`](https://github.com/k4lp/mt6897-unlock-attempt).
2. **Log every action in a dated report:**
   - Every new experiment, analysis, or code change MUST produce a detailed markdown report in the repo root named:
     `mm-hh-DD-MM-YYYY-<topic>.md`
   - Update `MASTERPROGRESS.md` (and `security/<LAYER>/{working,not_working}/`) in the same commit.
3. **Zero secrets or PII in public commits (CRITICAL):**
   - Never commit `SOC_ID`, `ME_ID`, Xiaomi `userId`, `passToken`, `serviceToken`, `ssecurity`, live `0xE3` nonces, `SP_FT_V6_Logs`, firmware `.img`/`.bin` blobs, `.auth` keys, or third-party `.exe`/`.dll` binaries.
   - Replace sensitive tokens with placeholders (`<SOC_ID>`, `<XIAOMI_UID>`, `<SLA_CHALLENGE_16_BYTES>`).
4. **Evidence classes:**
   - Strictly separate **Observed** (seen directly in files or live command output), **Executed** (script ran and passed/failed with exact output), and **Reasoned** (inferred from disassembly or specification). Never present unverified hypotheses as live results.
5. **Non-destructive & lawful boundary:**
   - Do not attack Xiaomi remote authentication servers or bypass third-party commercial licensing/DRM.
   - Do not flash partitions without explicit owner confirmation and verified matching images.

---

## 1. Local Dependencies (Not Committed)

- Stock & ENG ROM files reside locally at `D:\PortWork\stock\degas305\`.
- Official SP Flash Tool V6 reference resides locally at `D:\MiFlashPro\SP_Flash_Tool_V6\`.
- Upstream cross-reference snapshot resides at `D:\PortWork\tools\mt6897-repo\`.
- Use `--help` or `test_xiaomi_auth_and_da_offline.py` after any script change.
