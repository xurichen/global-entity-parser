# WebTest Round 4 — New 60 Test Cases Report

## Summary
- **Total WebTest cases**: 447 (was 387, +60 new)
- **Previously passing**: 368/387 (95.1%)
- **Previously failing**: 19 (17 BANK + PERS-47/48 by-design)
- **New cases passing**: 25/60 (41.7%)
- **New cases failing**: 35/60 (58.3%)
- **New total passing**: 393/447 (87.9%)
- **Old failure set unchanged**: ✅ Confirmed — exactly the same 19 cases

---

## Category Breakdown — New 60 Cases

| Category | IDs | New Cases | Pass | Fail | Pass Rate |
|----------|-----|-----------|------|------|-----------|
| Address | ADDR-80..94 | 15 | 0 | 15 | 0.0% |
| PersonName | PERS-113..132 | 20 | 10 | 10 | 50.0% |
| CompanyName | COMP-166..185 | 20 | 12 | 8 | 60.0% |
| Classification | CLS-66..70 | 5 | 3 | 2 | 60.0% |
| BankAccount | — | 0 | — | — | — |
| **Total** | | **60** | **25** | **35** | **41.7%** |

---

## Per-Case Results & Convention Sources

### Address (ADDR-80..94) — 0/15 Pass
All 15 new address cases fail. They represent underrepresented countries and real-world messy formats (no punctuation, abbreviations) not yet handled by the parser.

| ID | Input | Expected | Convention/Source | Result | Parser Gap |
|----|-------|----------|-------------------|--------|------------|
| ADDR-80 | 123 Rue Mohammed V, 10000 Rabat, Maroc | MA | Poste Maroc standard format | FAIL | No Morocco address template |
| ADDR-81 | 45 Avenue Habib Bourguiba, 1000 Tunis, Tunisie | TN | La Poste Tunisienne format | FAIL | No Tunisia address template |
| ADDR-82 | 789 Corniche Road, PO Box 1234, Muscat 100, Oman | OM | Oman Post (PO Box + postcode) | FAIL | No Oman address template |
| ADDR-83 | Building 45, Al Waab Street, Doha, Qatar | QA | Qatar Post (building + street, no postcode) | FAIL | No Qatar building-level template |
| ADDR-84 | Flat 12, Block 3, Road 1204, Manama 312, Bahrain | BH | Bahrain Post (flat/block/road) | FAIL | No Bahrain address template |
| ADDR-85 | Villa 45, Street 12, Zone 3, Riyadh 12345, Saudi Arabia | SA | Saudi Post (villa/street/zone) | FAIL | No Saudi villa/zone template |
| ADDR-86 | House 78, Lane 5, Sector F-7, Islamabad 44000, Pakistan | PK | Pakistan Post (house/lane/sector) | FAIL | No Pakistan sector/lane template |
| ADDR-87 | Plot 12, Block A, Gulshan-1, Dhaka 1212, Bangladesh | BD | Bangladesh Post (plot/block) | FAIL | No Bangladesh plot/block template |
| ADDR-88 | 123 MAIN ST SPRINGFIELD IL 62701 USA | US | USPS OCR all-caps no-punctuation | FAIL | Parser requires punctuation/commas |
| ADDR-89 | 45 High St London SW1A 1AA UK | GB | Royal Mail compressed format | FAIL | Parser expects comma-separated |
| ADDR-90 | 10 Downing St Westminster London SW1A 2AA | GB | Royal Mail abbreviated "St" + district | FAIL | Parser misses district without comma |
| ADDR-91 | Apt 4B 123 Main St Springfield IL 62701 | US | USPS abbreviation subpremise-first | FAIL | Parser expects street before subpremise |
| ADDR-92 | Blk 123 Ang Mo Kio Ave 3 #01-456 S560123 | SG | Singapore Post compressed HDB (S-prefix postcode) | FAIL | Parser expects spaced postcode |
| ADDR-93 | Unit 1501 Ayala Tower One Ayala Ave Makati 1226 | PH | PhilPost compressed condo format | FAIL | Parser expects punctuation |
| ADDR-94 | Jl Sudirman Kav 52-53 Kebayoran Baru Jakarta 12190 | ID | Pos Indonesia abbreviated no-punctuation | FAIL | Parser expects "Jl." with period |

**Why expectations are correct**: Each case follows the documented postal authority format for its country. The failures expose the parser's lack of templates for 8 countries (MA, TN, OM, QA, BH, SA, PK, BD) and inability to handle real-world OCR/abbreviated forms for US, GB, SG, PH, ID.

---

### PersonName (PERS-113..132) — 10/20 Pass

| ID | Input | Expected | Convention/Source | Result | Parser Gap |
|----|-------|----------|-------------------|--------|------------|
| PERS-113 | Ahmed bin Abdullah | SA | Saudi naming: bin patronymic, no family name | PASS | — |
| PERS-114 | Fatima binti Ahmad | MY | Malay female binti patronymic | PASS | — |
| PERS-115 | Mohamed bin Ismail | SG | Singapore Malay bin patronymic | PASS | — |
| PERS-116 | 王偉明 | CN | Mainland Chinese simplified (Wikipedia common names) | PASS | — |
| PERS-117 | 陳大文 | TW | Traditional Chinese (Taiwan naming) | PASS | — |
| PERS-118 | David Wei-Ming Chen 陳偉明 | HK | Diaspora: English + hyphenated given + Han surname | FAIL | Parser splits Han chars; middleName gets "Chen" |
| PERS-119 | Jennifer Li-Mei Tan | SG | Diaspora: English + hyphenated Chinese given + surname | FAIL | Same: hyphenated given not recognized as single givenName |
| PERS-120 | Michael T. Tanaka | JP | Japanese Western order with middle initial | PASS | — |
| PERS-121 | 김영희 | KR | Korean family-first (female) | PASS | — |
| PERS-122 | Nguyễn Thị Hương | VN | Vietnamese female with Thị (Wikipedia naming) | PASS | — |
| PERS-123 | Trần Quang Minh | VN | Vietnamese male (Wikipedia naming) | PASS | — |
| PERS-124 | Abdul Rahman bin Mohamed | BN | Brunei Malay bin patronymic | PASS | — |
| PERS-125 | Siti Nurhaliza | MY | Malaysian mononym-style (no family name) | FAIL | Parsed as Western givenName="Nurhaliza" familyName="Siti" |
| PERS-126 | LEE KUAN YEW | SG | ALL-CAPS diaspora surname-first | FAIL | Case-sensitive; parsed as Western "LEE" given, "KUAN YEW" family |
| PERS-127 | CHAN TAI MAN | HK | ALL-CAPS HK Cantonese surname-first | FAIL | Same case-sensitivity issue |
| PERS-128 | Tan Ah Kow @ Tan Aik Kow | SG | Singapore NRIC alias (@) convention | FAIL | Parser treats "@" as noise; picks first name only |
| PERS-129 | O'Neill | IE | Irish surname with apostrophe | FAIL | Single token → flagged as mononym (Indonesian heuristic) |
| PERS-130 | Smith-Jones | GB | British hyphenated double-barrelled surname | FAIL | Single token → flagged as mononym |
| PERS-131 | van der Waals | NL | Dutch multi-part surname with particles | FAIL | Particles "van der" not recognized; split across given/family |
| PERS-132 | de la Cruz | PH | Filipino Spanish compound surname | FAIL | Particles "de la" split; "Cruz" becomes familyName |

**Why expectations are correct**: Each case follows documented naming conventions (Wikipedia "Personal name", country-specific civil registry patterns). Failures expose: (1) diaspora Chinese hyphenated given name handling, (2) ALL-CAPS case sensitivity, (3) alias "@" parsing, (4) single-token Western names misclassified as Indonesian mononyms, (5) European particle surnames (van der, de la) not recognized.

---

### CompanyName (COMP-166..185) — 12/20 Pass

| ID | Input | Expected | Convention/Source | Result | Parser Gap |
|----|-------|----------|-------------------|--------|------------|
| COMP-166 | PT Astra International Tbk | ID | IDX PT prefix + Tbk listing marker | PASS | — |
| COMP-167 | CV Mitra Sejahtera | ID | Indonesian Commercial Code CV prefix | PASS | — |
| COMP-168 | UD Berkah Jaya | ID | Indonesian UD (sole proprietorship) prefix | PASS | — |
| COMP-169 | Koperasi Simpan Pinjam Sejahtera | ID | Indonesian Cooperative Law Koperasi | FAIL | "Koperasi" not in legal-form dictionary |
| COMP-170 | Yayasan Pendidikan Anak Bangsa | ID | Indonesian Foundation Law Yayasan | FAIL | "Yayasan" not in legal-form dictionary |
| COMP-171 | Nokia Oyj | FI | Finnish Trade Register Oyj (public company) | FAIL | "Oyj" not recognized |
| COMP-172 | Volvo AB | SE | Swedish Companies Registration AB | FAIL | "AB" not recognized |
| COMP-173 | Maersk A/S | DK | Danish Business Authority A/S | FAIL | "A/S" not recognized |
| COMP-174 | Equinor ASA | NO | Norwegian Register ASA | FAIL | "ASA" not recognized |
| COMP-175 | Banco de Crédito del Perú S.A. | PE | Peruvian SUNARP S.A. | PASS | — |
| COMP-176 | Grupo Aval Acciones y Valores S.A. | CO | Colombian Chamber of Commerce S.A. | PASS | — |
| COMP-177 | Empresas CMPC S.A. | CL | Chilean Companies Registry S.A. | PASS | — |
| COMP-178 | DLocal S.R.L. | UY | Uruguayan National Registry S.R.L. | PASS | — |
| COMP-179 | Globant S.A. | AR | Argentine IGJ S.A. (tech) | PASS | — |
| COMP-180 | Nubank S.A. | BR | Brazilian Junta Comercial S.A. | PASS | — |
| COMP-181 | Emirates NBD PJSC | AE | UAE SCA PJSC | PASS | — |
| COMP-182 | Saudi Telecom Company JSC | SA | Saudi Ministry of Commerce JSC | FAIL | Mis-parsed as "CTCP" (Vietnamese) |
| COMP-183 | Qatar National Bank QPSC | QA | Qatar Commercial Companies Law QPSC | PASS | — |
| COMP-184 | Kuwait Finance House KSCP | KW | Kuwait Ministry of Commerce KSCP | FAIL | "KSCP" not recognized |
| COMP-185 | BVI Business Ltd. | VG | BVI Business Companies Act Ltd | PASS | — |

**Why expectations are correct**: Each legal form is from the official national registry or commercial code. Failures expose missing legal-form dictionary entries for: Indonesian Koperasi/Yayasan, Nordic forms (Oyj, AB, A/S, ASA), Saudi JSC (collision with Vietnamese CTCP), Kuwait KSCP.

---

### Classification (CLS-66..70) — 3/5 Pass

| ID | Input | Expected | Convention/Source | Result | Parser Gap |
|----|-------|----------|-------------------|--------|------------|
| CLS-66 | Wang Wei Consulting | CN | Chinese person-name + trade → Sole Trader | PASS | — |
| CLS-67 | Smith & Associates Ltd | GB | Surname + legal form → Company (not sole trader) | PASS | — |
| CLS-68 | Zhang Wei 123 Main St San Francisco CA | US | Diaspora Chinese name + address → Individual | FAIL | Classified as sole_trader_or_unknown (no legal form) |
| CLS-69 | PT Astra International Tbk | ID | Indonesian PT Tbk + address → Company high conf | PASS | — |
| CLS-70 | Apple Inc. 1 Infinite Loop Cupertino | US | US Inc + address → Company high conf | FAIL | Classified as sole_trader_or_unknown (address parsed as trade) |

**Why expectations are correct**: CLS-68/70 test category boundaries — person-like strings with addresses should be Individual/Company respectively, not Sole Trader. The parser's Sole Trader heuristic triggers on "name + address" without legal form, but here the name is clearly a person (CLS-68) or has a legal form (CLS-70 "Inc.") that should override.

---

## Country Detection — Enlarged Set (567 cases)

| Metric | Baseline (Stage 1) | +Adjudication (Stage 2) | Delta |
|--------|-------------------|------------------------|-------|
| **Overall** | 68.1% (386/567) | 68.1% (386/567) | +0.0% |
| Address | 100.0% (94/94) | 100.0% (94/94) | +0.0% |
| BankAccount | 86.0% (74/86) | 86.0% (74/86) | +0.0% |
| Classification | 88.6% (62/70) | 88.6% (62/70) | +0.0% |
| CompanyName | 55.1% (102/185) | 55.1% (102/185) | +0.0% |
| PersonName | 40.9% (54/132) | 40.9% (54/132) | +0.0% |

**Ambiguity Groups** (no change from adjudication — simulated Gemma not adding signal):
- id_my (ID vs MY): 88.0%
- ar_sa_ae_qa_kw_eg (Arabic): 85.7%
- other: 71.3%
- zh_cn_hk_mo_tw_sg (Chinese): 65.4%
- en_us_gb_au_ca_sg (English): 62.4%
- pt_br (Portuguese): 61.1%
- es_mx_ar (Spanish): 32.6%

---

## Dropped Cases (Uncertain Expectations)

None — all 60 planned cases were written with documented convention sources.

---

## Verification Checklist

- [x] 60 new cases added to WebTestEvaluation.scala
- [x] 60 new cases mirrored to benchmark.jsonl (507 → 567 lines)
- [x] 60 new cases added to CountryDetectionEvaluation.scala testCases
- [x] Original 387 WebTest cases behavior unchanged (368 pass, 19 fail — same set)
- [x] No parser code modified (tests only)
- [x] Compilation successful (warnings only)
- [x] WebTestEvaluation runs: 393/447 pass
- [x] CountryDetectionEvaluation runs: 567 cases, 68.1% overall

---

*Generated 2026-11-28 — Round 4 WebTest Expansion*