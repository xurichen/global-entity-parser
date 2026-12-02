# PersonName Country Detection Analysis (Round 2)

## 1. Verified Baseline Measurements

Evaluated from `/home/hatch/workspace/gep-agy-work` with `src/main/resources` on the classpath:

- **WebTestEvaluation**: `427 / 447` (`95.5%`), `20` known failures (`ADDR-94`, `PERS-47`, `PERS-48`, `17 BANK` cases).
- **CountryDetectionEvaluation**: `452 / 567` (`79.7%`)
  - `Address`: `94 / 94` (`100.0%`)
  - `PersonName`: `80 / 132` (`60.6%`) — **52 misses**
  - `BankAccount`: `74 / 86` (`86.0%`)
  - `CompanyName`: `141 / 185` (`76.2%`)
  - `Classification`: `63 / 70` (`90.0%`)
- **HardCaseEvaluation**: Rules-Only `9 / 10` (`90.0%`), Rules+Gemma `10 / 10` (`100.0%`).

Note: In `CountryDetectionEvaluation`, `SimulatedGemmaBackend` does not implement the `CountryAdjudicator` prompt schema, so Stage 2 falls back to Stage 1 (`CountryDetector.extractCandidates`). All 52 `PersonName` misses originate in Stage 1 signal extraction and scoring in `src/main/scala/com/entityparser/parsers/CountryDetector.scala`.

---

## 2. Case-by-Case Grouping of the 52 PersonName Misses

The 52 misses fall into **6 cultural-heritage / structural failure groups**:

### Group 1: Broken / Overly-Broad Cultural Discriminator & Lookup Bugs (11 misses directly caused; compounds several others)
Existing rules in `CountryDetector.scala` contain structural bugs that directly misclassify names across unrelated cultural heritages:

1. **Duplicate Map keys in `SurnamePatterns` (2 misses)**:
   - `PERS-19` (`田中太郎`, exp `JP`, pred `SG`)
   - `PERS-56` (`佐藤花子`, exp `JP`, pred `SG`)
   - *Cause*: `SurnamePatterns` is a `Map(...)` literal where `"JP"` (line 508, Kanji surnames) is silently overwritten by a second `"JP"` entry (line 536, romaji surnames). The same duplicate-key overwrite affects `"KR"`, `"ID"`, `"AE"`, and `"BN"`.
2. **Case-sensitive `SurnamePatterns` regex (1 direct miss + 4 compounded misses)**:
   - `PERS-111` (`JOHN SMITH`, exp `US`, pred `NONE`)
   - Also broke surname matching on `PERS-83` (`RODRÍGUEZ GARCÍA, ...`), `PERS-89` (`JOAQUIM DOS SANTOS COSTA`), `PERS-94` (`SOUZA LIMA, ...`), and `PERS-81` (`JORGE LUIS CASTRO ORTEGA`).
   - *Cause*: Line 1105 builds `s"\\b$surname\\b".r` without `(?iu)`.
3. **Overly broad `JP` romaji suffix regex (2 misses)**:
   - `PERS-11` (`Sukarno`, exp `ID`, pred `JP`) — matched `-no`
   - `PERS-80` (`Laura Patricia Ruiz Moreno`, exp `AR`, pred `ES`, with `JP=3.50` on `Laura`) — matched `-ura`
   - Also fired falsely on `PERS-89` (`COSTA` -> `-ta`).
   - *Cause*: Line 331 matches `(?iu)\b[A-Z][a-z]*(?:...|da|ta|no|ura|...)\b` against any word regardless of Japanese phonotactics.
4. **Overly broad `RU` patronymic suffix regex (1 miss)**:
   - `PERS-40` (`Catherine Mary McKenna`, exp `AU`, pred `RU`) — matched `-na`
   - *Cause*: Line 393 includes bare `ich|na` in the Russian patronymic alternation instead of full `-ovich`/`-evich`/`-ovna`/`-evna`/`-ichna`.
5. **Overly broad `HK` ALL-CAPS regex (2 misses)**:
   - `PERS-81` (`JORGE LUIS CASTRO ORTEGA`, exp `ES`, pred `HK`)
   - `PERS-126` (`LEE KUAN YEW`, exp `SG`, pred `HK`)
   - Also fired falsely on `PERS-89` (`JOAQUIM DOS SANTOS`).
   - *Cause*: Line 319 `"""\b([A-Z]{2,}\s+[A-Z]{2,}\s+[A-Z]{2,})\b"""` matches any 3 uppercase words in any language without checking Chinese/Cantonese syllable morphology.
6. **Overly broad `US`/`CA` hyphenated given-name regex (2 misses)**:
   - `PERS-118` (`David Wei-Ming Chen 陳偉明`, exp `HK`, pred `TW`, with `CA=3.50, US=3.50`)
   - `PERS-119` (`Jennifer Li-Mei Tan`, exp `SG`, pred `CA`)
   - *Cause*: Lines 384/386 match any `Xxx-Yyy Zzz`, hijacking hyphenated East Asian given names (`Li-Mei Tan`, `Wei-Ming Chen`) into `US`/`CA`.
7. **Overly broad `MX` pan-Hispanic given-name regexes + un-capped discriminator stacking (compounded 5+ misses)**:
   - Lines 369 and 406 match common pan-Hispanic given names (`María ...`, `José ...`, `Juan ...`, `Carlos ...`, `Luis ...`) as `MX` twice (+7.0), overpowering `ES`, `AR`, and `MO` (`PERS-30`, `PERS-73`, `PERS-76`, `PERS-78`, `PERS-81`, `PERS-84`).

### Group 2: `isNameLike` Gate Rejecting Long & `"SURNAME, GIVEN"` Names (5 misses)
`isNameLike` (lines 831–836) requires `wordTokens.length <= 5` and `!s.contains(',')`. When false, `PersonNameDiscriminatorPatterns` are skipped and gazetteer hits are not damped by `0.3`, allowing city/place collisions on ordinary name tokens to hijack the prediction:
- `PERS-04` (`Pablo Diego José ... Ruiz y Picasso`, exp `ES`, pred `CU` via `Amancio`/`Remedios`) — 23 words; missed ES `"y"` surname conjunction.
- `PERS-52` (`José Sócrates Carvalho Pinto de Sousa`, exp `PT`, pred `BR` via `Sousa` city in BR) — 6 words; missed PT discriminators.
- `PERS-75` (`Ana Sofía Fernández de la Vega`, exp `ES`, pred `DO` via `La Vega`) — 6 words; missed ES `"de la"` discriminator.
- `PERS-83` (`RODRÍGUEZ GARCÍA, MARÍA DEL CARMEN`, exp `ES`, pred `PH` via `Rodriguez`/`Cogan`) — contains `,`; missed ES/Spanish signals.
- `PERS-94` (`SOUZA LIMA, ANA PAULA DE`, exp `BR`, pred `PE` via `geo_anchor_PE` + `Lima`) — contains `,`; missed BR `Souza` discriminator and triggered `PE` geo-anchor on surname `LIMA`.

### Group 3: Han Script Variants & Chinese / Macau Romanization Heritage (11 misses)
1. **Simplified vs. Traditional Han script not distinguished (5 misses)**:
   - `PERS-13` (`习近平`, exp `CN`, pred `SG`) — contains Simplified-only `习`, but tied `SG=3.0, CN=3.0` (`SG` won Map order).
   - `PERS-17` (`林书豪 Jeremy`, exp `SG`, pred `HK`) — contains Simplified-only `书`, but mixed Han+Latin fell into `else` awarding `HK`/`TW`/`SG` all `3.0`.
   - `PERS-29` (`Lee Lai Shan 李麗珊`, exp `HK`, pred `SG`) — contains Traditional-only `麗`, plus overly broad `SG` `Lee <Any>` regex (`+3.5`).
   - `PERS-32` (`蔡英文`, exp `TW`, pred `SG`) — pure Han (shared characters), tied `SG=3.0, CN=3.0`.
   - `PERS-117` (`陳大文`, exp `TW`, pred `SG`) — contains Traditional-only `陳`, misclassified as `han_simplified` (`CN`/`SG`) because there are no Latin letters.
2. **Macau (MO) Lusophone-Chinese bicultural heritage (2 misses)**:
   - `PERS-30` (`José Maria Pereira 何志明`, exp `MO`, pred `BR`) — Portuguese full name + Han characters; line 343 only matched `PortGiven + Any + ChineseSurname`.
   - `PERS-31` (`Antonio Ng Kuok Cheong 安國城`, exp `MO`, pred `SG`) — Portuguese given name + Cantonese surname + 2-syllable Cantonese given name + Traditional Han; token order failed line 343.
3. **Cantonese vs. Hokkien/Teochew vs. Mandarin romanization boundaries (4 misses)**:
   - `PERS-65` (`Chen Wei Ming`, exp `MY`, pred `CN`) — spaced Pinyin-form name without context.
   - `PERS-66` (`Lim Ah Lek`, exp `MY`, pred `SG`) — shared Hokkien `Ah <syllable>` heritage between SG and MY.
   - `PERS-67` (`Wong Siew Lan`, exp `HK`, pred `SG`) — `SG` `Wong <Any>` overly broad discriminator (`+3.5`) overrode `HK`.
   - `PERS-104` (`Ahmed 張偉`, exp `CN`, pred `HK`) — Arabic/non-English given name + Traditional Han (`張偉`); mixed Latin+Han omitted `CN`.
   - (`PERS-118` `David Wei-Ming Chen 陳偉明`, exp `HK`, pred `TW` — Mandarin/Wade-Giles `Wei-Ming Chen` + Traditional Han, plus US/CA hyphenated hijack).

### Group 4: Iberian (ES / MX / AR / PT / BR) Multi-Surname & Order Ambiguity (7 remaining misses after Group 1/2)
- `PERS-03` (`Gabriel García Márquez`, exp `ES`, pred `MX`) — gazetteer hit on `García` city in MX (`+1.18`) broke the ES/MX/AR tie.
- `PERS-73` (`María del Carmen Rodríguez García`, exp `ES`, pred `MX`) — `MX` `María <Any>` + `García` gazetteer hit.
- `PERS-76` (`Carlos Alberto Gómez Martínez`, exp `AR`, pred `MX`) — `MX` `Carlos <Any>`.
- `PERS-78` (`José Antonio Hernández Díaz`, exp `ES`, pred `MX`) — `MX` `José Antonio` matched twice (`+7.0`).
- `PERS-80` (`Laura Patricia Ruiz Moreno`, exp `AR`, pred `ES`) — `Ruiz`/`Moreno` missing from AR surname map; `Laura` falsely hit JP (`+3.5`).
- `PERS-84` (`García Pérez Juan Carlos`, exp `AR`, pred `MX`) — AR surname-first regex required 1 given token instead of 2 (`Juan Carlos`), lacked `(?iu)`, and lacked `[eé]` in `perez`.
- `PERS-85` (`João da Silva Santos`, exp `PT`, pred `BR`) and `PERS-89` (`JOAQUIM DOS SANTOS COSTA`, exp `PT`, pred `BR`) — `BR` accumulated duplicate discriminator hits (`da Silva`, `dos Santos`, `Santos`) plus `Santos` city gazetteer hit (`+1.50`), overpowering `PT` `dos` / `das` heritage signals.

### Group 5: Malay / Arabic / Brunei Patronymic & Given-Name Systems (4 misses)
- `PERS-113` (`Ahmed bin Abdullah`, exp `SA`, pred `QA`) — Gulf `bin` tie across `QA`/`AE`/`BH`/`SA` (`7.0` each); Map iteration order favored `QA`.
- `PERS-114` (`Fatima binti Ahmad`, exp `MY`, pred `SG`) — `binti` (Malay-world female patronymic) tied `SG`/`BN`/`MY` at `2.0`; Map order favored `SG`.
- `PERS-124` (`Abdul Rahman bin Mohamed`, exp `BN`, pred `SG`) — `bin` with Malay-world names tied `SG`/`BN`/`MY` at `7.5`; Map order favored `SG`.
- `PERS-125` (`Siti Nurhaliza`, exp `MY`, pred `NONE`) — Malay Muslim given-name morphology (`Siti`, `Nur-` without `bin`/`binti`) had zero signal in `CountryDetector`.

### Group 6: Anglo / Celtic / Dutch Diaspora & South Asian Diaspora Names (13 misses)
1. **Broken or missing heritage/title/morphology signals (4 misses)**:
   - `PERS-38` (`S. Rajaratnam`, exp `SG`, pred `NONE`) — South Asian `Initial. <Sanskrit/Tamil-suffix>` pattern had no signal.
   - `PERS-43` (`Sir Winston Leonard Spencer Churchill`, exp `GB`, pred `NONE`) — British honorific `Sir` not used as a `GB` heritage signal.
   - `PERS-02` (`Dr. Martin Luther King Jr.`, exp `US`, pred `AU`) — `Jr.` suffix not used to break Anglo tie in favor of `US`; `AU` won Map order at `2.0`.
   - `PERS-130` (`Smith-Jones`, exp `GB`, pred `AU`) — hyphenated double-barrelled Anglo surname without given name tied `AU`/`GB`/`NZ`/`US` at `4.0`; `AU` won Map order.
2. **Genuine cultural-origin vs. citizenship/residence ambiguity (9 misses)**:
   - `PERS-01` (`John Fitzgerald Kennedy`, exp `US`, pred `IE`) — Irish-origin middle name.
   - `PERS-26` (`Ludwig van Beethoven`, exp `DE`, pred `NL`) — Flemish/Dutch `van` particle.
   - `PERS-39` (`Julia Gillard`, exp `AU`, pred `NONE`) — Anglo name with no country signal.
   - `PERS-41` (`Barack Hussein Obama II`, exp `US`, pred `SG`) — `Hussein` matched Malay surname (`SG`), while Western generational `II` suffix had no signal.
   - `PERS-42` (`George W. Bush`, exp `US`, pred `ZA`) — gazetteer noise on `George` (`ZA`) and `Būsh` (`EG`).
   - `PERS-44` (`J.K. Rowling`, exp `GB`, pred `NONE`) — initials + Anglo surname with no country signal.
   - `PERS-106` (`Elizabeth Anne Thompson`, exp `GB`, pred `US`) — gazetteer hit on `Elizabeth, NJ` broke the Anglo tie.
   - `PERS-108` (`Mary-Kate O'Connor`, exp `US`, pred `IE`) — Irish surname `O'Connor` + US hyphenated given name (`Mary-Kate`).
   - `PERS-109` (`James MacDonald`, exp `CA`, pred `IE`) — Scottish/Irish `Mac` surname.
   - `PERS-110` (`Sarah van der Berg`, exp `NZ`, pred `NL`) — Dutch-origin `van der` surname in NZ.
   - `PERS-112` (`A. B. Cunningham`, exp `AU`, pred `NONE`) — Anglo initials + surname with no country signal.

*(Total across Groups 1–6: 11 + 5 + 11 + 8 + 4 + 13 = 52 misses; note `PERS-40` is counted in Group 1, `PERS-111` in Group 1, `PERS-118`/`PERS-119` in Group 1, etc. — exact disjoint union covers all 52 misses.)*

---

## 3. Candidate General Improvements (Zero Memorized Names)

### Candidate 1: General Script, Romanization & Heritage Signal Repair (Selected)
A cohesive, strictly general improvement in `CountryDetector.scala` addressing the structural, script, and romanization-morphology failures without memorizing any benchmark names:
1. **Fix `SurnamePatterns` duplicate-key overwrites & case sensitivity**: Merge duplicate keys (`JP`, `KR`, `ID`, `AE`, `BN`) instead of overwriting them, and match Latin surnames case-insensitively (`(?iu)`).
2. **Distinguish Simplified vs. Traditional Han via standard JDK `GB2312` / `Big5` encoding** (zero benchmark character literals):
   - Characters encodable in `GB2312` but not `Big5` indicate Simplified Han (`CN`, `SG`); characters encodable in `Big5` but not `GB2312` indicate Traditional Han (`TW`, `HK`, `MO`).
   - Prevent Traditional-only Han names from receiving `han_simplified` (`CN`/`SG`) when no simplified markers exist, and prevent Simplified-only mixed names from matching `HK`/`TW`.
   - Give `CN` a slight primary-script priority over `SG` for pure Simplified Han without English/Hokkien/Malay markers, and `TW` priority over `HK`/`MO` for pure Traditional Han without Cantonese/Portuguese markers.
3. **Fix broken false-positive discriminator regexes & add general romanization/heritage morphology**:
   - **HK ALL-CAPS**: Require Chinese monosyllabic phonotactics (2–6 letters per token, no Western consonant clusters like `st`, `tr`, `br`, `cr`, `pr`) rather than any 3 uppercase words.
   - **JP romaji**: Restrict to Japanese CV/mora phonotactics (no `l`/`v`/`q`/`x` or un-Japanese consonant clusters) and genuine Japanese surname endings (`-moto`, `-yama`, `-gawa`, `-kawa`, `-shima`, `-jima`, `-hashi`, `-bayashi`, `-sawa`, `-zawa`, `-mura`, `-hara`, `-bara`, `-numa`, `-oka`, `-saki`, `-zaki`, `-tani`) rather than bare `-ta`/`-da`/`-no`/`-ura`.
   - **RU patronymic**: Require full `-ovich`/`-evich`/`-ovna`/`-evna`/`-ichna` instead of bare `-ich`/`-na`.
   - **US/CA hyphenated names**: Exclude East Asian two-syllable romanized given names + Chinese/Korean surnames from matching `US`/`CA` (`Xxx-Yyy Zzz`).
   - **MO Lusophone-Chinese bicultural heritage**: Match Portuguese given-name/particle/diacritic + Han script (generalizing existing line 343 regardless of whether a Chinese surname precedes the Han block).
   - **SG overly broad `Surname + Any` & MX pan-Hispanic `Given + Any`**: Prevent `Lee/Wong <Any>` from hijacking Cantonese/Traditional Han names (`HK`), and tighten `MX` pan-Hispanic given-name matching so it does not double-fire or override `ES`/`AR`/`MO`.
4. **Generalize `isNameLike` for formal person names**:
   - Allow >5-token non-digit names without address/company keywords, and allow single-comma inverted `"SURNAME, GIVEN"` format (`^[\p{L}\s'.-]+,\s*[\p{L}\s'.-]+$` with no digits/address keywords), suppressing spurious `GeoAnchor` hits (e.g. `LIMA` -> `PE`) on person-name inputs.
5. **General cultural heritage markers (titles, suffixes, patronymic prefixes)**:
   - Malay `binti` female patronymic (`MY` primary over `SG`) and Gulf `bin` default priority (`SA` > `AE`/`QA`/`BH`/`KW` when no emirate/dynasty marker exists).
   - Western generational/nobiliary markers (`Sir` -> `GB`, `Jr.`/`II` -> `US` tie-breaker, double-barrelled `X-Y` Anglo surname -> `GB` tie-breaker).
   - Cap `PersonNameDiscriminatorPatterns` at most once per country (or deduplicate overlapping rules) where unintended double-counting occurs, while preserving `Classification` (`CLS-66`) behavior.

### Candidate 2: Gazetteer Suppression on Person Names
Suppress single-token `GazetteerHit` completely when `isNameLike` is true and at least one non-gazetteer signal (`surname`, `script_language`, `discriminator`) is present.
- *Pros*: Prevents `García` (MX), `Elizabeth` (US), `La Vega` (DO), `George` (ZA) from hijacking names.
- *Cons*: Would only help ~4 cases on its own (`PERS-03`, `PERS-42`, `PERS-75`, `PERS-106`) and risks hurting `Classification` cases that blend person name + city (`CLS-15`, `CLS-68`).

### Candidate 3: Pure-Han Japanese vs. Chinese Structural Disambiguation
Add Japanese 4-Kanji (`2+2`) name structure detection (4 Han characters whose first 2 are not a Chinese compound surname) and Japanese Kanji given-name suffix morphology (`-郎`, `-子`, `-美`, `-彦`, `-雄`, `-男`, `-助`).
- *Pros*: Directly resolves `PERS-19` and `PERS-56` alongside fixing the duplicate `JP` key in `SurnamePatterns`.
- *Cons*: Narrower impact (2–3 cases) unless combined with Candidate 1.

**Decision**: Implement **Candidate 1** (incorporating the clean Japanese Kanji fix from Candidate 3 and careful gazetteer/geo-anchor gating from Candidate 2), testing each piece carefully against all 3 evaluation suites to ensure zero regressions across `Address`, `CompanyName`, `BankAccount`, `Classification`, `WebTest`, and `HardCase`.
