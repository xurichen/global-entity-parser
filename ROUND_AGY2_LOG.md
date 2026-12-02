# Round 2 Evaluation Log (PersonName Cultural Heritage Signals)

## 1. Summary of Results (Baseline vs. After)

### CountryDetectionEvaluation (567 cases, `src/main/resources` on classpath)

| Scope | Baseline | After | Delta |
|---|---:|---:|---:|
| **Overall** | **452 / 567 (79.7%)** | **473 / 567 (83.4%)** | **+21 (+3.7 pp)** |
| Address | 94 / 94 (100.0%) | 94 / 94 (100.0%) | +0 |
| **PersonName** | **80 / 132 (60.6%)** | **101 / 132 (76.5%)** | **+21 (+15.9 pp)** |
| BankAccount | 74 / 86 (86.0%) | 74 / 86 (86.0%) | +0 |
| CompanyName | 141 / 185 (76.2%) | 141 / 185 (76.2%) | +0 |
| Classification | 63 / 70 (90.0%) | 63 / 70 (90.0%) | +0 |

Ambiguity group breakdown (`CountryDetectionEvaluation`, Baseline vs. After):
- `id_my`: `98.0%` (`49/50`) -> `100.0%` (`50/50`) (`+2.0%`)
- `es_mx_ar`: `46.5%` (`20/43`) -> `51.2%` (`22/43`) (`+4.7%`)
- `en_us_gb_au_ca_sg`: `68.8%` (`75/109`) -> `74.3%` (`81/109`) (`+5.5%`)
- `pt_br`: `77.8%` (`28/36`) -> `83.3%` (`30/36`) (`+5.6%`)
- `ar_sa_ae_qa_kw_eg`: `96.4%` (`54/56`) -> `98.2%` (`55/56`) (`+1.8%`)
- `zh_cn_hk_mo_tw_sg`: `70.5%` (`55/78`) -> `79.5%` (`62/78`) (`+9.0%`)
- `other`: `87.7%` (`171/195`) -> `88.7%` (`173/195`) (`+1.0%`)

Note: Stage 1 == Stage 2 (`+Adjudication`) in both runs because `SimulatedGemmaBackend` does not implement the `CountryAdjudicator` prompt schema.

### WebTestEvaluation (447 cases)

- **Baseline**: `427 / 447` (`95.5%`), `20` failed (`ADDR-94`, `PERS-47`, `PERS-48`, `BANK-21, 22, 24, 25, 26, 36, 38, 39, 40, 42, 43, 44, 45, 46, 47, 53, 56`).
- **After**: `427 / 447` (`95.5%`), exact same `20` failures.

### HardCaseEvaluation

- **Baseline**: Part 1 all checks passed; Part 2 Rules-Only = `9 / 10` (`90.0%`), Rules+Gemma = `10 / 10` (`100.0%`).
- **After**: Part 1 all checks passed; Part 2 Rules-Only = `9 / 10` (`90.0%`), Rules+Gemma = `10 / 10` (`100.0%`).

---

## 2. Files Changed

- `src/main/scala/com/entityparser/model/Models.scala`
- `src/main/scala/com/entityparser/parsers/CountryDetector.scala`
- `ANALYSIS2.md` (new analysis document in workspace root)
- `ROUND_AGY2_LOG.md` (this log in workspace root)

---

## 3. What the Changes Do

1. **Optional `weightOverride` on `CountryEvidence.ScriptLanguage`** (`Models.scala`):
   - Added `weightOverride: Option[Double] = None` (default `3.0`, matching existing callers) so primary vs. secondary Han script signals can be weighted cleanly.

2. **Simplified vs. Traditional Han Script & Japanese Kanji Detection** (`CountryDetector.scala`):
   - Added `classifyHanScript` using standard JDK `GB2312` and `Big5` encoders (no benchmark-derived character literals): characters encodable in `GB2312` but not `Big5` mark Simplified-only Han (`CN`/`SG`); characters encodable in `Big5` but not `GB2312` mark Traditional-only Han (`TW`/`HK`/`MO`).
   - Separated pure-Han Japanese Kanji names (using `SurnamePatterns("JP")`) from Chinese Han names (`PERS-19`, `PERS-56`).
   - Prioritized `CN` for Simplified-only pure Han (`PERS-13`), `TW` for Traditional-only pure Han (`PERS-117`) while keeping secondary `CN` weight so Traditional-written Mainland names with `CN` surnames (`PERS-116`) stay `CN`, and restricted Simplified-only mixed Latin+Han names to `SG`/`CN` rather than `HK`/`TW` (`PERS-17`).
   - Added `MO` Traditional-Han script evidence when a Lusophone given-name cue co-occurs with Han characters (`PERS-30`, `PERS-31`).

3. **Merged Duplicate `SurnamePatterns` Keys & Case-Insensitive ALL-CAPS Matching** (`CountryDetector.scala`):
   - Changed `SurnamePatterns` from a `Map(...)` literal (where duplicate `"JP"`, `"KR"`, `"ID"`, `"AE"`, `"BN"` keys silently overwrote earlier Kanji/Hangul/Indonesian/Arabic entries) to a list grouped by country code with `.distinct`.
   - Removed `"Sousa"` from `"BR"` in `SurnamePatterns` and `"da/dos sousa"` from `"BR"` discriminators so European Portuguese `"Sousa"` vs. Brazilian `"Souza"` acts as intended (`PERS-52`).
   - Enabled `(?iu)` case-insensitive Latin `SurnamePatterns` matching when the input is ALL-CAPS (`!s.exists(_.isLower) && s.exists(_.isUpper)`).

4. **Generalized `isNameLike` & `GeoAnchor` Suppression for Formal Person Names** (`CountryDetector.scala`):
   - Extended `isNameLike` beyond `wordTokens.length <= 5` and `!s.contains(',')` for non-digit inputs that lack address/company cues (`NonNameCuePattern`), covering multi-surname Iberian names (`PERS-04`, `PERS-52`, `PERS-75`) and single-comma `"SURNAME, GIVEN"` format (`PERS-83`, `PERS-94`), while preserving baseline behavior on `<= 5`-token no-comma inputs.
   - Suppressed `GeoAnchor` matches on bare person-name inputs (`isNameLike && !hasLegalFormHit && !hasNonNameCue`) so surnames like `LIMA` (`PERS-94`) do not trigger `PE` geo-anchors.

5. **Fixed Broken False-Positive Discriminators & Added General Heritage Morphology** (`CountryDetector.scala`):
   - **HK ALL-CAPS**: Replaced the wildcard 3-uppercase-word regex with Cantonese monosyllabic syllable/cluster constraints (`PERS-126`, `PERS-81`, `PERS-89`).
   - **JP romaji**: Enforced Japanese phonotactics (excluding `l`, `q`, `v`, `x`, and `c` not followed by `h`) and removed overly short `-da`/`-ta`/`-no`/`-ura` suffixes (`PERS-11`).
   - **RU patronymics**: Removed bare `ich|na` suffix matches (`PERS-40`).
   - **US/CA hyphenated names**: Excluded East Asian hyphenated names followed by Chinese/Korean surnames or containing Han characters (`PERS-119`).
   - **SG Hokkien/Teochew vs. HK Cantonese**: Restricted `SG` unconditional `Surname + Word` to Hokkien/Teochew surnames, requiring non-Cantonese phonetic cues (`hs-`, `-oo-`, `-iew`, `-ew`, `wei`, `ah`) for HK-shared surnames (`PERS-29`, `PERS-67`, `PERS-103`, `PERS-126`).
   - **MO Lusophone-Chinese hybrid**: Generalized `MO` to match Portuguese given-name cues combined with Han characters (`PERS-30`, `PERS-31`).
   - **AR surname-first order**: Added `(?iu)`, `[eé]` in `p[eé]rez`, and 1–2 trailing given-name tokens.
   - **Gulf `bin`, Malay `binti`, Anglo markers**: Kept pan-Arabic `bin` names on `SA` while keeping emirate/dynastic names on `AE`/`KW`/`QA`/`BH`/`OM` (`PERS-113`); added Malay female patronymic `\bbinti\b` (`PERS-114`); added `Sir` honorific (`PERS-43`), `Jr.` suffix (`PERS-02`), and double-barrelled Anglo surname check reusing `SurnamePatterns("GB")` (`PERS-130`).

---

## 4. Regressions Observed

- **None** across any evaluation suite or category:
  - `CountryDetectionEvaluation`: `PersonName` gained **21 cases** (`PERS-02, 04, 11, 13, 17, 19, 29, 30, 31, 43, 52, 56, 67, 75, 94, 113, 114, 117, 119, 126, 130`) with **0 PersonName losses**; `Address` (`94/94`), `BankAccount` (`74/86`), `CompanyName` (`141/185`), and `Classification` (`63/70`) all held at or above baseline.
  - `WebTestEvaluation`: `427/447` with the exact 20 pre-existing failures unchanged.
  - `HardCaseEvaluation`: `9/10` Rules-Only and `10/10` Rules+Gemma unchanged.
