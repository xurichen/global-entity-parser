# Bank Account Parsing & Country Detection Analysis

**Date:** 2026-12-03  
**Research Source:** [bank_rules_research.md](file:///home/hatch/workspace/gep-agy-bank/research/bank_rules_research.md)  
**Failure Inventory:** [BANK_FAILURE_ANALYSIS.md](file:///home/hatch/workspace/gep-agy-bank/BANK_FAILURE_ANALYSIS.md)

---

## 1. Verified Baseline Measurements

Evaluations run against the unmodified tree (`scalac` 2.13.15, JDK 17.0.12, `src/main/resources` on classpath for gazetteer-backed evaluations):

- **WebTestEvaluation:** **427/447 (95.5%)**, 20 failures:
  - 17 BANK failures (in scope): `BANK-21`, `BANK-22`, `BANK-24`, `BANK-25`, `BANK-26`, `BANK-36`, `BANK-38`, `BANK-39`, `BANK-40`, `BANK-42`, `BANK-43`, `BANK-44`, `BANK-45`, `BANK-46`, `BANK-47`, `BANK-53`, `BANK-56`
  - 3 non-BANK failures (out of scope): `ADDR-94`, `PERS-47`, `PERS-48`
- **CountryDetectionEvaluation (567 cases):** **473/567 (83.4%)** overall (both Stage 1 and Stage 1 + Stage 2):
  - `Address`: 94/94 (100.0%)
  - `PersonName`: 101/132 (76.5%)
  - `CompanyName`: 141/185 (76.2%)
  - `BankAccount`: **74/86 (86.0%)** — 12 misses
  - `Classification`: 63/70 (90.0%)
- **HardCaseEvaluation:** Part 1 core checks PASS; Part 2 **9/10 (90.0%)** Rules-Only, **10/10 (100.0%)** Rules+Gemma.

---

## 2. Failure Taxonomy

Failures fall into four classes:
- **(a) Missing or buggy format rule:** The parser or country detector lacks a rule from `bank_rules_research.md` or has a regex/field-extraction bug (e.g., case-sensitivity bug, truncated bank code, spacing assumption, missing national routing rule).
- **(b) Over-strict validation:** Validation discards a determinable country or rejects an imperfect string unnecessarily.
- **(c) Canonicalization / output-format mismatch:** Detection is right at high confidence, but field splitting or format naming differs from what `WebTestEvaluation` asserts.
- **(d) Out-of-research / test-expectation conflict:** Either `research/bank_rules_research.md` explicitly states no universal rule exists / omits that country's system, or `WebTestEvaluation`'s predicate directly contradicts the standard in `research/bank_rules_research.md` (or requires `checksumValid == true` on a mathematically invalid IBAN).

---

## 3. Case-by-Case Analysis: 17 WebTest BANK Failures

Inspection of [WebTestEvaluation.scala](file:///home/hatch/workspace/gep-agy-bank/src/main/scala/com/entityparser/eval/WebTestEvaluation.scala#L1871-L2197) shows that none of the 17 failing checks compare `matchingKey`; instead, each `BankTestCase` checks specific `ParsedBankAccount` fields (`format`, `bankCode`, `branchCode`, `accountNumber`, `checksumValid`) and/or `needsHumanReview`.

| Case | Input | WebTest Check | Current Output | Class | Research Citation | Assessment & Proposed Action |
|------|-------|---------------|----------------|-------|-------------------|------------------------------|
| **BANK-21** | `HSBC 004-123-456789-001` | `format == "UNKNOWN" && bankCode.contains("004") && accountNumber.contains("123456789001") && needsHumanReview` | `format="HK_LOCAL"`, `bankCode=Some("004")`, `branchCode=Some("123")`, `accountNumber=Some("456789001")`, `conf=0.90`, `needsHumanReview=false` | **(c)/(d)** Stale test assertion + branch/account split | **§9 (Hong Kong):** 3-digit bank/clearing code (`004` HSBC) + account field commonly including 3-digit branch code + bank account (combined length 9–12 digits). | **Leave alone in WebTest:** While §9 notes the combined branch+account field is 9–12 digits, `BANK-21` also asserts `format == "UNKNOWN"` and `needsHumanReview == true`. Downgrading a valid `HK_LOCAL` parse to `UNKNOWN` would regress parser quality. |
| **BANK-22** | `Standard Chartered 036-876543210` | `bankCode.contains("036") && accountNumber.contains("876543210")` | `format="UNKNOWN"`, `bankCode=None`, `accountNumber=Some("STANDARDCHARTERED036876543210")`, `conf=0.25` | **(a)** Bug in existing format rule (case mismatch + rigid length) | **§9 (Hong Kong):** 3-digit bank/clearing code + hyphen + 9–12 digit combined branch/account field. | **Fix (High Priority):** `BankAccountParser.parse` uppercases input to `upper` before matching `HkBankRegex2`, which contains mixed-case `Standard\s+Chartered` without `(?i)`, so it never matches. Add a general HK hyphenated structural rule (when `ccHint.contains("HK")` or `HK` prefix): optional alphabetic bank prefix + `(\d{3})-(\d{9,12})`, and general segmented `(\d{3})-(\d{3})-(\d{6})-(\d{3})`. |
| **BANK-24** | `004 1234 5678901` | `bankCode.contains("004") && accountNumber.contains("12345678901")` | `format="TW_LOCAL"`, `bankCode=Some("004")`, `branchCode=Some("1234")`, `accountNumber=Some("5678901")`, `conf=0.90` | **(c)/(d)** Output-split mismatch; country not in research | **Not covered:** Taiwan (TW) is not covered in `research/bank_rules_research.md`. | **Leave alone** per instructions ("If the research document does not cover a failing case's country/system, say so and leave that case alone"). |
| **BANK-25** | `DBS 7171 1234567` | `bankCode.contains("7171") && accountNumber.contains("1234567")` | `format="SG_LOCAL"`, `bankCode=Some("71")`, `branchCode=Some("7171")`, `accountNumber=Some("1234567")`, `conf=0.90` | **(a)/(c)** Bug in `SgBankRegex` field mapping | **§9 (Singapore):** Explicitly cites DBS bank code `7171` (4 digits) and notes DBS branch code is taken from the first three account digits. | **Fix (High Priority):** `SgBankRegex` wrongly treated the 4-digit SG bank code as `branchCode` and set `bankCode = Some(branch.take(2))`. Map the 4-digit code to `bankCode`, and for DBS set `branchCode = Some(account.take(3))`. |
| **BANK-26** | `OCBC 7339 9876543210` | `bankCode.contains("7339") && accountNumber.contains("9876543210")` | `format="SG_LOCAL"`, `bankCode=Some("73")`, `branchCode=Some("7339")`, `accountNumber=Some("9876543210")`, `conf=0.90` | **(a)/(c)** Bug in `SgBankRegex` field mapping | **§9 (Singapore):** 4-digit SG bank code is the bank identifier, not a 2-digit prefix of branch code. | **Fix (High Priority):** Fixed by the same `SgBankRegex` correction (`bankCode = Some(bank)`, `branchCode = None` for non-DBS). |
| **BANK-36** | `AE07 0331 2345 6789 0123 456` | `format=="IBAN" && country.contains("AE") && checksumValid.contains(true) && bankCode.contains("033123456")` | `format="IBAN"`, `country=Some("AE")`, `checksumValid=Some(true)`, `bankCode=Some("033")`, `conf=0.99` | **(d)** Test expectation contradicts SWIFT IBAN standard | **§1 (IBAN countries):** Table explicitly specifies `AE`: 23 chars total, BBAN `3n16n`, **bank identifier is BBAN positions 1–3** (`033`). | **Leave alone:** Changing `AE` `bankRange` to `(0, 9)` would directly violate §1. |
| **BANK-38** | `QA58 DOHB 0000 1234 5678 90AB CDEF` | `format=="IBAN" && country.contains("QA") && checksumValid.contains(true) && bankCode.contains("DOHB")` | `format="IBAN"`, `country=Some("QA")`, `checksumValid=Some(false)`, `bankCode=Some("DOHB")`, `conf=0.25` | **(d)** Imperfect benchmark string + `checksumValid==true` assertion | **§1 (IBAN countries):** Registered country format fixes IBAN length (QA = 29, input is 28) and Mod-97-10 must equal 1 (even ignoring length, Mod-97 remainder is 71). | **Leave `checksumValid = Some(false)`:** Parser already preserves `country = Some("QA")` and `bankCode = Some("DOHB")` without hard-discarding country. Cannot mark an invalid-length/invalid-Mod-97 IBAN as `checksumValid = true` (would break `BANK-08` and `HardCaseEvaluation`). |
| **BANK-39** | `KW81 CBKU 0000 0000 1234 5678 9012 34` | `format=="IBAN" && country.contains("KW") && checksumValid.contains(true) && bankCode.contains("CBKU")` | `format="IBAN"`, `country=Some("KW")`, `checksumValid=Some(false)`, `bankCode=Some("CBKU")`, `conf=0.25` | **(d)** Invalid Mod-97 in test string | **§1 (IBAN countries):** ISO 7064 Mod-97-10 must equal 1. | **Leave `checksumValid = Some(false)`:** Parser already preserves `country = Some("KW")` and `bankCode = Some("CBKU")`. Cannot mark invalid Mod-97 as valid. |
| **BANK-40** | `PT50 0002 0123 1234 5678 9015 4` | `format=="IBAN" && country.contains("PT") && checksumValid.contains(true) && bankCode.contains("00020123")` | `format="IBAN"`, `country=Some("PT")`, `checksumValid=Some(true)`, `bankCode=Some("0002")`, `conf=0.99` | **(c)/(d)** `bankRange` `(0,4)` vs `(0,8)`; PT BBAN not in research | **§1 (IBAN countries):** Refers to SWIFT IBAN Registry, but PT BBAN layout is not listed in `research/bank_rules_research.md`. | **Leave alone:** Do not alter `PT` BBAN slicing without explicit support in `research/bank_rules_research.md`. |
| **BANK-42** | `EG80 0002 0001 2345 6789 0123 4567 89` | `format=="IBAN" && country.contains("EG") && checksumValid.contains(true) && bankCode.contains("00020001")` | `format="IBAN"`, `country=Some("EG")`, `checksumValid=Some(false)`, `bankCode=Some("0002")`, `conf=0.25` | **(d)** Invalid length (30 vs 29) & Mod-97 (rem 31); EG BBAN not in research | **§1 (IBAN countries):** Length mismatch and Mod-97 failure; EG BBAN not in research. | **Leave alone:** Parser already preserves `country = Some("EG")`. |
| **BANK-43** | `MA64 0011 2233 4455 6677 8899 1234` | `format=="IBAN" && country.contains("MA") && checksumValid.contains(true) && bankCode.contains("0011223344")` | `format="IBAN"`, `country=Some("MA")`, `checksumValid=Some(false)`, `bankCode=Some("0011")`, `conf=0.25` | **(d)** Invalid Mod-97 in test string; MA BBAN not in research | **§1 (IBAN countries):** Mod-97 failure; MA BBAN not in research. | **Leave alone:** Parser already preserves `country = Some("MA")`. |
| **BANK-44** | `001 1234 5678901 2` | `bankCode.contains("001") && accountNumber.contains("123456789012")` | `format="UNKNOWN"`, `bankCode=None`, `accountNumber=Some("001123456789012")`, `conf=0.25` | **(d)** Out-of-research domestic layout | **§11 (Brazil):** Explicitly states "the available evidence does not establish a universal domestic three-digit-bank-code/check-digit layout." | **Leave alone:** Per §11 and prompt rules, do not invent domestic BR 3-digit bank-code/check-digit rules. |
| **BANK-45** | `237 9876 5432109 8` | `bankCode.contains("237") && accountNumber.contains("987654321098")` | `format="UNKNOWN"`, `bankCode=None`, `accountNumber=Some("237987654321098")`, `conf=0.25` | **(d)** Out-of-research domestic layout | **§11 (Brazil):** Same as BANK-44. | **Leave alone.** |
| **BANK-46** | `0070000020000012345678` | `bankCode.contains("007") && branchCode.contains("0000") && accountNumber.contains("20000012345678")` | `format="AR_CBU"`, `bankCode=Some("007")`, `branchCode=Some("0000")`, `accountNumber=Some("020000012345678")`, `conf=0.90` | **(c)/(d)** CBU field split mismatch; AR not in research | **Not covered:** Argentina / CBU is not in `research/bank_rules_research.md`. | **Leave alone.** |
| **BANK-47** | `0110123420000098765432` | `bankCode.contains("011") && branchCode.contains("01234") && accountNumber.contains("20000098765432")` | `format="AR_CBU"`, `bankCode=Some("011")`, `branchCode=Some("0123")`, `accountNumber=Some("420000098765432")`, `conf=0.90` | **(c)/(d)** CBU field split mismatch; AR not in research | **Not covered:** Argentina / CBU is not in `research/bank_rules_research.md`. | **Leave alone.** |
| **BANK-53** | `BRINIDJA 1234567890` | `format == "SWIFT_BIC" && bankCode.contains("BRINIDJA")` | `format="ID_SWIFT_ACCOUNT"`, `bankCode=Some("BRINIDJA")`, `accountNumber=Some("1234567890")`, `conf=0.90` | **(c)/(d)** Format-tag mismatch | **§9 (Indonesia):** Mentions bank codes + 1–16 digit account fields; does not specify tagging BIC+account as bare `SWIFT_BIC`. | **Leave alone:** Input includes a 10-digit account number; `ID_SWIFT_ACCOUNT` is accurate (consistent with `MY_SWIFT_ACCOUNT` in `BANK-52`). |
| **BANK-56** | `0200000123456` | `bankCode.contains("02") && branchCode.contains("0000") && accountNumber.contains("123456")` | `format="KE_LOCAL"`, `bankCode=Some("02")`, `branchCode=Some("0000")`, `accountNumber=Some("0123456")`, `conf=0.90` | **(c)/(d)** Test drops leading `'0'`; KE not in research | **Not covered** (Kenya omitted) + **Implementation implications** explicitly warns to **preserve leading zeroes**. | **Leave alone.** |

---

## 4. Case-by-Case Analysis: 12 BankAccount Country Detection Misses (567 Set)

Inspection of `CountryDetector.extractCandidates` + `CountryAdjudicator` on the 86 `BankAccount` cases in [CountryDetectionEvaluation.scala](file:///home/hatch/workspace/gep-agy-bank/src/main/scala/com/entityparser/eval/CountryDetectionEvaluation.scala#L160-L231):

| Case | Input | Expected | Current Result & Candidates | Class | Research Citation | Assessment & Proposed General Fix |
|------|-------|----------|-----------------------------|-------|-------------------|-----------------------------------|
| **BANK-21** | `HSBC 004-123-456789-001` | `HK` | `None` (no candidates) | **(a)** Missing HK structural pattern | **§9 (Hong Kong):** 3-digit bank/clearing code + hyphenated 3-digit branch + account (combined branch+account 9–12 digits; `004` example). | **Fix (High Priority):** Detect general hyphenated HK `3-3-6-3` structure (`^\s*(?:[A-Za-z]+(?:\s+[A-Za-z]+)*\s+)?\d{3}-\d{3}-\d{6}-\d{3}\s*$`) as an `HK` signal in `CountryDetector`. |
| **BANK-22** | `Standard Chartered 036-876543210` | `HK` | `None` (no candidates) | **(a)** Missing HK structural pattern + `letterCount > 8` | **§9 (Hong Kong):** 3-digit bank/clearing code + hyphen + 9–12 digit combined branch/account field. | **Fix (High Priority):** Detect general hyphenated `3-(9..12)` structure (`^\s*(?:[A-Za-z]+(?:\s+[A-Za-z]+)*\s+)?\d{3}-\d{9,12}\s*$`) as an `HK` signal in `CountryDetector` (verified 0 collisions across all 567 cases). |
| **BANK-23** | `ABA 111000025 / 9876543210` | `US` | `Some(NG)` (`NG:3.15` from gazetteer `"Aba"`; `CF:0.82` from `"Abba"`) | **(a)** Missing US ABA routing detector | **§2 (United States):** 9-digit ABA routing number (`XXXXYYYYC`), Fed routing prefixes `00, 01–12, 21–32, 61–72, 80`, valid when `(3*(d1+d4+d7) + 7*(d2+d5+d8) + d3+d6+d9) mod 10 = 0`. | **Fix (High Priority):** Add US ABA 9-digit checksum + Fed prefix detector in `CountryDetector`, emitting `HardIdentifier("US", "US_ABA", aba)` when `accountLike` (verified 0 false positives across all 567 cases). |
| **BANK-24** | `004 1234 5678901` | `TW` | `None` | **(d)** No country marker; TW not in research | **Not covered:** Taiwan is not in `research/bank_rules_research.md`; "Implementation implications" warns bare domestic digits cannot deterministically identify a country. | **Leave alone.** |
| **BANK-34** | `IN IFSC SBIN0001234 12345678901` | `IN` | `None` (no candidates; `letterCount=10 > 8`, so `accountLike=false`) | **(a)/(b)** Missing IFSC detector + overly narrow `accountLike` | **§7 (India):** IFSC is 11 chars: 4 bank letters + `'0'` + 6 alphanumeric branch chars (`[A-Z]{4}0[A-Z0-9]{6}`). | **Fix (High Priority):** (1) Add `IfscPattern` (`\b[A-Z]{4}0[A-Z0-9]{6}\b`) as `HardIdentifier("IN", "IFSC", ...)` (disjoint from BIC, whose pos 5–6 are `[A-Z]{2}`). (2) Widen `accountLike` to `digitCount >= 8 && (letterCount <= 8 || (digitCount > letterCount && !hasNonNameCue && commaCount == 0))` so `prefixCc = "IN"` also fires. |
| **BANK-44** | `001 1234 5678901 2` | `BR` | `None` | **(d)** Bare digits; BR domestic layout not in research | **§11 (Brazil):** Explicitly states no universal domestic 3-digit-bank-code/check-digit layout is established. | **Leave alone.** |
| **BANK-45** | `237 9876 5432109 8` | `BR` | `None` | **(d)** Bare digits; BR domestic layout not in research | **§11 (Brazil):** Same as BANK-44. | **Leave alone.** |
| **BANK-46** | `0070000020000012345678` | `AR` | `None` | **(d)** Bare 22 digits; AR CBU not in research | **Not covered:** Argentina / CBU is not in `research/bank_rules_research.md`. | **Leave alone.** |
| **BANK-47** | `0110123420000098765432` | `AR` | `None` | **(d)** Bare 22 digits; AR CBU not in research | **Not covered:** Argentina / CBU is not in `research/bank_rules_research.md`. | **Leave alone.** |
| **BANK-50** | `CA Transit 12345-001 1234567` | `CA` | `Some(DE)` (`DE/TW/AE/JP/KR: 5.0` from spurious postcode hits on `12345` and `1234567`; `letterCount=9 > 8`, so `accountLike=false`) | **(a)/(b)** Over-strict `accountLike` (`letterCount <= 8`) + missing CA transit pattern | **§4 (Canada):** 5-digit transit + hyphen + 3-digit institution (`\d{5}-\d{3}`) + account number. | **Fix (High Priority):** (1) Widening `accountLike` (`digitCount > letterCount && !hasNonNameCue && commaCount == 0`) enables `prefixCc = "CA"` AND suppresses spurious postcode matches (`12345` -> `DE`). (2) Add CA transit+institution+account pattern `\b\d{5}-\d{3}\s+\d{6,12}\b` (distinguished from BR CEP by trailing account digits). |
| **BANK-56** | `0200000123456` | `KE` | `None` | **(d)** Bare 13 digits; KE not in research | **Not covered:** Kenya is not in `research/bank_rules_research.md`. | **Leave alone.** |
| **BANK-82** | `GE29 NB 0000 0001 0190 4917 53` | `GE` | `None` | **(b)** Over-strict 4-char chunk spacing in `IbanPattern` | **§1 (IBAN countries) & Implementation implications:** Display spaces may vary; normalize/allow variable-length spaced chunks (`GE29 NB ...`) before IBAN prefix check. | **Fix (High Priority):** Update `CountryDetector.IbanPattern` from `(?: ?[A-Z0-9]{4}){2,7}` to `(?: ?[A-Z0-9]{2,4}){2,8}(?: ?[A-Z0-9]{1,3})?` (verified 0 collisions across all 567 cases). |

---

## 5. Priority-Ordered Candidate Improvements

All rules below are derived strictly from `research/bank_rules_research.md`, use general structural rules only (no benchmark-derived bank names, account numbers, or bank codes), and stay strictly within `BankAccountParser.scala` and bank-account signals in `CountryDetector.scala`:

1. **Priority 1 — `CountryDetector.scala`: Fix IBAN spacing, Indian IFSC, US ABA, widened `accountLike` + CA transit, and HK hyphenated patterns**
   - **IBAN spacing (§1):** Relax `IbanPattern` chunk size from `{4}` to `{2,4}` (fixes **BANK-82** in CountryDetection).
   - **Indian IFSC (§7):** Add `IfscPattern` `\b[A-Z]{4}0[A-Z0-9]{6}\b` emitting `HardIdentifier("IN", "IFSC", ...)` (fixes **BANK-34** in CountryDetection).
   - **Widened `accountLike` + CA transit (§4):** Allow `accountLike` when `digitCount >= 8 && (letterCount <= 8 || (digitCount > letterCount && !hasNonNameCue && commaCount == 0))` and add `\b\d{5}-\d{3}\s+\d{6,12}\b` for `CA` (fixes **BANK-50** and reinforces **BANK-34** in CountryDetection).
   - **US ABA routing (§2):** Add 9-digit Fed-prefix + 3-7-1 mod-10 validation in `accountLike` inputs emitting `HardIdentifier("US", "US_ABA", ...)` (fixes **BANK-23** in CountryDetection).
   - **HK hyphenated structure (§9):** Add general structural patterns `3-3-6-3` and `3-(9..12)` for `HK` (fixes **BANK-21** and **BANK-22** in CountryDetection).
   - *Expected CountryDetection gain:* BankAccount 74/86 -> **80/86** (+6), Overall 473/567 -> **479/567**.

2. **Priority 2 — `BankAccountParser.scala`: Fix SG bank/branch code mapping and HK case/length handling**
   - **SG 4-digit bank code (§9):** Fix `SgBankRegex` handler so the 4-digit code goes to `bankCode` (instead of `branch.take(2)`), and for DBS (`upper.contains("DBS")`) set `branchCode` to the first 3 account digits (fixes **BANK-25** and **BANK-26** in WebTest).
   - **HK hyphenated 3-digit bank + 9–12 digit account (§9):** Add general `HK_LOCAL` patterns matching optional `HK` / bank-word prefix + `(\d{3})-(\d{9,12})` (and `3-3-6-3`) when `ccHint.contains("HK")`, avoiding mixed-case `Standard\s+Chartered` failure against `upper` (fixes **BANK-22** in WebTest).
   - *Expected WebTest gain:* 427/447 -> **430/447** (+3).

3. **Priority 3 — `BankAccountParser.scala` & `CountryDetector.scala`: Complete research-backed format coverage (no regressions)**
   - **IBAN Registry additions (§1, §11, §12):** Add `BR` (29 chars, BBAN `8n5n10n1a1c`) and `RU` (33 chars, BBAN `9n5n15c`) to `IbanSpecs`.
   - **NZ local 15/16-digit format (§5):** Add `BB-bbbb-AAAAAAA-SS/SSS` support in `BankAccountParser` (`NZ_LOCAL` when `ccHint.contains("NZ")` or `NZ ` prefix).
   - **MX CLABE 18-digit format (§10):** Add `validateClabeChecksum` (`3,7,1` mod-10 check digit) and `MX_CLABE` parsing in `BankAccountParser` (when `ccHint.contains("MX")` or `CLABE` label + valid check digit), plus `CLABE` + valid 18-digit check-digit detection in `CountryDetector`.
   - **Prefix tolerance in `BankAccountParser`:** Accept optional leading country prefix (`CA`, `US`, `HK`, `SG`) on `CaBankRegex`, `UsAbaRegex`, `SgBankRegex` so direct calls with country-prefixed strings work even without `countryHint`.
   - **Cleanup:** Remove duplicate regex vals (`TwBankRegex2`, `SgBankRegex2`, `BrBankRegex2`, `ArCbuRegex2`, `IdBankRegex2`, `KeBankRegex2`) and duplicate `"QA"` entry in `IbanSpecs`.
