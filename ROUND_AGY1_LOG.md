# ROUND AGY1 LOG — Country Detection (Legal-Form Morphology & Boundary Hygiene)

## 1. Summary

This round implemented **Candidate 1** from [ANALYSIS.md](ANALYSIS.md): general legal-form morphology, regex word-boundary/lookahead hygiene, anchor false-positive removal, and company-vs-person discriminator gating in `src/main/scala/com/entityparser/parsers/CountryDetector.scala`.

- **Country detection overall:** `426 / 567 (75.1%)` → **`452 / 567 (79.7%)`** (**+26**, +4.6 pp)
- **CompanyName:** `115 / 185 (62.2%)` → **`141 / 185 (76.2%)`** (**+26**, +14.0 pp)
- **PersonName:** `80 / 132 (60.6%)` → **`80 / 132 (60.6%)`** (0 net change; 0 regressions)
- **WebTest:** `427 / 447 (95.5%)` → **`427 / 447 (95.5%)`** (identical 20 blocked failures: `ADDR-94`, `PERS-47`, `PERS-48`, 17 `BANK-*`)
- **HardCase:** Rules-Only `9 / 10 (90.0%)`, Rules+Gemma `10 / 10 (100.0%)` (unchanged, Part 1 all PASS)

---

## 2. Baseline vs. After Numbers

### CountryDetectionEvaluation (567 cases, Stage 1 and Stage 1+Stage 2)

| Category / Metric | Baseline | After | Delta |
|---|---|---|---|
| **Overall** | **426 / 567 (75.1%)** | **452 / 567 (79.7%)** | **+26 (+4.6%)** |
| Address | 94 / 94 (100.0%) | 94 / 94 (100.0%) | 0 |
| PersonName | 80 / 132 (60.6%) | 80 / 132 (60.6%) | 0 |
| CompanyName | 115 / 185 (62.2%) | **141 / 185 (76.2%)** | **+26 (+14.0%)** |
| BankAccount | 74 / 86 (86.0%) | 74 / 86 (86.0%) | 0 |
| Classification | 63 / 70 (90.0%) | 63 / 70 (90.0%) | 0 |

### Ambiguity Groups

| Group | Baseline | After | Delta | Count |
|---|---|---|---|---|
| `id_my` | 96.0% | **98.0%** | +2.0% | 50 |
| `es_mx_ar` | 39.5% | **46.5%** | +7.0% | 43 |
| `en_us_gb_au_ca_sg` | 66.1% | **68.8%** | +2.7% | 109 |
| `pt_br` | 66.7% | **77.8%** | +11.1% | 36 |
| `ar_sa_ae_qa_kw_eg` | 89.3% | **96.4%** | +7.1% | 56 |
| `zh_cn_hk_mo_tw_sg` | 70.5% | 70.5% | 0.0% | 78 |
| `other` | 82.1% | **87.7%** | +5.6% | 195 |

### Other Suites

- **WebTestEvaluation:** `427 / 447 (95.5%)` before and after; identical 20 failures (`ADDR-94`, `PERS-47`, `PERS-48`, `BANK-21`, `BANK-22`, `BANK-24`, `BANK-25`, `BANK-26`, `BANK-36`, `BANK-38`, `BANK-39`, `BANK-40`, `BANK-42`, `BANK-43`, `BANK-44`, `BANK-45`, `BANK-46`, `BANK-47`, `BANK-53`, `BANK-56`).
- **HardCaseEvaluation:** Part 1 all PASS; Part 2 Rules-Only `9/10 (90.0%)`, Rules+Gemma `10/10 (100.0%)` before and after.

---

## 3. Files Changed

- `src/main/scala/com/entityparser/parsers/CountryDetector.scala` (only source file modified)
- `ANALYSIS.md` (round analysis document)
- `ROUND_AGY1_LOG.md` (this log)

No edits to `BankAccountParser.scala`, `src/main/scala/com/entityparser/eval/*`, or any test/benchmark data.

---

## 4. What the Change Does

All changes are strictly general legal-form, boundary, and gating rules (zero benchmark person or company names):

1. **Fixed broken `\b` escapes in `LegalFormPatterns` (`ID` and `DE`):**
   - Replaced single-backslash `\b` (compiled as ASCII backspace `\u0008`) with `\\b` on `Tbk`, `Persero`, `CV`, `GmbH`, `AG`, `KG`, `OHG`, `SE`, `UG`, so Indonesian and German legal-form patterns actually match.
2. **Word boundaries, negative lookaheads, and case sensitivity in `LegalFormPatterns`:**
   - Added `\b` and negative lookaheads (`(?![A-Za-z.])` / `(?<!P)\bJSC\b`) so:
     - `AS` (`NO`) does not match inside `BASF`, `ASML`, `CASTRO`.
     - `SA` (`BR`/`PT`/`AR`/`FR`/`MA`) does not match inside `SAP`, `SAB`, `SANTOS`.
     - `AB` (`SE`) does not match inside `SAB`.
     - `S.A.` (`ES` etc.) does not match prefixes of `S.A.E.` (`EG`), `S.A.R.L.` (`FR`/`MA`), or `S.A.B.` (`MX`).
     - `JSC` (`SA`) does not match inside `PJSC` (`AE`).
   - Added `(?i)` to multi-character/dotted forms (`Limited`, `Ltd.`, `Inc.`, `Corp.`, `Tbk`, `Oyj`, `S.p.A.`, `S.A.E.`, `S.A.R.L.`, `A.Ş.`, etc.) while keeping bare 2-letter acronyms (`SA`, `SE`, `AG`, `AB`, `AS`, `NV`, `BV`, `KK`, `GK`) uppercase-constrained.
3. **Added missing standard & dot-optional legal-form morphology:**
   - `US`: `\bCorporation\b`, `\bIncorporated\b`, `&\s*Co\.?`
   - `NL`: `\bN\.?V\.?`, `\bB\.?V\.?` (dot-optional)
   - `IT`: `\bS\.?p\.?A\.?` (dot-optional)
   - `AR`: `\bS\.?R\.?L\.?` (dot-optional)
   - `MX`: `\bS\.?A\.?B\.?\s*de\s*C\.?V\.?` (dot-optional)
   - `TR`: `\bA\.?[SŞ]\.?`, `\bLtd\.?\s*[SŞ]ti\.?` (Turkish `Ş`)
   - `JP`: `\bKK\b`, `\bGK\b` (romaji forms)
   - `FR`, `MA`: `\bS\.?A\.?R\.?L\.?` (dotted form) and `S\.?A\.?` for `MA`
   - `CH`: `\bAG\b`
   - `IM`: `\bP\.?L\.?C\.?`
4. **Removed over-broad `GeoAnchor` and `CompanyDiscriminatorPatterns` self-collisions:**
   - Removed bare `\bSE\b` from `SeAnchor` (pan-European `SE` is not Sweden-specific).
   - Removed case-insensitive bare `\bLA\b`, `\bCO\b`, `\bNG\b` from `LaAnchor`, `CoAnchor`, `NgAnchor` (which false-fired on `"de la"`, `"& Co."`, and surname `"Ng"`).
   - Replaced `lower.contains("usa")` with word-bounded `\busa\b` (preventing `"Sousa"` from matching `US`).
   - Removed `\bs\.a\.` from `EsAnchor` and `\bsrl\b` from `ItAnchor` (preventing double-counting `ES` `7.0` over `MA`/`BR`/`AR`/`CO`/`CL`/`EG` and `IT` over `AR` `SRL`).
   - Removed bare `sa` from `CompanyDiscriminatorPatterns("MA")` (which had forced all bare `SA` companies in `FR`/`ES`/`PT`/`BR`/`AR`/`CH` to `MA`) and moved Portuguese `dos`/`das` from `CompanyDiscriminatorPatterns("PT")` to `PersonNameDiscriminatorPatterns("PT")` (so `SAB de CV` no longer triggers `PT` `de`, while Portuguese person names with `dos`/`das` retain `PT` advantage).
5. **Company-vs-person discriminator gating:**
   - Gated `PersonNameDiscriminatorPatterns` on `isNameLike && !hasLegalFormHit` so person-name rules (`Ferrari`, `Traveloka`, `Apple`, `Google`) do not misfire on 2–5 word company names.

---

## 5. Observed Gains & Regressions

- **Regressions:** **0** across all 567 `CountryDetectionEvaluation` cases, all 447 `WebTestEvaluation` cases, and all `HardCaseEvaluation` checks (verified case-by-case diff: 0 cases flipped from pass to fail).
- **Fixed cases (26 CompanyName cases):**
  - `DE` (`SE`): `COMP-03` (`BASF SE`), `COMP-07` (`Allianz SE`), `COMP-08` (`SAP SE`)
  - `US` (`Corporation`, `& Co.`): `COMP-52` (`Microsoft Corporation`), `COMP-57` (`NVIDIA Corporation`), `COMP-59` (`JPMorgan Chase & Co.`)
  - `NL` (`NV`): `COMP-76` (`Ferrari NV`), `COMP-77` (`Philips NV`), `COMP-78` (`ASML Holding NV`)
  - `IT` (`SpA`): `COMP-75` (`Eni SpA`)
  - `BR` (`SA`, `S.A.`): `COMP-83` (`Petrobras SA`), `COMP-85` (`Itaú Unibanco SA`), `COMP-150` (`Nubank S.A.`), `COMP-180` (`Nubank S.A.`)
  - `MX` (`SAB de CV`): `COMP-86` (`América Móvil SAB de CV`), `COMP-87` (`Cemex SAB de CV`)
  - `AR` (`SRL`): `COMP-88` (`MercadoLibre SRL`)
  - `TR` (`A.Ş.`): `COMP-97` (`Turkish Airlines A.Ş.`)
  - `ID` (`Tbk`): `COMP-115` (`Traveloka Tbk`)
  - `JP` (`KK`, `GK`): `COMP-126` (`SoftBank Group KK`), `COMP-127` (`DMM.com GK`)
  - `EG` (`S.A.E.`): `COMP-131` (`Commercial International Bank S.A.E.`), `COMP-132` (`Orascom Construction S.A.E.`)
  - `MA` (`S.A.`, `S.A.R.L.`): `COMP-134` (`Maroc Telecom S.A.`), `COMP-135` (`LabelVie S.A.R.L.`)
  - `IM` (`PLC`): `COMP-159` (`Isle of Man Holdings PLC`)

*(Note on `BR` `SA`/`S.A.` ties: after removing the artificial `ES` `S.A.` double-count and `MA` bare `sa` override, `BR` wins exact `4.0` ties among `BR`/`FR`/`PT`/`AR`/`MA` on bare `SA`/`S.A.` by candidate ordering, fixing 4 `BR` cases with 0 regressions; disambiguating bare `SA` across `FR`/`ES`/`PT`/`BR`/`AR`/`CL`/`CO` without external context remains a Stage-2 LLM task.)*
