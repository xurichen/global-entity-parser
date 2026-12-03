# Round AGY3 Log: Bank Account Parsing & Country Detection

**Date:** 2026-12-03  
**Analysis:** [ANALYSIS_BANK.md](file:///home/hatch/workspace/gep-agy-bank/ANALYSIS_BANK.md)  
**Research Source:** [bank_rules_research.md](file:///home/hatch/workspace/gep-agy-bank/research/bank_rules_research.md)

---

## 1. Evaluation Results: Baseline vs. After

### CountryDetectionEvaluation (567 cases, with `src/main/resources` on classpath)

Both Stage 1 (deterministic + gazetteer) and Stage 1 + Stage 2 (Simulated Gemma) produced identical counts:

| Metric / Category | Baseline | After | Delta |
|-------------------|----------|-------|-------|
| **Overall** | **473 / 567 (83.4%)** | **479 / 567 (84.5%)** | **+6 (+1.1%)** |
| Address | 94 / 94 (100.0%) | 94 / 94 (100.0%) | 0 |
| PersonName | 101 / 132 (76.5%) | 101 / 132 (76.5%) | 0 |
| CompanyName | 141 / 185 (76.2%) | 141 / 185 (76.2%) | 0 |
| **BankAccount** | **74 / 86 (86.0%)** | **80 / 86 (93.0%)** | **+6 (+7.0%)** |
| Classification | 63 / 70 (90.0%) | 63 / 70 (90.0%) | 0 |

Ambiguity group deltas:
- `en_us_gb_au_ca_sg`: 74.3% -> **76.1%** (+1.8%)
- `zh_cn_hk_mo_tw_sg`: 79.5% -> **82.1%** (+2.6%)
- `other`: 88.7% -> **89.7%** (+1.0%)
- All other ambiguity groups (`id_my`, `es_mx_ar`, `pt_br`, `ar_sa_ae_qa_kw_eg`): unchanged.

Fixed BankAccount country-detection cases (+6): `BANK-21` (HK), `BANK-22` (HK), `BANK-23` (US), `BANK-34` (IN), `BANK-50` (CA), `BANK-82` (GE).  
Remaining 6 BankAccount misses (left alone because not covered or explicitly unsupported in `research/bank_rules_research.md`): `BANK-24` (TW), `BANK-44` (BR), `BANK-45` (BR), `BANK-46` (AR), `BANK-47` (AR), `BANK-56` (KE).

### WebTestEvaluation (447 cases)

| Metric | Baseline | After | Delta |
|--------|----------|-------|-------|
| **Total Passed** | **427 / 447 (95.5%)** | **430 / 447 (96.2%)** | **+3 (+0.7%)** |
| **Total Failed** | **20** | **17** | **-3** |

Fixed WebTest cases (+3): `BANK-22`, `BANK-25`, `BANK-26`.

Exact remaining 17 failure IDs:
- Out-of-scope non-BANK (3): `ADDR-94`, `PERS-47`, `PERS-48`
- Remaining BANK (14): `BANK-21`, `BANK-24`, `BANK-36`, `BANK-38`, `BANK-39`, `BANK-40`, `BANK-42`, `BANK-43`, `BANK-44`, `BANK-45`, `BANK-46`, `BANK-47`, `BANK-53`, `BANK-56` (see [ANALYSIS_BANK.md](file:///home/hatch/workspace/gep-agy-bank/ANALYSIS_BANK.md) for why each is either out-of-research or conflicts with ISO/research specifications).

### HardCaseEvaluation

| Suite | Baseline | After | Delta |
|-------|----------|-------|-------|
| Part 1 (20 core checks, Rules-Only) | 20 / 20 PASS | 20 / 20 PASS | 0 |
| Part 2 (Rules-Only) | 9 / 10 (90.0%) | 9 / 10 (90.0%) | 0 |
| Part 2 (Rules + Gemma) | 10 / 10 (100.0%) | 10 / 10 (100.0%) | 0 |

---

## 2. Files Changed & Research Citations

### 1. [BankAccountParser.scala](file:///home/hatch/workspace/gep-agy-bank/src/main/scala/com/entityparser/parsers/BankAccountParser.scala)
- **IBAN specs for `BR` and `RU` (§1, §11, §12):** Added `"BR" -> IbanSpec(29, (0, 8), Some((8, 13)), 13)` and `"RU" -> IbanSpec(33, (0, 9), Some((9, 14)), 14)`; removed duplicate `"QA"` entry in `IbanSpecs`.
- **HK general hyphenated local rules (§9 Hong Kong):** Added `HkSegmentedRegex` (`3-3-6-3`) and `HkCombinedRegex` (`3-(9..12)`) guarded by `ccHint.contains("HK") || upper.startsWith("HK ")`, allowing optional alphabetic bank-name prefix without case-sensitivity failures (`BANK-22`).
- **SG 4-digit bank code mapping (§9 Singapore):** Fixed `SgBankRegex` handler so the 4-digit code is stored in `bankCode` (instead of `branch.take(2)`), and for DBS (`upper.contains("DBS")`) `branchCode` is set to the first 3 digits of the account (`BANK-25`, `BANK-26`), with optional leading `SG ` prefix.
- **NZ local 15/16-digit format (§5 New Zealand):** Added `NzBankRegex` (`BB-bbbb-AAAAAAA-SS/SSS`) producing `NZ_LOCAL`.
- **MX CLABE 18-digit format + check digit (§10 Mexico):** Added `MxClabeRegex` and `validateClabeChecksum` (repeating weights `3, 7, 1` mod 10) producing `MX_CLABE`.
- **Prefix tolerance (§2, §4):** Allowed optional `US ` on `UsAbaRegex` and optional `CA ` / `TRANSIT` on `CaBankRegex`.
- **Cleanup:** Removed duplicate unused regex definitions (`TwBankRegex2`, `SgBankRegex2`, `BrBankRegex2`, `ArCbuRegex2`, `IdBankRegex2`, `KeBankRegex2`).

### 2. [CountryDetector.scala](file:///home/hatch/workspace/gep-agy-bank/src/main/scala/com/entityparser/parsers/CountryDetector.scala)
- **Spaced IBAN matching (§1 & Implementation implications):** Updated `IbanPattern` from 4-char-only space groups to `(?: ?[A-Z0-9]{2,4}){2,8}(?: ?[A-Z0-9]{1,3})?` with compact length check `15..34`, capturing spaced layouts like 2-char chunks (`BANK-82`).
- **Indian IFSC detection (§7 India):** Added `IfscPattern` (`\b[A-Z]{4}0[A-Z0-9]{6}\b`) emitting `HardIdentifier("IN", "in_ifsc", ...)` (`BANK-34`).
- **US ABA routing detection (§2 United States):** Added `isValidUsAbaRouting` (valid Fed district/series prefixes `00`, `01-12`, `21-32`, `61-72`, `80` + 3-7-1 mod-10 checksum) for 9-digit tokens in `accountLike` strings, emitting `HardIdentifier("US", "us_aba", ...)` (`BANK-23`).
- **MX CLABE detection (§10 Mexico):** Added `isValidMxClabe` (`3,7,1` mod-10 check digit) when `"clabe"` appears in `accountLike` strings, emitting `HardIdentifier("MX", "mx_clabe", ...)`.
- **Widened `accountLike` + CA transit & UK sort-code signals (§3, §4):** Extended `accountLike` to `digitCount >= 8 && (letterCount <= 8 || (digitCount > letterCount && !hasNonNameCue && commaCount == 0))` so `CA` / `IN` prefixes fire and spurious postcode hits are suppressed (`BANK-50`, `BANK-34`), and added `CaTransitAccountPattern` (`\b\d{5}-\d{3}\s+\d{6,12}\b`) and `UkSortAccountPattern` (`\b\d{2}-\d{2}-\d{2}\s+\d{8}\b`).
- **HK hyphenated structure (§9 Hong Kong):** Added `HkHyphenSegmentedPattern` (`3-3-6-3`) and `HkHyphenCombinedPattern` (`3-(9..12)`) guarded by `!hasNonNameCue`, emitting `ExplicitHint("HK", "hk_hyphen_format")` (`BANK-21`, `BANK-22`).

### 3. Documentation Deliverables
- [ANALYSIS_BANK.md](file:///home/hatch/workspace/gep-agy-bank/ANALYSIS_BANK.md)
- [ROUND_AGY3_LOG.md](file:///home/hatch/workspace/gep-agy-bank/ROUND_AGY3_LOG.md)

---

## 3. Regressions

**None observed.** Every previously passing case in `WebTestEvaluation` (all 427 baseline passes), `CountryDetectionEvaluation` (all non-bank categories and all previously passing BankAccount cases), and `HardCaseEvaluation` (20/20 Part 1, 9/10 Rules-Only, 10/10 Rules+Gemma) continued to pass.
