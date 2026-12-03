# PersonName Country Detection Analysis (Round 3 / AGY4)

## 1. Verified Baseline Measurements

Re-measured from `/home/hatch/workspace/gep-agy-name` with `src/main/resources` on the classpath:

- **CountryDetectionEvaluation**: `473 / 567` (`83.4%`)
  - `Address`: `94 / 94` (`100.0%`)
  - `PersonName`: `101 / 132` (`76.5%`) — **31 misses**
  - `BankAccount`: `74 / 86` (`86.0%`)
  - `CompanyName`: `141 / 185` (`76.2%`)
  - `Classification`: `63 / 70` (`90.0%`)
- **WebTestEvaluation**: `427 / 447` (`95.5%`), `20` pre-existing blocked failures (`ADDR-94`, `PERS-47`, `PERS-48`, `17 BANK` cases).
- **HardCaseEvaluation**: Part 1 all checks passed; Part 2 Rules-Only `9 / 10` (`90.0%`), Rules+Gemma `10 / 10` (`100.0%`).

Note: In `CountryDetectionEvaluation`, `SimulatedGemmaBackend` falls back to Stage 1 (`CountryDetector.extractCandidates`), so Stage 1 and Stage 2 (`+Adjudication`) produce identical results (`473 / 567`). All 31 `PersonName` misses originate in Stage 1 extraction and scoring in `src/main/scala/com/entityparser/parsers/CountryDetector.scala`.

---

## 2. Case-by-Case Grouping of the 31 PersonName Misses

### Group 1: Iberian (`ES` / `AR` / `MX`) Multi-Surname, Order, and Discriminator Over-Firing (8 misses)
- `PERS-03`: `Gabriel García Márquez` (exp `ES`, pred `MX`: `MX=3.18`, `AR=2.00`, `ES=2.00`) — `García` matches `ES/MX/AR` (`2.00`), and `MX` wins via a homonymous town `GazetteerHit` on `García` (`+1.18`).
- `PERS-73`: `María del Carmen Rodríguez García` (exp `ES`, pred `MX`: `MX=8.68`, `AR=4.00`, `ES=4.00`) — `María del` falsely triggers the `MX` pan-Hispanic compound given-name rule (`mar[ií]a\s+[A-Z...]+`, `+3.50`), compounded by `García` (`MX` city `+1.18`).
- `PERS-76`: `Carlos Alberto Gómez Martínez` (exp `AR`, pred `MX`: `MX=5.50`, `AR=4.00`, `ES=4.00`) — `Carlos Alberto` hits the pan-Hispanic `MX` given-name regex (`carlos\s+[A-Z...]+`, `+3.50`).
- `PERS-78`: `José Antonio Hernández Díaz` (exp `ES`, pred `MX`: `MX=9.00`, `ES=4.00`) — `José Antonio` fires **two** `MX` discriminator rules (`+7.00` total) against `ES` (`4.00`).
- `PERS-80`: `Laura Patricia Ruiz Moreno` (exp `AR`, pred `ES`: `ES=4.00`, `AR=0.65`) — standard two-surname Spanish-language name; `Ruiz` and `Moreno` appear only in `SurnamePatterns("ES")`.
- `PERS-81`: `JORGE LUIS CASTRO ORTEGA` (exp `ES`, pred `MX`: `MX=3.50`, `PH=2.00`) — `LUIS CASTRO` hits `MX`'s `luis\s+[A-Z...]+` rule (`+3.50`), while `ES` lacks coverage for non-`-ez` Spanish surnames.
- `PERS-83`: `RODRÍGUEZ GARCÍA, MARÍA DEL CARMEN` (exp `ES`, pred `MX`: `MX=8.68`, `AR=4.00`, `ES=4.00`) — formal comma-inverted `SURNAME1 SURNAME2, GIVEN` format; `MARÍA DEL` triggers `MX` (`+3.50`) plus `García` gazetteer (`+1.18`).
- `PERS-84`: `García Pérez Juan Carlos` (exp `AR`, pred `MX`: `MX=10.18`, `AR=6.33`, `ES=4.00`) — formal surname-first order (`Surname1 Surname2 Given1 Given2`, modeled as `AR` at `6.33`), overpowered because `MX` fires `Juan Carlos` **twice** (`+7.00`) plus `García` gazetteer (`+1.18`).

**Research mapping (`research/name_rules_research.md` §1, §5):**
- §1 (*Spanish*): Spanish names follow given name(s) + paternal surname + maternal surname (often with `-ez` patronymic morphology or `y`/`e`/`de la` particles), and formal/international records can invert to surname-first order (`García Pérez Juan Carlos`, `RODRÍGUEZ GARCÍA, MARÍA DEL CARMEN`). Common Spanish given names (`María`, `José`, `Juan`, `Carlos`, `Luis`, `Miguel`) and `del` Marian devotions (`María del Carmen`) are pan-Hispanic rather than Mexico-exclusive.
- §5 (*Written variants*): Comma-inverted `SURNAME, GIVEN` and trailing-given surname-first order carry structural order cues; homonymous city hits on matched surnames are false geographic signals.

---

### Group 2: Lusophone (`PT` vs `BR`) Discriminator Duplication & Surname Gazetteer Collision (2 misses)
- `PERS-85`: `João da Silva Santos` (exp `PT`, pred `BR`: `BR=16.00`, `PT=7.50`) — `BR` stacks 3 discriminator hits (`da Silva`, `Silva`, `da Silva` = `+10.50`) plus `Santos` (`BR` city `+1.50`), while `PT` gets only `1` discriminator hit (`Silva` = `+3.50`).
- `PERS-89`: `JOAQUIM DOS SANTOS COSTA` (exp `PT`, pred `BR`: `BR=16.00`, `PT=14.50`) — `BR` stacks 3 discriminator hits (`DOS SANTOS` from two duplicate rules + `SANTOS` = `+10.50`) plus `Santos` gazetteer (`+1.50`), narrowly beating `PT` (`14.50`, which includes `PT`'s `dos` particle cue).

**Research mapping (`research/name_rules_research.md` §1):**
- §1 (*Portuguese / Lusophone*): Both `PT` and `BR` share multiple family names and `da/das/do/dos/de` particles. Duplicate `dos santos` discriminator rules in `BR` and homonymous city hits on `Santos` (`BR`) distort the comparison when `PT`'s `dos`/`das` signal is present.

---

### Group 3: Chinese / Han Script & Diaspora Romanization Boundaries (5 misses)
- `PERS-32`: `蔡英文` (exp `TW`, pred `CN`: `CN=3.00`, `TW=2.50`) — all three characters exist in both `GB2312` and `Big5`; no script-exclusive clue separates `TW` from `CN`.
- `PERS-65`: `Chen Wei Ming` (exp `MY`, pred `CN`: `CN=7.00`, `TW=5.50`) — Hanyu Pinyin spelling without Malaysia context (`CN` is heritage-faithful for Pinyin).
- `PERS-66`: `Lim Ah Lek` (exp `MY`, pred `SG`: `SG=12.50`, `MY=2.00`) — Hokkien surname `Lim` + `Ah <syllable>`, shared across `SG` and `MY`.
- `PERS-104`: `Ahmed 張偉` (exp `CN`, pred `HK`: `HK=3.00`, `TW=3.00`, `SG=3.00`) — Arabic given name + Traditional Han (`張偉`), with no Pinyin or Mainland markers.
- `PERS-118`: `David Wei-Ming Chen 陳偉明` (exp `HK`, pred `TW`: `TW=5.00`, `HK=3.00`, `SG=3.00`) — Traditional Han + hyphenated Mandarin/Wade-Giles `Wei-Ming Chen` (rather than Cantonese `Wai Ming Chan`).

**Research mapping (`research/name_rules_research.md` §3, §5):**
- §3 (*Chinese*, *Cantonese vs Hokkien/Teochew Chinese*): Pinyin points to `CN`, Wade-Giles/hyphenated Mandarin (`Wei-Ming`) points to `TW`, Cantonese (`Chan`, `Wai`) points to `HK`/`MO`, and Hokkien/Teochew (`Lim`, `Ah`) is shared by `SG` and `MY`. Each of these 5 cases either matches the heritage-expected system (`PERS-65`, `PERS-118`) or lacks any non-memorized string cue separating the overlapping jurisdictions (`PERS-32`, `PERS-66`, `PERS-104`).

---

### Group 4: Malay / Brunei Patronymic & Personal-Name Systems (2 misses)
- `PERS-124`: `Abdul Rahman bin Mohamed` (exp `BN`, pred `SG`: `SG=7.50`, `BN=7.50`, `MY=7.50`) — exact 3-way tie across `SG`/`BN`/`MY`; `SG` wins arbitrary `HashMap` bucket order.
- `PERS-125`: `Siti Nurhaliza` (exp `MY`, pred `NONE`: no candidates) — Malay Muslim female personal name where `bin`/`binti` is omitted.

**Research mapping (`research/name_rules_research.md` §2):**
- §2 (*Malay*): Personal name + `bin`/`binti` + father's personal name; the connector may be abbreviated or omitted, and Malay-world `bin` names are shared across `MY`, `SG`, and `BN`.

---

### Group 5: Western Generational Suffixes, Hyphenated+Apostrophe Names, and Arbitrary Ties (5 misses)
- `PERS-38`: `S. Rajaratnam` (exp `SG`, pred `NONE`: no candidates) — Tamil/South Indian initial-before-name convention (`S. <name>`), shared primarily with India (`IN`) rather than uniquely `SG`.
- `PERS-41`: `Barack Hussein Obama II` (exp `US`, pred `SG`: `SG/BN/MY=2.00`, `JP=0.88`) — `Hussein` matches Malay `SurnamePatterns`, while Western generational suffix `II` is ignored (`CountryDetector` only checks `Jr.`, unlike `PersonNameParser.NameSuffixes` which handles `Jr./Sr./II/III/IV`).
- `PERS-106`: `Elizabeth Anne Thompson` (exp `GB`, pred `US`: `US=3.27`, `AU/GB/NZ/CA=2.00`) — 5-way Anglo surname tie broken by `Elizabeth, NJ` city gazetteer hit (`+1.27`).
- `PERS-108`: `Mary-Kate O'Connor` (exp `US`, pred `IE`: `IE=5.50`) — US/CA hyphenated given-name regex (`[A-Z][a-z]+-[A-Z][a-z]+\s+[A-Z][a-z]+\b`) fails on apostrophe surnames (`O'Connor`), while `IE` scores both `SurnameHit` (`2.0`) and `DiscriminatorHit` (`3.5`).
- `PERS-111`: `JOHN SMITH` (exp `US`, pred `AU`: `AU/GB/NZ/CA/US=2.00`) — 5-way Anglo surname tie broken arbitrarily by Scala `HashMap` bucket order (`AU` first).

**Research mapping (`research/name_rules_research.md` §2, §4, §5):**
- §2 (*South Asian*): Initials before personal name (`S. Ramanujan`, `B.K.S. Iyengar`) indicate South Asian (Tamil/South Indian) tradition (`IN` primary, `SG`/`MY` diaspora).
- §4 (*Irish / Scottish*): `O'` and `Mac`/`Mc` are Irish/Scottish lineage prefixes (`O'Connor`, `MacDonald`).
- §5 (*Hyphens, spaces, initials, capitalization*): Preserve apostrophes/hyphens and generational suffixes (`Jr.`, `Sr.`, `II`, `III`, `IV`) across token boundaries; ties among culturally identical Anglo surnames should not depend on JVM `HashMap` iteration order.

---

### Group 6: Cross-Border Citizenship vs. Heritage Ambiguity (9 misses)
- Heritage-vs-citizenship mismatches where the string carries another tradition's explicit morphological marker (`name_rules_research.md` Scope & §4):
  - `PERS-01`: `John Fitzgerald Kennedy` (exp `US`, pred `IE`) — Irish lineage surname/middle name.
  - `PERS-26`: `Ludwig van Beethoven` (exp `DE`, pred `NL`) — Dutch/Flemish `van` particle (§4).
  - `PERS-40`: `Catherine Mary McKenna` (exp `AU`, pred `IE`) — Irish/Scottish `Mc` prefix (§4).
  - `PERS-109`: `James MacDonald` (exp `CA`, pred `IE`) — Scottish/Irish `Mac` prefix (§4).
  - `PERS-110`: `Sarah van der Berg` (exp `NZ`, pred `NL`) — Dutch `van der` particle (§4).
- Unmarked Anglo names with no country-specific string feature:
  - `PERS-39`: `Julia Gillard` (exp `AU`, pred `NONE`).
  - `PERS-42`: `George W. Bush` (exp `US`, pred `ZA` — spurious `George, ZA` / `Būsh, EG` city hits).
  - `PERS-44`: `J.K. Rowling` (exp `GB`, pred `NONE`).
  - `PERS-112`: `A. B. Cunningham` (exp `AU`, pred `NONE`).

---

## 3. Candidate General Improvements (Priority Order, Zero Memorized Names)

### Priority 1 (Selected): General Heritage Discriminator Hygiene, Surname-Homonym Gazetteer Suppression, Western Generational Suffixes, and Deterministic Cultural Tie-Breaking
A cohesive, zero-memorized-names improvement in `CountryDetector.scala` addressing the structural scoring distortions in Groups 1, 2, 4, and 5:
1. **Western Generational Suffixes (`Sr.`, `II`, `III`, `IV`)** (`name_rules_research.md` §5; extending existing `Jr.` rule and matching `PersonNameParser.NameSuffixes`):
   - Extend `US` generational suffix matching to `Sr\.?$` and multi-word capitalized names ending in Roman numerals `II|III|IV$` (case-sensitive for Roman numerals, >=2 preceding name tokens). Directly resolves `PERS-41`.
2. **Surname-Homonym Gazetteer Suppression on Bare Person Names** (`name_rules_research.md` Scope & §5):
   - When `isNameLike && !hasLegalFormHit && !hasNonNameCue`, suppress `GazetteerHit` entries whose `matchedKey` already matched a `SurnameHit` in step 6 (e.g., `García` -> `MX`, `Santos` -> `BR`, `Oliveira` -> `BR`). Preserves all passing cases that lack surname hits (`PERS-08`, `PERS-48`, `PERS-54`, `PERS-105`) while eliminating false city tie-breakers.
3. **Fix Duplicate & Pan-Hispanic / Pan-Lusophone Discriminator Over-Firing** (`name_rules_research.md` §1, §5):
   - **Lusophone (`PT`/`BR`)**: Remove the duplicate `dos santos`/`da santos`/`dos silva` alternation from `BR`'s first particle rule (already covered in the second rule) so `BR` does not double-stack `+7.0` over `PT`'s `dos` particle (`PERS-89`), while preserving all passing `BR` and `PT` cases.
   - **Iberian (`ES`/`AR`/`MX`)**: Remove duplicated compound given names from `MX`'s broad given-name rule (already listed in the compound rule), block `mar[ií]a`/`jos[eé]`/`juan`/`carlos`/`luis`/`miguel` from matching preposition/conjunction tokens (`del`/`de`/`la`/`los`/`las`/`y`/`e`) as second given names (`PERS-73`, `PERS-83`), and prevent `MX`'s given-name rules from overriding formal `SURNAME, GIVEN` (`isSingleCommaName`) or surname-first (`AR`) name order (`PERS-83`, `PERS-84`).
4. **Fix Hyphenated Given Name + Apostrophe Surname Pattern** (`name_rules_research.md` §4, §5):
   - Allow apostrophes in the surname token of the Western hyphenated given-name regex (`[A-Z][A-Za-z']+\b`), matching `Mary-Kate O'Connor` cleanly.
5. **Deterministic Cultural-Heritage Tie-Breaking on Bare Person Names** (`name_rules_research.md` §1, §2, §3):
   - Replace arbitrary Scala `HashMap` bucket ordering on exact score ties for bare person names (`isNameLike && !hasLegalFormHit && !hasNonNameCue`) with deterministic cultural tie-break ordering (`US > GB > CA > AU > NZ` for Anglo ties; `ES > AR > MX` for Spanish ties; preserving `BR > PT`, `SG > MY > BN`, `HK > TW > SG > CN`), leaving `CompanyName`, `Address`, `BankAccount`, and `Classification` ties untouched. Fixes `PERS-111`, `PERS-03`, `PERS-73`, `PERS-83`.

### Priority 2: Global `PersonNameDiscriminatorPatterns` Single-Hit-Per-Country Enforcement
Enforce "at most once per country" across all entries in `PersonNameDiscriminatorPatterns` (matching the code comment `max 1 per country`).
- *Pros*: Prevents any future or existing multi-rule stacking (`MX`, `BR`, `SG`, `CN`).
- *Cons*: Currently breaks `CLS-66` (`Wang Wei Consulting`, `CN` relies on 2 Pinyin discriminators to beat `TW` surname `Wang`) and requires refactoring shared `PT`/`BR` surname discriminators (`PERS-51`, `PERS-86`, `PERS-90`, `PERS-91`) across multiple categories. Deferred in favor of Priority 1's targeted, zero-regression deduplication.

### Priority 3: South Asian Initials & Russian Gendered Surname Morphology
Add `Initial(s). <Name>` + Sanskrit/Tamil suffix morphology (`-ratnam`, `-nathan`, `-raman`, `-swamy`) for `IN`/`SG` and Russian feminine/masculine surname endings (`-ova`, `-eva`, `-ovskiy`, `-evskiy`) for `RU`.
- *Pros*: Strengthens evidence on `PERS-08` (`Anna Karenina`) and `PERS-48` (`A. P. J. Abdul Kalam`).
- *Cons*: Both `PERS-08` and `PERS-48` already pass; `S. Rajaratnam` (`PERS-38`) would favor `IN` over `SG` under a general South Asian rule, yielding +0 net score on `PersonName` without a non-general Singapore override.
