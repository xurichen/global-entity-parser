# Bank Account Test Failure Analysis

**Date:** 2026-11-28  
**WebTestEvaluation Summary:** Passed = 368/387 (95.1%), Failed = 19  
**Bank Account Failures:** 17 cases (BANK-21, 22, 24, 25, 26, 36, 38, 39, 40, 42, 43, 44, 45, 46, 47, 53, 56)  
**Non-Bank Failures:** PERS-47, PERS-48 (by-design deferrals to LLM fallback)

---

## Failure Data

| Case | Input | Expected Country | Parser Output Key | Confidence | Warning |
|------|-------|------------------|-------------------|------------|---------|
| BANK-21 | HSBC 004-123-456789-001 | HK | `BANK\|HK_LOCAL\|HK\|004123456789001` | 0.90 | — |
| BANK-22 | Standard Chartered 036-876543210 | HK | `BANK\|UNKNOWN\|HK\|STANDARDCHARTERED036876543210` | 0.25 | Unrecognized bank account / routing format |
| BANK-24 | 004 1234 5678901 | TW | `BANK\|TW_LOCAL\|TW\|00412345678901` | 0.90 | — |
| BANK-25 | DBS 7171 1234567 | SG | `BANK\|SG_LOCAL\|SG\|71711234567` | 0.90 | — |
| BANK-26 | OCBC 7339 9876543210 | SG | `BANK\|SG_LOCAL\|SG\|73399876543210` | 0.90 | — |
| BANK-36 | AE07 0331 2345 6789 0123 456 | AE | `BANK\|IBAN\|AE\|AE070331234567890123456` | 0.99 | — |
| BANK-38 | QA58 DOHB 0000 1234 5678 90AB CDEF | QA | `BANK\|IBAN\|QA\|QA58DOHB00001234567890ABCDEF` | 0.25 | IBAN length 28 does not match QA standard (29) |
| BANK-39 | KW81 CBKU 0000 0000 1234 5678 9012 34 | KW | `BANK\|IBAN\|KW\|KW81CBKU0000000012345678901234` | 0.25 | IBAN failed ISO 7064 Mod-97-10 check digit validation |
| BANK-40 | PT50 0002 0123 1234 5678 9015 4 | PT | `BANK\|IBAN\|PT\|PT50000201231234567890154` | 0.99 | — |
| BANK-42 | EG80 0002 0001 2345 6789 0123 4567 89 | EG | `BANK\|IBAN\|EG\|EG8000020001234567890123456789` | 0.25 | IBAN length 30 does not match EG standard (29) |
| BANK-43 | MA64 0011 2233 4455 6677 8899 1234 | MA | `BANK\|IBAN\|MA\|MA64001122334455667788991234` | 0.25 | IBAN failed ISO 7064 Mod-97-10 check digit validation |
| BANK-44 | 001 1234 5678901 2 | BR | `BANK\|UNKNOWN\|BR\|001123456789012` | 0.25 | Unrecognized bank account / routing format |
| BANK-45 | 237 9876 5432109 8 | BR | `BANK\|UNKNOWN\|BR\|237987654321098` | 0.25 | Unrecognized bank account / routing format |
| BANK-46 | 0070000020000012345678 | AR | `BANK\|AR_CBU\|AR\|0070000020000012345678` | 0.90 | — |
| BANK-47 | 0110123420000098765432 | AR | `BANK\|AR_CBU\|AR\|0110123420000098765432` | 0.90 | — |
| BANK-53 | BRINIDJA 1234567890 | ID | `BANK\|ID_SWIFT_ACCOUNT\|ID\|BRINIDJA1234567890` | 0.90 | — |
| BANK-56 | 0200000123456 | KE | `BANK\|KE_LOCAL\|KE\|0200000123456` | 0.90 | — |

---

## Failure Mode Groups

### Group 1: IBAN Length Mismatch vs Country Standard (2 cases)
**Cases:** BANK-38 (QA), BANK-42 (EG)

- **BANK-38 (QA):** Input IBAN is 28 characters; Qatar standard requires 29. Parser detects IBAN structure and country (QA) correctly but flags length mismatch. Confidence reduced to 0.25.
- **BANK-42 (EG):** Input IBAN is 30 characters; Egypt standard requires 29. Parser detects IBAN structure and country (EG) correctly but flags length mismatch. Confidence reduced to 0.25.

**Root cause:** Test data contains IBANs with incorrect lengths for their country codes. The parser correctly validates length against the ISO 13616 registry.

**Rule needed:** Owner must decide whether to (a) reject these as invalid, (b) accept with warning, or (c) correct the test data. If the test expects these to pass, the parser's length table for QA/EG would need adjustment—but only if the test IBANs represent real variants.

---

### Group 2: IBAN Mod-97 Check Digit Failure (2 cases)
**Cases:** BANK-39 (KW), BANK-43 (MA)

- **BANK-39 (KW):** Kuwait IBAN fails ISO 7064 Mod-97-10 validation. Parser detects country (KW) and structure but check digit invalid. Confidence 0.25.
- **BANK-43 (MA):** Morocco IBAN fails ISO 7064 Mod-97-10 validation. Parser detects country (MA) and structure but check digit invalid. Confidence 0.25.

**Root cause:** Test IBANs have invalid check digits (likely intentionally corrupted or placeholder data).

**Rule needed:** Owner must decide handling for invalid check digits: strict rejection (current behavior with low confidence) vs. lenient parsing for test/placeholder data. If these should pass, a "test mode" or checksum-override flag would be needed.

---

### Group 3: Local Format Parsed but Key Structure Mismatches Expected (10 cases)
**Cases:** BANK-21 (HK), BANK-24 (TW), BANK-25 (SG), BANK-26 (SG), BANK-36 (AE), BANK-40 (PT), BANK-46 (AR), BANK-47 (AR), BANK-53 (ID), BANK-56 (KE)

| Case | Format Type | Parser Key Prefix | Notes |
|------|-------------|-------------------|-------|
| BANK-21 | HK HSBC local | `HK_LOCAL` | Bank name + branch + account |
| BANK-24 | TW local | `TW_LOCAL` | Bank code + account |
| BANK-25 | SG DBS local | `SG_LOCAL` | Bank/branch + account |
| BANK-26 | SG OCBC local | `SG_LOCAL` | Bank/branch + account |
| BANK-36 | AE IBAN | `IBAN` | Valid IBAN, correct length/check |
| BANK-40 | PT IBAN | `IBAN` | Valid IBAN, correct length/check |
| BANK-46 | AR CBU | `AR_CBU` | 22-digit CBU (Clave Bancaria Uniforme) |
| BANK-47 | AR CBU | `AR_CBU` | 22-digit CBU |
| BANK-53 | ID SWIFT+account | `ID_SWIFT_ACCOUNT` | BIC + account number |
| BANK-56 | KE local | `KE_LOCAL` | 13-digit local account |

**Root cause:** The parser correctly identifies the country and extracts a normalized account number, but the **key format** (the pipe-delimited identifier `BANK|TYPE|CC|NORMALIZED`) differs from what the test expects. For example, the test may expect `BANK|HK|HSBC|004123456789001` but the parser produces `BANK|HK_LOCAL|HK|004123456789001`.

All 10 cases have **high confidence (0.90–0.99)** and **correct country detection**. The failure is purely in the key schema/normalization layer.

**Rule needed:** For each format, the owner must supply the **expected key template**:
- Which type token to use (e.g., `HK_LOCAL` vs `HK_HSBC` vs `HK`)
- Whether to include bank identifier in the key
- Normalization rules (spacing, separators, zero-padding)

Example for HK HSBC: `BANK|HK|HSBC|{branch}{account}` instead of `BANK|HK_LOCAL|HK|{branch}{account}`.

---

### Group 4: Unrecognized Format (3 cases)
**Cases:** BANK-22 (HK), BANK-44 (BR), BANK-45 (BR)

- **BANK-22 (HK):** "Standard Chartered 036-876543210" — Parser falls back to `UNKNOWN` with HK country inferred from bank name. Confidence 0.25.
- **BANK-44 (BR):** "001 1234 5678901 2" — Brazilian format (bank-branch-account-check) not recognized. Confidence 0.25.
- **BANK-45 (BR):** "237 9876 5432109 8" — Same Brazilian format, different bank code. Confidence 0.25.

**Root cause:** No parser rules exist for these specific local formats:
- Standard Chartered Hong Kong format (distinct from HSBC)
- Brazilian CMC7 / COMPE format (3-digit bank, 4-digit branch, account, check digit)

**Rule needed:** Owner must supply parsing rules for:
1. **HK Standard Chartered:** Regex for `Standard Chartered \d{3}-\d{9,10}` → extract branch (3 digits) + account (9–10 digits)
2. **BR COMPE/CMC7:** Regex for `\d{3} \d{4} \d{7,11} \d` → extract bank (3), branch (4), account (variable), check digit (1); normalize to standard Brazilian key format

---

## Summary: Rules Required by Group

| Group | Cases | Rule Type Needed |
|-------|-------|------------------|
| 1. IBAN Length Mismatch | 2 | Policy decision: strict vs. lenient length validation; possible registry update for QA/EG |
| 2. IBAN Check Digit Failure | 2 | Policy decision: strict vs. lenient checksum; test-mode override |
| 3. Key Schema Mismatch | 10 | Key template specification per format (type token, bank inclusion, normalization) |
| 4. Unrecognized Format | 3 | New parser rules: regex + extraction + normalization for HK Standard Chartered, BR COMPE |

**Total:** 17 cases → 4 distinct rule categories.

**Note:** The 10 cases in Group 3 already have correct country detection and high confidence. Fixing them requires only key-format alignment, not new detection logic. Groups 1 and 2 are data-quality questions for the owner. Group 4 requires new format rules.