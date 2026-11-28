# NEW_TEST_DATA_ROUND3.md

## Round 3 Country Detection Test Data Expansion

**Date:** 2026-11-28  
**Original benchmark:** 387 cases (frozen at `benchmark_v1_387.jsonl`)  
**New cases added:** 120  
**Total after expansion:** 507 cases

---

## (a) Distribution Table of the 120 New Cases

### By Category × Region

| Category | Sub-target | Count | Regions Covered |
|----------|------------|-------|-----------------|
| **PERS** (PersonName) | ES/MX/AR group | 12 | ES (5), MX (5), AR (2) |
|  | PT vs BR | 10 | PT (5), BR (5) |
|  | CN/HK/TW/SG (romanization variants) | 10 | CN (3), HK (3), SG (3), TW (1) |
|  | US/GB/AU/CA/SG English | 8 | US (3), GB (1), IE (1), CA (1), NZ (1), AU (1) |
| **COMP** (CompanyName) | Indonesia legal forms | 5 | ID |
|  | Nordics legal forms | 4 | FI, SE, DK, NO |
|  | Latin America legal forms | 6 | PE, CO, CL, UY, AR, BR |
|  | MENA legal forms | 4 | AE, SA, QA, KW |
|  | Small territories (VG, KY, JE, GG, IM, GI, BM) | 7 | VG, KY, JE, GG, IM, GI, BM |
|  | Sub-Saharan Africa legal forms | 2 | NG, KE |
|  | Transliterated/truncated real-world forms | 2 | RU |
| **ADDR** (Address) | Large-to-small ordering (East Asian) | 5 | JP, KR, CN, TW, HK |
|  | Underrepresented countries postal formats | 8 | MA, TN, OM, QA, BH, SA, PK, BD |
|  | Messy real-world forms | 7 | US (3), GB (2), SG, PH, ID |
| **BANK** (BankAccount) | IBAN countries not in original 71 | 11 | AD, AL, AZ, BG, CR, CY, CZ, DO, EE, FO, GE |
|  | Space-grouped IBAN variants | 4 | DE, NL, GB, FR |
| **CLS** (Classification) | Company name looks like person | 4 | US (3), MX (1) |
|  | Address-like company names | 3 | US (2), GB (1) |
|  | Bank-like strings (not accounts) | 4 | US (2), GB (1), DE (1) |
|  | Person name with company suffix | 4 | CA, ES, PT, IN |

### Category Totals

| Category | New Cases | Cumulative Total |
|----------|-----------|------------------|
| Address (ADDR) | 20 | 79 |
| PersonName (PERS) | 40 | 112 |
| BankAccount (BANK) | 15 | 86 |
| CompanyName (COMP) | 30 | 165 |
| Classification (CLS) | 15 | 65 |
| **TOTAL** | **120** | **507** |

### ID Sequence Continuation

- ADDR: 60–79 (was 1–59)
- BANK: 72–86 (was 1–71)
- CLS: 51–65 (was 1–50)
- COMP: 136–165 (was 1–135)
- PERS: 73–112 (was 1–72)

---

## (b) Justification for Each New Case

### PERS (PersonName) — 40 cases

| ID | Input | Expected | Signal/Convention | Ambiguous |
|----|-------|----------|-------------------|-----------|
| PERS-73 | María del Carmen Rodríguez García | ES | Double surname (paternal+maternal), particle 'del' | |
| PERS-74 | Juan Carlos Pérez López | MX | Compound given name + double surname | |
| PERS-75 | Ana Sofía Fernández de la Vega | ES | Compound given name + surname with particle 'de la' | |
| PERS-76 | Carlos Alberto Gómez Martínez | AR | Compound given name + double surname | |
| PERS-77 | Isabel María González Sánchez | MX | Compound given name + double surname | |
| PERS-78 | José Antonio Hernández Díaz | ES | Compound given name 'José Antonio' + double surname | |
| PERS-79 | Luis Miguel Torres Ramírez | MX | Compound given name 'Luis Miguel' + double surname | |
| PERS-80 | Laura Patricia Ruiz Moreno | AR | Compound given name + double surname | |
| PERS-81 | JORGE LUIS CASTRO ORTEGA | ES | ALL-CAPS, compound given name + double surname | |
| PERS-82 | Miguel Ángel Vargas Herrera | MX | Compound given name with accent + double surname | |
| PERS-83 | RODRÍGUEZ GARCÍA, MARÍA DEL CARMEN | ES | Surname-first order (official docs style), ALL-CAPS | |
| PERS-84 | García Pérez Juan Carlos | AR | Surname-first, no comma, missing accents | |
| PERS-85 | João da Silva Santos | PT | Particle 'da', two surnames (maternal Silva, paternal Santos) | |
| PERS-86 | Maria dos Anjos Ferreira | PT | Particle 'dos', religious compound surname 'dos Anjos' | |
| PERS-87 | António de Sousa Pereira | PT | Particle 'de', two surnames | |
| PERS-88 | Francisca das Neves Oliveira | PT | Particle 'das', compound surname 'das Neves' | |
| PERS-89 | JOAQUIM DOS SANTOS COSTA | PT | ALL-CAPS, particle 'dos', two surnames | |
| PERS-90 | Ana Paula Silva Costa | BR | Compound given name 'Ana Paula', two surnames (BR convention) | |
| PERS-91 | José Carlos Ferreira Lima | BR | Compound given name 'José Carlos', two surnames | |
| PERS-92 | Mariana de Souza Oliveira | BR | Particle 'de' (common in BR), two surnames | |
| PERS-93 | Pedro Henrique Santos | BR | Compound given name 'Pedro Henrique', single surname (common BR) | |
| PERS-94 | SOUZA LIMA, ANA PAULA DE | BR | Surname-first with comma, particle 'de', ALL-CAPS | |
| PERS-95 | LI WEI | CN | ALL-CAPS pinyin, surname-first | |
| PERS-96 | Chan Kwok Hung 陳國雄 | HK | Cantonese romanization (Chan=陳) + Chinese chars | |
| PERS-97 | Tan Ah Teck | SG | Hokkien/Teochew romanization (Tan=陳, Ah=阿 prefix, Teck=德) | |
| PERS-98 | Lim Wei Ling 林伟玲 | SG | Mixed: Hokkien surname (Lim=林) + pinyin given name + Chinese | |
| PERS-99 | Wang Xiao-Ming | CN | Pinyin with hyphen, surname-first | |
| PERS-100 | LEE LAY SHAN 李麗珊 | HK | ALL-CAPS Cantonese romanization variant + Chinese | |
| PERS-101 | Chen Wei-Ming 張偉明 | TW | Mixed: pinyin surname (Chen=張) + hyphenated given + Chinese (traditional) | |
| PERS-102 | Johnathan 陳偉文 | HK | English given name + Chinese surname + Chinese given name | |
| PERS-103 | Ng Siew Lan 黃秀蘭 | SG | Cantonese/Hokkien surname (Ng=黃) + Hokkien given romanization + Chinese (traditional) | |
| PERS-104 | Ahmed 張偉 | CN | Mixed: Arabic given name + Chinese surname + Chinese given | |
| PERS-105 | William James Anderson | US | Three-part Western name | |
| PERS-106 | Elizabeth Anne Thompson | GB | Compound given name + surname | |
| PERS-107 | Robert O'Brien | IE | Irish surname with apostrophe | ✓ (IE often grouped with GB) |
| PERS-108 | Mary-Kate O'Connor | US | Hyphenated given name + Irish surname | |
| PERS-109 | James MacDonald | CA | Scottish surname prefix 'Mac' | |
| PERS-110 | Sarah van der Berg | NZ | Dutch-origin surname with particles | |
| PERS-111 | JOHN SMITH | US | ALL-CAPS common name | |
| PERS-112 | A. B. Cunningham | AU | Initials + surname (common in AU formal) | |

### COMP (CompanyName) — 30 cases

| ID | Input | Expected | Signal/Convention | Ambiguous |
|----|-------|----------|-------------------|-----------|
| COMP-136 | PT Bank Rakyat Indonesia (Persero) Tbk | ID | PT + (Persero) + Tbk - state-owned listed | |
| COMP-137 | CV Sumber Rejeki Abadi | ID | CV (Commanditaire Vennootschap) - limited partnership | |
| COMP-138 | UD Berkah Jaya | ID | UD (Usaha Dagang) - sole proprietorship | |
| COMP-139 | Koperasi Simpan Pinjam Sejahtera | ID | Koperasi - cooperative | |
| COMP-140 | Yayasan Pendidikan Anak Bangsa | ID | Yayasan - foundation | |
| COMP-141 | Nokia Oyj | FI | Oyj (Julkinen osakeyhtiö) - Finnish public Ltd | |
| COMP-142 | Volvo AB | SE | AB (Aktiebolag) - Swedish public Ltd | |
| COMP-143 | Maersk A/S | DK | A/S (Aktieselskab) - Danish public Ltd | |
| COMP-144 | Equinor ASA | NO | ASA (Allmennaksjeselskap) - Norwegian public Ltd | |
| COMP-145 | Banco de Crédito del Perú S.A. | PE | S.A. (Sociedad Anónima) - Peru | |
| COMP-146 | Grupo Aval Acciones y Valores S.A. | CO | S.A. - Colombia | |
| COMP-147 | Empresas CMPC S.A. | CL | S.A. - Chile | |
| COMP-148 | DLocal S.R.L. | UY | S.R.L. (Sociedad de Responsabilidad Limitada) - Uruguay fintech | |
| COMP-149 | Globant S.A. | AR | S.A. - Argentina tech (also US-listed) | |
| COMP-150 | Nubank S.A. | BR | S.A. - Brazil fintech (S.A. used in BR too) | |
| COMP-151 | Emirates NBD PJSC | AE | PJSC (Public Joint Stock Company) - UAE | |
| COMP-152 | Saudi Telecom Company JSC | SA | JSC (Joint Stock Company) - Saudi | |
| COMP-153 | Qatar National Bank QPSC | QA | QPSC (Qatari Public Shareholding Company) | |
| COMP-154 | Kuwait Finance House KSCP | KW | KSCP (Kuwaiti Shareholding Company Public) | |
| COMP-155 | BVI Business Ltd. | VG | Ltd. - British Virgin Islands | |
| COMP-156 | Cayman Islands Fund Ltd. | KY | Ltd. - Cayman Islands | |
| COMP-157 | Jersey Finance Limited | JE | Limited - Jersey | |
| COMP-158 | Guernsey Trust Co. Ltd. | GG | Ltd. - Guernsey | |
| COMP-159 | Isle of Man Holdings PLC | IM | PLC - Isle of Man | |
| COMP-160 | Gibraltar Capital Limited | GI | Limited - Gibraltar | |
| COMP-161 | Bermuda Reinsurance Ltd. | BM | Ltd. - Bermuda | |
| COMP-162 | Dangote Cement PLC | NG | PLC - Nigeria | |
| COMP-163 | Safaricom PLC | KE | PLC - Kenya | |
| COMP-164 | Sberbank PJSC | RU | PJSC - transliterated Russian legal form | |
| COMP-165 | Gazprom PAO | RU | PAO (Public AO) - Russian legal form | |

### ADDR (Address) — 20 cases

| ID | Input | Expected | Signal/Convention | Ambiguous |
|----|-------|----------|-------------------|-----------|
| ADDR-60 | 〒100-0001 東京都千代田区千代田1-1 | JP | Japanese: postal, prefecture, city, ward, block | |
| ADDR-61 | 서울특별시 강남구 테헤란로 152 | KR | Korean: metro city, district, road (large to small) | |
| ADDR-62 | 北京市海淀区中关村大街1号 | CN | Chinese: municipality, district, street, number | |
| ADDR-63 | 台北市信義區市府路45號 | TW | Taiwan: city, district, road, number | |
| ADDR-64 | 香港九龍尖沙咀彌敦道100號 | HK | Hong Kong: region, district, area, road, number | |
| ADDR-65 | 123 Rue Mohammed V, 10000 Rabat, Maroc | MA | Morocco: French-style street, postal, city, country | |
| ADDR-66 | 45 Avenue Habib Bourguiba, 1000 Tunis, Tunisie | TN | Tunisia: French-style avenue, postal, city | |
| ADDR-67 | 789 Corniche Road, PO Box 1234, Muscat 100, Oman | OM | Oman: PO Box + postal code | |
| ADDR-68 | Building 45, Al Waab Street, Doha, Qatar | QA | Qatar: building + street + city | |
| ADDR-69 | Flat 12, Block 3, Road 1204, Manama 312, Bahrain | BH | Bahrain: flat, block, road, district | |
| ADDR-70 | Villa 45, Street 12, Zone 3, Riyadh 12345, Saudi Arabia | SA | Saudi: villa, street, zone, city, postal | |
| ADDR-71 | House 78, Lane 5, Sector F-7, Islamabad 44000, Pakistan | PK | Pakistan: house, lane, sector, city, postal | |
| ADDR-72 | Plot 12, Block A, Gulshan-1, Dhaka 1212, Bangladesh | BD | Bangladesh: plot, block, area, city, postal | |
| ADDR-73 | 123 MAIN ST SPRINGFIELD IL 62701 USA | US | ALL-CAPS, no punctuation, standard US | |
| ADDR-74 | 45 High St London SW1A 1AA UK | GB | Abbreviated 'St', no commas, UK postcode | |
| ADDR-75 | 10 Downing St Westminster London SW1A 2AA | GB | Reordered: building, street, area, city, postcode | |
| ADDR-76 | Apt 4B 123 Main St Springfield IL 62701 | US | Apt first, no commas | |
| ADDR-77 | Blk 123 Ang Mo Kio Ave 3 #01-456 S560123 | SG | Singapore: Blk, Ave, # unit, postal no spaces | |
| ADDR-78 | Unit 1501 Ayala Tower One Ayala Ave Makati 1226 | PH | Philippines: unit, building, avenue, city, postal | |
| ADDR-79 | Jl Sudirman Kav 52-53 Kebayoran Baru Jakarta 12190 | ID | Indonesian: abbreviated Jl, no punctuation | |

### BANK (BankAccount) — 15 cases (COUNTRY LABEL ONLY)

| ID | Input | Expected | Signal/Convention | Ambiguous |
|----|-------|----------|-------------------|-----------|
| BANK-72 | AD12 0001 2030 2003 5910 0100 | AD | Andorra IBAN (AD) | |
| BANK-73 | AL47 2121 1009 0000 0002 3569 8741 | AL | Albania IBAN (AL) | |
| BANK-74 | AZ21 NABZ 0000 0000 1370 1000 1944 | AZ | Azerbaijan IBAN (AZ) | |
| BANK-75 | BG80 BNBG 9661 1020 3456 78 | BG | Bulgaria IBAN (BG) | |
| BANK-76 | CR05 0152 0200 1026 2840 66 | CR | Costa Rica IBAN (CR) | |
| BANK-77 | CY17 0020 0128 0000 0012 0052 7600 | CY | Cyprus IBAN (CY) | |
| BANK-78 | CZ65 0800 0000 1920 0014 5399 | CZ | Czech Republic IBAN (CZ) | |
| BANK-79 | DO28 BACR 0000 0001 2124 5361 1324 | DO | Dominican Republic IBAN (DO) | |
| BANK-80 | EE38 2200 2210 2014 5685 | EE | Estonia IBAN (EE) | |
| BANK-81 | FO62 6460 0001 6316 34 | FO | Faroe Islands IBAN (FO) | |
| BANK-82 | GE29 NB 0000 0001 0190 4917 53 | GE | Georgia IBAN (GE) | |
| BANK-83 | DE89370400440532013001 | DE | IBAN no spaces (compact, diff check digit) | |
| BANK-84 | NL91ABNA0417164301 | NL | IBAN no spaces (Netherlands, diff check digit) | |
| BANK-85 | GB29NWBK60161331926818 | GB | IBAN no spaces (diff check digit) | |
| BANK-86 | FR1420041010050500013M02605 | FR | IBAN compact no spaces (diff check digit) | |

### CLS (Classification) — 15 cases (Category Traps)

| ID | Input | Expected | Category Trap | Ambiguous |
|----|-------|----------|---------------|-----------|
| CLS-51 | Johnson & Johnson, 1 Johnson Plaza, New Brunswick, NJ | US | Company name looks like person name | |
| CLS-52 | Smith & Nephew PLC, 101 Hessle Road, Hull | GB | Company name looks like law firm/person | |
| CLS-53 | Baker Hughes Company, 17021 Aldine Westfield, Houston | US | Company name looks like person name | |
| CLS-54 | Carlos Slim Helú, Av. Homero 1101, Polanco, CDMX | MX | Full person name with address - person vs company? | ✓ |
| CLS-55 | 123 Main Street LLC, 456 Oak Ave, Springfield | US | Company name '123 Main Street LLC' looks like address | |
| CLS-56 | Park Avenue Holdings Inc, 789 Park Ave, New York | US | Company name contains 'Park Avenue' | |
| CLS-57 | Wall Street Partners Ltd, 100 Wall St, London | GB | 'Wall Street' in company name + London address | |
| CLS-58 | SWIFT BIC: CHASUS33 for JPMorgan Chase | US | SWIFT/BIC code only, not an account | |
| CLS-59 | Routing number 021000021 Fedwire | US | ABA routing number only, not account | |
| CLS-60 | Sort code 20-00-00 Barclays Bank | GB | UK sort code only, not account | |
| CLS-61 | IBAN validator: DE89370400440532013000 | DE | IBAN example in documentation context | |
| CLS-62 | John Smith & Associates, 50 Main St, Toronto | CA | Looks like law firm but could be sole proprietor | ✓ |
| CLS-63 | Dr. Maria Garcia Medical Practice, Calle Mayor 10, Madrid | ES | Medical practice name looks like company | |
| CLS-64 | Adv. João Silva & Associados, Rua Augusta 100, Lisboa | PT | Portuguese law firm naming (Adv. = Advogado) | |
| CLS-65 | Mehta & Co Chartered Accountants, Bandra West, Mumbai | IN | Indian CA firm naming convention '& Co' | |

**Ambiguous-by-design cases (12 max):** 3 marked (PERS-107, CLS-54, CLS-62) — well within the 12-case limit.

---

## (c) Current Detector Performance on New 120 Cases

### Overall: 79 / 120 = **65.8%**

### Per Category

| Category | Correct / Total | Accuracy |
|----------|-----------------|----------|
| Address | 20 / 20 | **100.0%** |
| BankAccount | 14 / 15 | **93.3%** |
| Classification | 11 / 15 | **73.3%** |
| CompanyName | 16 / 30 | **53.3%** |
| PersonName | 18 / 40 | **45.0%** |

### Per Ambiguity Group

| Group | Correct / Total | Accuracy |
|-------|-----------------|----------|
| ar_sa_ae_qa_kw_eg | 10 / 10 | **100.0%** |
| other | 28 / 37 | **75.7%** |
| zh_cn_hk_mo_tw_sg | 7 / 10 | **70.0%** |
| en_us_gb_au_ca_sg | 18 / 27 | **66.7%** |
| id_my | 4 / 6 | **66.7%** |
| pt_br | 8 / 12 | **66.7%** |
| es_mx_ar | 4 / 18 | **22.2%** |

### Failures Grouped by Root Cause

#### 1. ES/MX/AR PersonName Ambiguity (10 failures)
The detector cannot distinguish Spanish/Latin American naming conventions:
- PERS-73 (ES→MX), PERS-74 (MX→ES), PERS-75 (ES→DO), PERS-77 (MX→ES)
- PERS-79 (MX→BR), PERS-80 (AR→ES), PERS-81 (ES→BR), PERS-82 (MX→VE)
- PERS-83 (ES→PH), PERS-84 (AR→ES)

**Cause:** All share double-surname pattern; gazetteer lacks regional given-name frequency data.

#### 2. PT/BR PersonName Ambiguity (4 failures)
- PERS-91 (BR→PE), PERS-92 (BR→PT), PERS-94 (BR→PE)

**Cause:** Particle 'de'/'da'/'dos' appears in both; compound given names overlap.

#### 3. Chinese-script PersonName Edge Cases (4 failures)
- PERS-95 (CN→CA): "LI WEI" too short, matches Canadian "Li Wei" pattern
- PERS-99 (CN→NONE): "Wang Xiao-Ming" hyphen confuses segmenter
- PERS-104 (CN→HK): "Ahmed 張偉" Arabic given name triggers HK mixed-script heuristic

#### 4. English PersonName Gaps (7 failures)
- PERS-106 (GB→US): "Elizabeth Anne Thompson" defaults to US
- PERS-107 (IE→NONE): "O'Brien" apostrophe not in gazetteer surnames
- PERS-108 (US→NONE): "Mary-Kate O'Connor" hyphen + apostrophe breaks parser
- PERS-110 (NZ→TR): "van der Berg" Dutch particles misclassified as Turkish
- PERS-111 (US→NONE): "JOHN SMITH" ALL-CAPS common name filtered as noise
- PERS-112 (AU→NONE): "A. B. Cunningham" initials pattern not recognized

#### 5. CompanyName Legal Form Gaps (14 failures)
**Missing legal form recognition:**
- COMP-139 (ID→NONE): "Koperasi" (cooperative) not in legal forms
- COMP-140 (ID→KP): "Yayasan" (foundation) misclassified
- COMP-142 (SE→NONE): "AB" (Aktiebolag) not recognized
- COMP-143 (DK→NONE): "A/S" not recognized
- COMP-144 (NO→BR): "ASA" misread as Brazilian "S.A."
- COMP-159 (IM→GB): "PLC" defaults to GB
- COMP-162 (NG→GB): "PLC" defaults to GB
- COMP-163 (KE→GB): "PLC" defaults to GB
- COMP-164 (RU→AE): "PJSC" misread as UAE legal form

**ES/MX/AR/CL/CO/PE/UY confusion (S.A./S.R.L.):**
- COMP-146 (CO→ES), COMP-147 (CL→ES), COMP-148 (UY→AR), COMP-149 (AR→ES), COMP-150 (BR→ES)

#### 6. BankAccount Missing IBAN Countries (1 failure)
- BANK-82 (GE→NONE): Georgia IBAN prefix "GE" not in IBAN registry

#### 7. Classification Traps (4 failures)
- CLS-51 (US→CA): "Johnson & Johnson" + address → misread as Canadian corp
- CLS-54 (MX→AU): "Carlos Slim Helú" person name + address → misclassified
- CLS-59 (US→NONE): "Routing number..." no account pattern recognized
- CLS-60 (GB→IN): "Sort code 20-00-00" → Indian IFSC pattern match

---

## Verification Checklist

- [x] 120 new cases appended to `/home/hatch/workspace/colab-country/benchmark.jsonl` (original 387 lines byte-identical and in same order)
- [x] 120 new cases added to `testCases` in `CountryDetectionEvaluation.scala`
- [x] No changes to any parser, pipeline, gazetteer, or other source files
- [x] `WebTestEvaluation` unaffected: **Passed = 368/387** (same as before)
- [x] `CountryDetectionEvaluation` runs on 507 cases with correct classpath
- [x] Scratch runner at `/tmp/eval_new_cases.scala` evaluates only the 120 new cases

---

## Full-Set Country Detection Score on 507 Cases

### Baseline (Stage 1 Only)

| Metric | Score |
|--------|-------|
| **Overall** | **353 / 507 = 69.6%** |
| Address | 79 / 79 = 100.0% |
| Classification | 60 / 65 = 92.3% |
| BankAccount | 74 / 86 = 86.0% |
| CompanyName | 92 / 165 = 55.8% |
| PersonName | 48 / 112 = 42.9% |

### Ambiguity Group Breakdown

| Group | Baseline | Count |
|-------|----------|-------|
| id_my | 90.7% | 43 |
| ar_sa_ae_qa_kw_eg | 84.4% | 45 |
| other | 73.2% | 179 |
| zh_cn_hk_mo_tw_sg | 70.4% | 71 |
| en_us_gb_au_ca_sg | 63.2% | 95 |
| pt_br | 62.9% | 35 |
| es_mx_ar | 33.3% | 39 |

### With Adjudication (Stage 1 + Stage 2)

**No change** — Simulated Gemma adjudicator does not improve over baseline for any group (all deltas 0.0%).

---

## WebTestEvaluation Summary

```
SUMMARY: Passed = 368/387 (95.1%) | Failed = 19
```

Confirmed: **unchanged from pre-expansion baseline**, as required.
## 验收修正（Muse, 2026-11-28）
- PERS-100 原输入 "LEE LAY SHAN 李麗珊" 与既有 PERS-29（同一人李麗珊，仅罗马化不同）构成近重复，违反"不复用既有名人姓名"的规则，已替换为 "CHAN SIU KEUNG 陳小強"（粤语罗马化 → HK），benchmark.jsonl 与 CountryDetectionEvaluation.scala 两处已同步。其余 119 例经抽查与归一化查重无问题。
