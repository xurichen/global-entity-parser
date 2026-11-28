# Round 6 Log: Company Legal-Form Coverage Expansion

## Changes Made

### CompanyNameParser.scala — Added missing legal forms (8 rules)

| Legal Form | Country | Position | Pattern | Convention |
|------------|---------|----------|---------|------------|
| Koperasi | ID | Prefix | `^Koperasi\s+` | Indonesian Cooperative Law — legal form precedes name |
| Yayasan | ID | Prefix | `^Yayasan\s+` | Indonesian Foundation Law — legal form precedes name |
| Oyj | FI | Suffix | `,?\s+Oyj$` | Finnish Trade Register (Julkinen osakeyhtiö) |
| AB | SE | Suffix | `,?\s+AB$` | Swedish Companies Registration (Aktiebolag) |
| A/S | DK | Suffix | `,?\s+A/S$` | Danish Business Authority (Aktieselskab) |
| ASA | NO | Suffix | `,?\s+ASA$` | Norwegian Register (Allmennaksjeselskap) |
| AS | NO | Suffix | `,?\s+AS$` | Norwegian private limited (Aksjeselskap) |
| KSCP | KW | Suffix | `,?\s+KSCP$` | Kuwait Ministry of Commerce (Kuwaiti Shareholding Company Public) |
| KSC | KW | Suffix | `,?\s+KSC$` | Kuwait Ministry of Commerce (Kuwaiti Shareholding Company Closed) |
| WLL | KW | Suffix | `,?\s+WLL$` | Kuwait (With Limited Liability) |
| JSC | SA | Suffix | `,?\s+JSC$` | Saudi Ministry of Commerce (Joint Stock Company) |
| LLC | SA | Suffix | `,?\s+LLC$` | Saudi (Limited Liability Company) |

**Convention applied**: Indonesia legal forms are prefixes (PT, CV, UD, Koperasi, Yayasan all precede the name). Nordic forms are suffixes. MENA forms are suffixes. Saudi JSC added alongside existing Vietnamese CTCP mapping for JSC suffix — country context disambiguates at parse time.

### CountryDetector.scala — Strengthened company-country signals

1. **IdAnchor**: Added `koperasi\s+` and `yayasan\s+` patterns for Indonesian cooperative/foundation detection.
2. **Nordic anchors**: Added AB (SE), ASA (NO), A/S (DK), OYJ (FI) to country anchors.
3. **LegalFormPatterns**: Added entries for ID (Koperasi, Yayasan), FI (OYJ), SE (AB), DK (A/S), NO (ASA, AS), KW (KSCP, KSC, WLL).
4. **SimpleDiscriminatorPatterns**: Added discriminators for KW (kscp/ksc/wll), FI (oyj), SE (ab), DK (a/s), NO (asa/as) to boost tier-2 scoring.

## Results

### WebTest (CompanyName category)

| Metric | Before | After | Delta |
|--------|--------|-------|-------|
| COMP-169 (Koperasi) | FAIL | PASS | Fixed |
| COMP-170 (Yayasan) | FAIL | PASS | Fixed |
| COMP-171 (Oyj) | FAIL | PASS | Fixed |
| COMP-172 (AB) | FAIL | PASS | Fixed |
| COMP-173 (A/S) | FAIL | PASS | Fixed |
| COMP-174 (ASA) | FAIL | PASS | Fixed |
| COMP-182 (Saudi JSC) | FAIL (misparsed as CTCP) | PASS | Fixed |
| COMP-184 (KSCP) | FAIL | PASS | Fixed |
| **CompanyName passed** | 147/155 | **155/155** | **+8** |
| **WebTest total** | 407/447 | **415/447** | **+8** (92.8%) |

### Country Detection (567 cases)

| Metric | Before | After | Delta |
|--------|--------|-------|-------|
| Overall | 68.1% (386/567) | **69.8% (396/567)** | **+1.7%** |
| CompanyName category | 55.1% (102/185) | **60.5% (112/185)** | **+5.4%** |
| id_my group | 88.0% | **96.0%** | **+8.0%** |
| other group | 71.3% | **74.4%** | **+3.1%** |
| ar_sa_ae_qa_kw_eg | 85.7% | 85.7% | +0.0% |

### Round-4 COMP Failures Now Passing

All 8 round-4 CompanyName failures now pass:
- COMP-169: Indonesian Koperasi
- COMP-170: Indonesian Yayasan
- COMP-171: Finnish Oyj
- COMP-172: Swedish AB
- COMP-173: Danish A/S
- COMP-174: Norwegian ASA
- COMP-182: Saudi JSC (was misparsed as Vietnamese CTCP)
- COMP-184: Kuwait KSCP

### Cases Not Fixed (by design — not in scope)

| Category | Cases | Reason |
|----------|-------|--------|
| Address | ADDR-94 | Indonesian no-punctuation OCR format — parser requires punctuation |
| PersonName | PERS-118..132 (10) | Diaspora/ALL-CAPS/particle/alias edge cases — out of scope |
| PersonName | PERS-47,48 | South Asian naming ambiguity — documented as untouchable |
| BankAccount | 17 cases | Local formats / IBAN check-digit issues — not touched per constraints |
| Classification | CLS-68, CLS-70 | Person+address vs Company+address boundary — out of scope |

### Verification

- Original 387 baseline: **exactly 19 known failures unchanged** (17 BANK + PERS-47/48)
- No regressions in any previously passing test
- All 8 round-4 CompanyName gaps resolved
- Hong Kong / Taiwan / Macao rule preserved (no changes to CN evidence logic)