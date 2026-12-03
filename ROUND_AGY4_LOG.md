# Round 4 (AGY4) Evaluation Log (PersonName Cultural Heritage Signals)

## 1. Summary of Results (Baseline vs. After)

### CountryDetectionEvaluation (567 cases, `src/main/resources` on classpath)

| Scope | Baseline | After | Delta |
|---|---:|---:|---:|
| **Overall** | **473 / 567 (83.4%)** | **480 / 567 (84.7%)** | **+7 (+1.3 pp)** |
| Address | 94 / 94 (100.0%) | 94 / 94 (100.0%) | +0 |
| **PersonName** | **101 / 132 (76.5%)** | **108 / 132 (81.8%)** | **+7 (+5.3 pp)** |
| BankAccount | 74 / 86 (86.0%) | 74 / 86 (86.0%) | +0 |
| CompanyName | 141 / 185 (76.2%) | 141 / 185 (76.2%) | +0 |
| Classification | 63 / 70 (90.0%) | 63 / 70 (90.0%) | +0 |

Ambiguity group breakdown (`CountryDetectionEvaluation`, Baseline vs. After):
- `id_my`: `100.0%` (`50/50`) -> `100.0%` (`50/50`) (`+0.0%`)
- `es_mx_ar`: `51.2%` (`22/43`) -> `60.5%` (`26/43`) (`+9.3%`, `+4` cases)
- `en_us_gb_au_ca_sg`: `74.3%` (`81/109`) -> `76.1%` (`83/109`) (`+1.8%`, `+2` cases)
- `pt_br`: `83.3%` (`30/36`) -> `86.1%` (`31/36`) (`+2.8%`, `+1` case)
- `ar_sa_ae_qa_kw_eg`: `98.2%` (`55/56`) -> `98.2%` (`55/56`) (`+0.0%`)
- `zh_cn_hk_mo_tw_sg`: `79.5%` (`62/78`) -> `79.5%` (`62/78`) (`+0.0%`)
- `other`: `88.7%` (`173/195`) -> `88.7%` (`173/195`) (`+0.0%`)

Note: Stage 1 == Stage 2 (`+Adjudication`) in both runs because `SimulatedGemmaBackend` does not implement the `CountryAdjudicator` prompt schema.

### WebTestEvaluation (447 cases)

- **Baseline**: `427 / 447` (`95.5%`), `20` failed (`ADDR-94`, `PERS-47`, `PERS-48`, `BANK-21, 22, 24, 25, 26, 36, 38, 39, 40, 42, 43, 44, 45, 46, 47, 53, 56`).
- **After**: `427 / 447` (`95.5%`), exact same `20` pre-existing failures unchanged.

### HardCaseEvaluation

- **Baseline**: Part 1 all checks passed; Part 2 Rules-Only = `9 / 10` (`90.0%`), Rules+Gemma = `10 / 10` (`100.0%`).
- **After**: Part 1 all checks passed; Part 2 Rules-Only = `9 / 10` (`90.0%`), Rules+Gemma = `10 / 10` (`100.0%`).

---

## 2. Files Changed

- `src/main/scala/com/entityparser/parsers/CountryDetector.scala`
- `ANALYSIS3.md` (new analysis document in workspace root)
- `ROUND_AGY4_LOG.md` (this evaluation log in workspace root)

*(No changes to `BankAccountParser.scala`, `src/main/scala/com/entityparser/eval/`, or any benchmark/resource files; no new files under `src/`.)*

---

## 3. What the Change Does

All changes in `CountryDetector.scala` implement general naming-system, morphology, and scoring hygiene rules grounded in `research/name_rules_research.md`:

1. **Western Generational Suffixes (`Jr.`, `Sr.`, `II`, `III`, `IV`)** (`research/name_rules_research.md` §5; extending existing `Jr.` rule and aligning with `PersonNameParser.NameSuffixes`):
   - Extended `US` suffix matching from `Jr\.?$` to `(?:Jr|Sr)\.?$` plus multi-word capitalized names ending in Roman-numeral generational suffixes `II|III|IV$` (case-sensitive, requiring at least 2 preceding name tokens). Resolves `PERS-41` (`Barack Hussein Obama II`: `US` `3.50` > `SG/BN/MY` `2.00`).

2. **Hyphenated Given Name + Apostrophe Surname Support** (`research/name_rules_research.md` §4, §5):
   - Updated the trailing surname class in the `US`/`CA` hyphenated given-name pattern from `[A-Z][a-z]+\b` to `[A-Z][A-Za-z']+\b` so Irish/Western apostrophe surnames (e.g., `O'Connor`) are matched cleanly without altering `IE` heritage scoring.

3. **Duplicate & Pan-Hispanic / Pan-Lusophone Discriminator Hygiene** (`research/name_rules_research.md` §1, §5):
   - **Lusophone (`PT` vs `BR`)**: Removed duplicated `dos santos`/`da santos`/`dos silva` from `BR`'s first particle discriminator (already present in the second `BR` particle rule), stopping `BR` from double-stacking `+7.0` over `PT`'s `dos` particle (`PERS-89`: `JOAQUIM DOS SANTOS COSTA`).
   - **Iberian (`ES`/`AR`/`MX`)**: Removed duplicated compound given-name entries from `MX`'s broad given-name regex (already covered in the second `MX` rule) so `MX` does not stack `+7.0` over `AR` surname-first order (`PERS-84`: `García Pérez Juan Carlos`), and blocked Spanish particles/conjunctions (`del|de|la|los|las|y|e`) from matching as second given names (`PERS-73`: `María del Carmen Rodríguez García`, `PERS-83`: `RODRÍGUEZ GARCÍA, MARÍA DEL CARMEN`).

4. **Surname-Homonym Gazetteer Suppression on Bare Person Names** (`research/name_rules_research.md` Scope & §5):
   - Recorded `EntityNormalizer.keyToken` keys of matched `SurnamePatterns` per country (`matchedSurnamesByCountry`) and suppressed `GazetteerHit` entries on bare person names (`isBarePersonName = isNameLike && !hasLegalFormHit && !hasNonNameCue`) when `ev.matchedKey` already matched as a `SurnameHit` for that country. Prevents homonymous towns (`García` in `MX`, `Santos` in `BR`, `Oliveira` in `BR`) from double-scoring on surnames while preserving `PERS-08`, `PERS-48`, `PERS-54`, and `PERS-105`.

5. **Deterministic Cultural-Heritage Tie-Breaking on Bare Person Names** (`research/name_rules_research.md` §1, §2, §3):
   - Replaced arbitrary Scala `HashMap` iteration order on exact score ties for bare person names (`isBarePersonName`) with deterministic cultural tie-break priority (`US > GB > CA > AU > NZ`, `ES > AR > MX`, preserving `BR > PT`, `SG > MY > BN`, `HK > TW > SG > CN`, then ISO code), leaving `CompanyName`, `Address`, `BankAccount`, and `Classification` sorting completely untouched. Resolves `PERS-111` (`JOHN SMITH`) and, together with (3)–(4), resolves `PERS-03`, `PERS-73`, and `PERS-83`.

---

## 4. Regressions Observed

- **None** across any evaluation suite or category:
  - `CountryDetectionEvaluation`: `PersonName` gained **7 cases** (`PERS-03`, `PERS-41`, `PERS-73`, `PERS-83`, `PERS-84`, `PERS-89`, `PERS-111`) with **0 PersonName losses** (`101/132` -> `108/132`); `Address` (`94/94`), `BankAccount` (`74/86`), `CompanyName` (`141/185`), and `Classification` (`63/70`) all held identically at baseline.
  - `WebTestEvaluation`: `427 / 447` with the exact `20` pre-existing failures unchanged.
  - `HardCaseEvaluation`: `9 / 10` Rules-Only and `10 / 10` Rules+Gemma unchanged.
