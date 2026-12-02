# Country Detection Failure Analysis (PersonName & CompanyName)

## 1. Re-Measured Baseline

All evaluations were compiled with `scalac -d target/classes` and executed from `/home/hatch/workspace/gep-agy-work` with `target/classes:src/main/resources` on the classpath.

- **CountryDetectionEvaluation (567 cases):** `426 / 567 (75.1%)` (Stage 1 == Stage 1+Stage 2 under `SimulatedGemmaBackend`)
  - `Address`: `94 / 94 (100.0%)`
  - `PersonName`: `80 / 132 (60.6%)` — **52 misses**
  - `CompanyName`: `115 / 185 (62.2%)` — **70 misses**
  - `BankAccount`: `74 / 86 (86.0%)`
  - `Classification`: `63 / 70 (90.0%)`
- **WebTestEvaluation (447 cases):** `427 / 447 (95.5%)`, 20 blocked failures (`ADDR-94`, `PERS-47`, `PERS-48`, and 17 `BANK-*` cases).
- **HardCaseEvaluation:** Part 1 all PASS; Part 2 Rules-Only `9/10 (90.0%)`, Rules+Gemma `10/10 (100.0%)`.

---

## 2. Case-by-Case Miss Grouping — PersonName (52 Misses)

### Group P1: Spurious Substring / Missing-Boundary Regex Fires (14 misses)
Rules meant for other languages or legal forms match substrings inside unrelated person names:
- **JP romaji suffix over-matching (`no`, `ura`, `oka` without multi-syllable stem constraint):**
  - `PERS-11` (`Sukarno`, exp `ID`, got `JP=3.50`): `Sukarno` ends in `no`, matching `JP` romaji discriminator (`3.50`) over `ID` surname (`2.00`).
  - `PERS-80` (`Laura Patricia Ruiz Moreno`, exp `AR`, got `ES=4.00`, `JP=3.50`): `Laura` matched `JP` `ura` (`3.50`).
- **Missing `\b` on `LegalFormPatterns` firing on person names:**
  - `PERS-81` (`JORGE LUIS CASTRO ORTEGA`, exp `ES`, got `NO=4.00`): `NO` `"AS"` (no `\b`) matched inside `CASTRO`; `HK` all-caps 3-token rule matched `JORGE LUIS CASTRO`.
  - `PERS-89` (`JOAQUIM DOS SANTOS COSTA`, exp `PT`, got `BR=16.00`): `"SA"` (no `\b`) matched inside `SANTOS` for `BR/PT/AR/MA/FR` (`4.00`).
- **Over-broad `GeoAnchor` / substring checks:**
  - `PERS-04` (`Pablo Diego José ... Ruiz y Picasso`, exp `ES`, got `CU=4.68`): `isNameLike=false` (>5 tokens) disabled `ES` `y Picasso` discriminator; `PT` `\bde\b` (`3.50`) and `LA` `(?i)\bLA\b` (`3.00` on `"de la"`) fired, plus gazetteer hits (`CU` `Remedios`/`Amancio`, `BR` `Nepomuceno`).
  - `PERS-75` (`Ana Sofía Fernández de la Vega`, exp `ES`, got `DO=4.02`): `isNameLike=false` (6 tokens) skipped `ES` `de la`; `PT` `\bde\b` (`3.50`), `LA` `(?i)\bLA\b` (`3.00`), `DO` `La Vega` (`4.02`), `BG` `Sofia` (`3.15`) fired.
  - `PERS-52` (`José Sócrates Carvalho Pinto de Sousa`, exp `PT`, got `BR=9.66`): `lower.contains("usa")` matched `"Sousa"` as `geo_anchor_US` (`3.00`); `BR` also had `Carvalho`/`Pinto` in `SurnamePatterns` while `PT` did not.
  - `PERS-31` (`Antonio Ng Kuok Cheong 安國城`, exp `MO`, got `SG=8.50`): `Ng` matched `NG` `GeoAnchor` (`(?i)\bNG\b`, `3.00`).
- **RU patronymic suffix `|na\b` false positive:**
  - `PERS-40` (`Catherine Mary McKenna`, exp `AU`, got `RU=3.50`): `McKenna` ends in `-na`, tying `RU` (`3.50`) with `IE` (`McKenna`, `3.50`).

### Group P2: Han Script Variant & Duplicate Map Key Bugs (10 misses)
- **Duplicate `"JP"` key in `SurnamePatterns` (Kanji Japanese surnames overwritten by romaji):**
  - `PERS-19` (`田中太郎`, exp `JP`, got `SG=3.00`), `PERS-56` (`佐藤花子`, exp `JP`, got `SG=3.00`): Line 534 (`"JP"` romaji) overwrote line 506 (`"JP"` Kanji), erasing `田中` and `佐藤`, while `ExtractCandidates` tagged pure-Han input as `han_simplified` (`SG=3.00`, `CN=3.00`).
- **Pure-Han & mixed-Han ignoring Simplified vs Traditional characters + `SG`/`CN` hash tie:**
  - `PERS-13` (`习近平`, exp `CN`, got `SG=3.00`): Simplified-only `习`, tied `CN=3.00`/`SG=3.00`, lost to `SG` by `HashMap` order.
  - `PERS-17` (`林书豪 Jeremy`, exp `SG`, got `HK=3.00`): Simplified-only `书`, yet mixed Latin+Han emitted `HK=3.00`, `TW=3.00`, `SG=3.00`, lost to `HK` by `HashMap` order.
  - `PERS-32` (`蔡英文`, exp `TW`, got `SG=3.00`): Shared Han characters (`蔡英文`), emitted `han_simplified` (`SG=3.00`, `CN=3.00`).
  - `PERS-117` (`陳大文`, exp `TW`, got `SG=3.00`): Traditional-only `陳`, yet pure-Han branch unconditionally emitted `han_simplified` (`SG=3.00`, `CN=3.00`).
  - `PERS-104` (`Ahmed 張偉`, exp `CN`, got `HK=3.00`): Mixed Latin+Han tied `HK=3.00, TW=3.00, SG=3.00`.
  - `PERS-118` (`David Wei-Ming Chen 陳偉明`, exp `HK`, got `TW=5.00`): `TW` had `Chen` (`2.00`), `HK` did not.
- **Chinese Diaspora / SG vs HK / MY / US-CA over-fires:**
  - `PERS-29` (`Lee Lai Shan 李麗珊`, exp `HK`, got `SG=8.50`): `SG` `(tan|lee|lim|ng|wong...) [A-Z][a-z]+` fired on `Lee Lai` (`3.50`) + `han_simplified` (`3.00`) despite Traditional `麗`.
  - `PERS-67` (`Wong Siew Lan`, exp `HK`, got `SG=5.50`): `SG` `wong [A-Z][a-z]+` fired on `Wong Siew`.
  - `PERS-119` (`Jennifer Li-Mei Tan`, exp `SG`, got `CA=3.50`): `US`/`CA` `[A-Z][a-z]+-[A-Z][a-z]+ [A-Z][a-z]+` matched `Li-Mei Tan` (`3.50`), beating `SG` `Tan` (`2.00`).
  - `PERS-126` (`LEE KUAN YEW`, exp `SG`, got `HK=3.50`): Tied `HK=3.50` (ALL-CAPS 3-part) vs `SG=3.50` (`LEE KUAN`), lost by `HashMap` order.
  - `PERS-65` (`Chen Wei Ming`, exp `MY`, got `CN=7.00`), `PERS-66` (`Lim Ah Lek`, exp `MY`, got `SG=12.50`): Diaspora Chinese names indistinguishable from CN/SG without context.

### Group P3: Case-Sensitive `SurnamePatterns` & `isNameLike` Comma Exclusion (3 misses)
- `PERS-111` (`JOHN SMITH`, exp `US`, got `NONE`): `"Smith"` in `SurnamePatterns` is case-sensitive, so ALL-CAPS `SMITH` got 0 candidates.
- `PERS-83` (`RODRÍGUEZ GARCÍA, MARÍA DEL CARMEN`, exp `ES`, got `PH=5.38`): ALL-CAPS missed `SurnamePatterns`; comma set `isNameLike=false`; gazetteer matched `Rodriguez` (`PH=4.26`).
- `PERS-94` (`SOUZA LIMA, ANA PAULA DE`, exp `BR`, got `PE=6.15`): ALL-CAPS + comma skipped `Souza` in `SurnamePatterns` and `PersonNameDiscriminatorPatterns`; `PT` `\bde\b` (`3.50`) and `PE` `Lima` (`6.15`) fired.

### Group P4: Zero-Signal / Missing Common Surnames & Gazetteer Hijacks (8 misses)
- `PERS-38` (`S. Rajaratnam`, exp `SG`, got `NONE`), `PERS-39` (`Julia Gillard`, exp `AU`, got `NONE`), `PERS-43` (`Sir Winston Leonard Spencer Churchill`, exp `GB`, got `NONE`), `PERS-44` (`J.K. Rowling`, exp `GB`, got `NONE`), `PERS-112` (`A. B. Cunningham`, exp `AU`, got `NONE`), `PERS-125` (`Siti Nurhaliza`, exp `MY`, got `NONE`): Zero candidates.
- `PERS-41` (`Barack Hussein Obama II`, exp `US`, got `SG=2.00`): `Hussein` matched Malay surname (`SG/BN/MY=2.00`), `Obama` matched `JP` city (`0.88`).
- `PERS-42` (`George W. Bush`, exp `US`, got `ZA=1.37`): Gazetteer matched `George` (`ZA=1.37`) and `Būsh` (`EG=1.28`).

### Group P5: Genuine Intra-Group Ambiguity / Hash-Order Ties (17 misses)
- **Anglo (`US`/`GB`/`AU`/`CA`/`IE`/`NZ`):** `PERS-01` (`John Fitzgerald Kennedy`, exp `US`, got `IE=2.00`), `PERS-02` (`Dr. Martin Luther King Jr.`, exp `US`, got `AU=2.00` tie), `PERS-106` (`Elizabeth Anne Thompson`, exp `GB`, got `US=3.27` via `Elizabeth` NJ gazetteer), `PERS-108` (`Mary-Kate O'Connor`, exp `US`, got `IE=5.50`), `PERS-109` (`James MacDonald`, exp `CA`, got `IE=5.50`), `PERS-130` (`Smith-Jones`, exp `GB`, got `AU=4.00` tie).
- **Spanish (`ES`/`MX`/`AR`):** `PERS-03` (`Gabriel García Márquez`, exp `ES`, got `MX=3.18` via `García` gazetteer), `PERS-73` (`María del Carmen Rodríguez García`, exp `ES`, got `MX=8.68`), `PERS-76` (`Carlos Alberto Gómez Martínez`, exp `AR`, got `MX=5.50`), `PERS-78` (`José Antonio Hernández Díaz`, exp `ES`, got `MX=9.00`), `PERS-84` (`García Pérez Juan Carlos`, exp `AR`, got `MX=10.18`).
- **Portuguese (`PT`/`BR`):** `PERS-30` (`José Maria Pereira 何志明`, exp `MO`, got `BR=5.97`), `PERS-85` (`João da Silva Santos`, exp `PT`, got `BR=16.00`).
- **Gulf / Malay ties:** `PERS-113` (`Ahmed bin Abdullah`, exp `SA`, got `QA=7.00` 4-way tie), `PERS-114` (`Fatima binti Ahmad`, exp `MY`, got `SG=2.00` 3-way tie), `PERS-124` (`Abdul Rahman bin Mohamed`, exp `BN`, got `SG=7.50` 3-way tie).

---

## 3. Case-by-Case Miss Grouping — CompanyName (70 Misses)

### Group C1: Broken Escapes, Missing Word Boundaries & Over-Broad Discriminators/GeoAnchors (18 misses)
1. **Broken `\b` (single backslash = ASCII backspace `\u0008`) in `LegalFormPatterns` for `ID` and `DE`:**
   - Lines 451–452 contain `"\\bTbk\b"`, `"\\bPersero\b"`, `"\\bCV\b"`, `"\\bGmbH\b"`, `"\\bAG\b"`, `"\\bKG\b"`, `"\\bOHG\b"`, `"\\bSE\b"`, `"\\bUG\b"`, so NONE of these 9 legal forms actually match!
   - `COMP-03` (`BASF SE`, exp `DE`, got `NO=4.00`), `COMP-07` (`Allianz SE`, exp `DE`, got `SE=3.00`), `COMP-08` (`SAP SE`, exp `DE`, got `BR=4.73`): `DE` got `0` from `SE`! Meanwhile `NO` `"AS"` (no `\b`) matched `BASF`, `BR/AR/MA/PT/FR` `"SA"` (no `\b`) matched `SAP`, and `SeAnchor` (`\bSE\b`) gave Sweden (`SE=3.00`) on all `SE` companies (`COMP-03`, `COMP-07`, `COMP-67` `Airbus SE`, `COMP-68` `TotalEnergies SE`).
   - `COMP-115` (`Traveloka Tbk`, exp `ID`, got `JP=3.50`): `ID` missed `Tbk` (`4.00`) due to `\b` typo, leaving only `IdAnchor` (`3.00`), beaten by `JP` romaji discriminator `oka` (`3.50`) because `isNameLike=true` ran `PersonNameDiscriminatorPatterns` on a company name!
2. **Missing `\b` / lookahead in `LegalFormPatterns` & `EsAnchor` causing cross-form collisions:**
   - `COMP-78` (`ASML Holding NV`, exp `NL`, got `NO=4.00`): `NO` `"AS"` (no `\b`) matched inside `ASML`, while `NL` `"N\\.V\\."` required dots.
   - `COMP-86`, `COMP-87` (`América Móvil SAB de CV`, `Cemex SAB de CV`, exp `MX`, got `PT=7.50`): `"SA"` (no `\b`) matched inside `SAB`, `"AB"` (`SE`, no `\b`) matched inside `SAB`, and `CompanyDiscriminatorPatterns("PT")` `\bde\b` (`3.50`) fired on `"de CV"`, while `MX` `"S\\.A\\.B\\.\\s*de\\s*C\\.V\\."` required dots!
   - `COMP-131`, `COMP-132` (`Commercial International Bank S.A.E.`, `Orascom Construction S.A.E.`, exp `EG`, got `ES=7.00`): `ES` `"S\\.A\\."` (`4.00`) + `EsAnchor` `\bs\.a\.` (`3.00`) matched the prefix of `"S.A.E."`, beating `EG` `"S\\.A\\.E\\."` (`4.00`)!
   - `COMP-135` (`LabelVie S.A.R.L.`, exp `MA`, got `ES=7.00`): `ES` `"S.A."` (`7.00`) matched the prefix of `"S.A.R.L."`, while `FR`/`MA` only matched dotless `"SARL"`.
   - `COMP-59` (`JPMorgan Chase & Co.`, exp `US`, got `CO=3.00`): `CoAnchor` `(?i)\bCO\b` matched `"Co."` as Colombia (`3.00`), while `US` lacked `"& Co."` in `LegalFormPatterns`.
   - `COMP-38` (`Banco Nacional Ultramarino`, exp `MO`, got `JP=3.50`): `isNameLike=true` allowed `JP` romaji suffix `no` to fire on `Ultramarino`.
   - `COMP-76` (`Ferrari NV`, exp `NL`, got `AR=3.50`): `isNameLike=true` allowed `AR` surname `Ferrari` to fire, while `NL` required dots on `N.V.`.

### Group C2: Missing Standard Legal-Form Variants & Dotless Morphology (8 misses)
- `COMP-52` (`Microsoft Corporation`, exp `US`, got `NONE`), `COMP-57` (`NVIDIA Corporation`, exp `US`, got `NONE`): `LegalFormPatterns("US")` has `"Corp\\."`, not `"Corporation"`.
- `COMP-75` (`Eni SpA`, exp `IT`, got `DZ=3.50`): `LegalFormPatterns("IT")` requires `"S\\.p\\.A\\."` with dots, missing `"SpA"` (`DZ`/`CL` won `3.50 > IT 3.00`).
- `COMP-77` (`Philips NV`, exp `NL`, got `NONE`): `LegalFormPatterns("NL")` requires `"N\\.V\\."` with dots, missing `"NV"`.
- `COMP-88` (`MercadoLibre SRL`, exp `AR`, got `IT=3.00`): `LegalFormPatterns("AR")` requires `"S\\.R\\.L\\."` with dots, missing `"SRL"` (while `ItAnchor` `\bsrl\b` gave `IT=3.00`).
- `COMP-97` (`Turkish Airlines A.Ş.`, exp `TR`, got `NONE`): `LegalFormPatterns("TR")` only has ASCII `"A\\.S\\."`, missing Turkish cedilla `"A\\.Ş\\."`.
- `COMP-126` (`SoftBank Group KK`, exp `JP`, got `NONE`), `COMP-127` (`DMM.com GK`, exp `JP`, got `NONE`): `LegalFormPatterns("JP")` only has Kanji (`株式会社`, `合同会社`), missing romaji `KK`/`GK`.
- `COMP-164` (`Sberbank PJSC`, exp `RU`, got `AE=7.50`): `LegalFormPatterns("RU")` has `ПАО`, missing `PJSC` (though `AE` also uses `PJSC`).

### Group C3: Over-Broad Unconditional Discriminators (`MA` `sa`, `GB` `plc`, `AE` `llc`) & Small-Territory `Limited` Ties (28 misses)
- **Unconditional `MA` `sa` discriminator (`11` misses):**
  - `COMP-66` (`LVMH SA`, FR), `COMP-69` (`Sanofi SA`, FR), `COMP-70` (`Banco Santander SA`, ES), `COMP-71` (`Inditex SA`, ES), `COMP-72` (`Telefónica SA`, ES), `COMP-73` (`EDP SA`, PT), `COMP-80` (`Nestlé SA`, CH), `COMP-83` (`Petrobras SA`, BR), `COMP-84` (`Vale SA`, BR), `COMP-85` (`Itaú Unibanco SA`, BR), `COMP-89` (`YPF SA`, AR).
  - All 11 got `MA=7.50` because `CompanyDiscriminatorPatterns("MA")` has bare `\b(sarl|sa)\b` (`3.50`) on top of `LegalFormHit("MA", "SA")` (`4.00`).
- **Unconditional `EsAnchor` `\bs\.a\.` beating explicit country markers (`10` misses):**
  - `COMP-133` (`Attijariwafa Bank S.A.`, MA), `COMP-134` (`Maroc Telecom S.A.`, MA — even with `"Maroc"` in the text giving `MA=5.00`, `ES` scored `7.00`!), `COMP-146`/`176` (`Grupo Aval Acciones y Valores S.A.`, CO), `COMP-147`/`177` (`Empresas CMPC S.A.`, CL), `COMP-149`/`179` (`Globant S.A.`, AR), `COMP-150`/`180` (`Nubank S.A.`, BR).
- **Small-territory `Limited` (`GG`/`GI`/`IM`/`JE`/`VG`/`KY`/`BM`) winning `HashMap` ties + `PLC` (`GB` vs `IM`/`NG`/`KE`) (`12` misses):**
  - `COMP-35` (`HSBC Limited`, HK), `COMP-36` (`Hang Seng Bank Limited`, HK — also `IN=4.76` from gazetteer `"Bānk"`), `COMP-43` (`Sea Limited`, SG), `COMP-92` (`Xero Limited`, NZ), `COMP-101` (`Tata Consultancy Services Limited`, IN), `COMP-102` (`Reliance Industries Limited`, IN), `COMP-104` (`Infosys Limited`, IN), `COMP-106` (`Naspers Limited`, ZA), `COMP-107` (`Standard Bank Limited`, ZA — `IN=4.76` from `"Bānk"`). All bare `"Limited"` ties default to `GG` by `HashMap` order!
  - `COMP-159` (`Isle of Man Holdings PLC`, exp `IM`, got `GB=7.50`): `GB` got `4.00` (`PLC`) + `3.50` (unconditional `plc\b` discriminator), beating `IM` (`6.20` from `Isle of Man`!).
  - `COMP-162` (`Dangote Cement PLC`, NG), `COMP-163` (`Safaricom PLC`, KE): `GB=7.50`.
- **Bare `Inc.` / `LLC` `HashMap` ties (`6` misses):**
  - `COMP-51` (`Apple Inc.`), `COMP-54` (`Amazon.com, Inc.`), `COMP-55` (`Tesla, Inc.`), `COMP-56` (`Meta Platforms, Inc.`), `COMP-58` (`Berkshire Hathaway Inc.`): `ZA=4.00, PH=4.00, CA=4.00, US=4.00` (`ZA` wins by `HashMap` order!).
  - `COMP-53` (`Google LLC`): `AE=7.50, US=7.50` (`AE` wins by `HashMap` order!).

### Group C4: Traditional vs Simplified Han Script in Company Names (3 misses)
- `COMP-40` (`鴻海精密工業股份有限公司`, exp `TW`, got `CN=11.00` vs `TW=8.00`), `COMP-41` (`聯發科技股份有限公司`, exp `TW`, got `CN=11.00` vs `TW=8.00`): Traditional-only Han characters (`鴻`, `體`, `業`, `聯`, `發`) still triggered `han_simplified` (`CN=3.00`, `SG=3.00`).
- `COMP-37` (`Nam Kwong (Group) Company Limited 南光（集团）有限公司`, exp `MO`, got `HK=8.00`): Mixed English+Simplified Han, `MO` lacked `Limited`/`有限公司` in `LegalFormPatterns`.

### Group C5: Genuine Shared-Form Ambiguity Without Context (5 misses)
- `COMP-81` (`Roche Holding AG`, CH -> DE), `COMP-82` (`Novartis AG`, CH -> DE): `AG` without Swiss anchor defaults to `DE`.
- `COMP-148`/`178` (`DLocal S.R.L.`, UY -> AR): `S.R.L.` without Uruguayan anchor defaults to `AR`.

---

## 4. Candidate General Improvements

All candidates below use **only general signals** (legal-form morphology, regex word boundaries, script variants, name-structure statistics, gazetteer noise filtering) and contain zero benchmark-specific person or company names:

### Candidate 1 (Selected): Legal-Form Morphology, Regex Boundary Hygiene, and Company/Person Gating
1. **Fix broken `\b` escapes & add strict boundaries/case-insensitivity in `LegalFormPatterns`:**
   - Fix ASCII backspace `\b` -> `\\b` in `ID` and `DE` legal forms (`Tbk`, `Persero`, `CV`, `GmbH`, `AG`, `KG`, `OHG`, `SE`, `UG`).
   - Word-bound and negative-lookahead Latin legal forms (`\bAS\b`, `\bSA\b`, `\bAB\b`, `\bS\.A\.(?![A-Za-z.])`, `(?<!P)\bJSC\b`, etc.) with `(?i)` case-insensitivity (so lowercase `plc` matches `GB`/`NG`/`KE`, and `AS`/`SA`/`AB` never fire inside `BASF`, `ASML`, `CASTRO`, `SAP`, `SAB`, `SANTOS`, `PJSC`, `S.A.E.`, `S.A.R.L.`).
2. **Add missing standard & dot-optional legal-form morphology:**
   - `US`: `\bCorporation\b`, `\bIncorporated\b`, `&\s*Co\.?`
   - `NL`: `\bN\.?V\.?\b`, `\bB\.?V\.?\b`
   - `IT`: `\bS\.?p\.?A\.?\b`, `\bS\.?r\.?l\.?\b`
   - `AR`: `\bS\.?R\.?L\.?\b`
   - `MX`: `\bS\.?A\.?B\.?\s*de\s*C\.?V\.?\b`
   - `TR`: `\bA\.?[SŞ]\.?\b`, `\bLtd\.?\s*[SŞ]ti\.?\b`
   - `JP`: `\bKK\b`, `\bGK\b`
   - `FR`, `MA`: `\bS\.?A\.?R\.?L\.?\b`, `S\.?A\.?` (for `MA`)
   - `CH`: `\bAG\b`
3. **Remove over-broad `GeoAnchor` & `CompanyDiscriminatorPatterns` self-collisions:**
   - Remove bare `\bSE\b` from `SeAnchor` (pan-European Societas Europaea suffix, not Sweden-specific).
   - Remove case-insensitive bare `\bLA\b`, `\bCO\b`, `\bNG\b` from `LaAnchor`, `CoAnchor`, `NgAnchor` (matching `"de la"`, `"& Co."`, `"Ng"`).
   - Word-bound `\busa\b` instead of `lower.contains("usa")` (which matched `"Sousa"`).
   - Remove bare `\bsa\b` from `CompanyDiscriminatorPatterns("MA")`, bare `\bde\b`/`\bda\b`/`\bdo\b`/`\bdos\b`/`\bdas\b` from `CompanyDiscriminatorPatterns("PT")`, bare `\bplc\b` from `CompanyDiscriminatorPatterns("GB")`, and `\bs\.a\.` from `EsAnchor` (avoiding double-counting `ES` `S.A.` at `7.0` over `MA`/`CO`/`CL`/`AR`/`BR`/`EG`).
4. **Company-vs-Person discriminator gating:**
   - Suppress `PersonNameDiscriminatorPatterns` when a legal form matched (`hasLegalFormHit`), preventing person-name rules (`Ferrari`, `Traveloka`, `Apple`, `Google`) from firing on companies.
   - Expected impact: ~18–22 CompanyName fixes + cleanup of several PersonName false positives (`CASTRO`, `SANTOS`, `Sousa`, `de la`).

### Candidate 2: Han Script Simplified/Traditional Variant Classification & PersonName Regex Hygiene
- Distinguish Simplified-only vs Traditional-only Han characters (`ScriptLanguage("han_simplified")` vs `ScriptLanguage("han_traditional")`) so Traditional Han companies (`TW`) and names (`TW`/`HK`) don't receive `CN`/`SG` `han_simplified` points.
- Merge duplicate `"JP"`, `"ID"`, `"BN"` keys in `SurnamePatterns` (restoring Kanji Japanese surnames `田中`, `佐藤`, etc.) and make Latin `SurnamePatterns` case-insensitive (`JOHN SMITH`, `RODRÍGUEZ GARCÍA`, `SANTOS`).
- Tighten `PersonNameDiscriminatorPatterns` (`\b` before Vietnamese surnames, multi-syllable stems for Japanese romaji instead of `-no`/`-da`/`-ta`/`-ura`/`-oka`, remove `-na`/`-ich` from Russian patronymics).

### Candidate 3: Deterministic Country Priors for Tie-Breaking
- Replace `mutable.HashMap` bucket-order tie-breaking with deterministic priors on exact ties (e.g., `US` over `ZA`/`PH`/`CA` for bare `Inc.`, `US` over `AE` for bare `LLC`, `CN` over `SG` for pure-Han `han_simplified`, `GB`/`IN`/`SG`/`HK` over small territories `GG`/`GI` for bare `Limited`).

### Candidate 4: Gazetteer Stopword Expansion & Name-Input Noise Filtering
- Add generic commercial words (`bank`, `holding`, `holdings`, `group`, `trust`, `capital`, `cement`, `telecom`, `airlines`) to `GenericPlaceStopwords` so homonymous small towns (e.g., `Bānk` in `IN`, `PLC` alias in `CO`) do not pollute company/bank country scores.

---

## 5. Selection

We select **Candidate 1 (Legal-Form Morphology, Regex Boundary Hygiene, and Company/Person Gating)** as the single most promising candidate for this round because it fixes broken regex escapes, eliminates systematic cross-country false positives, adds missing standard legal-form morphology across 9+ countries, and delivers the largest gain on `CompanyName` while also eliminating false positives on `PersonName` — all using strictly general legal-form and boundary signals.
