# ROUND 13 LOG — HardCase evaluation & fixes

## 1. HardCase baseline (before any change)

Suite: `src/main/scala/com/entityparser/eval/HardCaseEvaluation.scala`
(Part 1: 20 guardrail/convention checks, rules-only; Part 2: HC-01..HC-10, rules-only vs rules+Gemma.)

- Part 1: 20/20 PASS (unchanged throughout).
- Part 2 baseline: **Rules-Only = 6/10 (60.0%) | Rules+Gemma = 9/10 (90.0%)**
  - Rules-Only failures: HC-01, HC-02, HC-03 (all Address), HC-07 (PersonName).
  - Hybrid failure: HC-02 only.

### Failure groups (by type)

| Group | Cases | Root cause |
|---|---|---|
| A. Mail-handling annotation noise | HC-01 | Leading `Fwd:` routing tag + trailing `(Please deliver to reception)` service note make the US small-to-large regex fail entirely. |
| B. City corruption: mojibake + OCR digit | HC-02 | `MÃ¼nch3n (Urgent)`: (i) trailing `(Urgent)` glued into the city field, (ii) `Ã¼` mojibake, (iii) leet digit `3`→`e`. Root cause of the mojibake half: `InputCleaner.deterministicClean` applies NFKC **before** its mojibake-pair list, and NFKC decomposes `¼`→`1⁄4`, so the existing `"Ã¼"→"ü"` pair can never match (defeated by its own normalization step). Fails in BOTH rules-only and hybrid modes. |
| C. CJK city typo + non-romanized output | HC-03 | `广洲市` (one-char typo for 广州市) is not in the gazetteer, and the rules path outputs CJK raw, never romanized `Guangzhou`. |
| D. Confidence calibration | HC-07 | Two-token IN name parsed structurally correct (given + patronymic, culture SouthAsian) but hard-coded conf 0.58 < 0.75 threshold; the patronymic-vs-surname caveat is already carried by `flaggedEdgeCase` + warning + needsHumanReview. |

## 2. Changes (each one line, general convention; no benchmark-specific names in any encoding)

1. **`norm/Normalizer.scala`** — added `repairMojibake(s)`: general UTF-8-as-Latin-1 round-trip repair, gated on pure-Latin-1 input with a valid lead+continuation byte sequence and a clean re-decode (never fires on valid text).
2. **`norm/Normalizer.scala`** — inside `repairMojibake`, recompose NFKC-split vulgar fractions (`1⁄4/1⁄2/3⁄4` → `¼/½/¾`) before the byte round-trip, so mojibake repair works whether or not NFKC ran first (fixes group B's root cause generally).
3. **`parsers/AddressParser.scala`** — extracted the country dispatch into a local `parseByCountry` and added a repair-on-failure retry: strip leading mail-routing tags (`Fwd:/Attn:/Re:/Ref:/Fw:`) and one trailing all-alpha service note (`(Urgent)`, `(Please deliver to reception)`) — retry kept only when it parses strictly better (no change for any address that already parses).
4. **`parsers/AddressParser.scala`** — added `repairCityName` + helpers (`stripMailAnnotations`, `ocrDigitRepair` general OCR digit→letter confusables, `damerauEdits1`): when the raw city FAILS exact gazetteer resolution, try annotation-strip → mojibake repair → OCR-digit repair → all Damerau-1 edits, adopting the result ONLY on a unique canonical hit; exact hits are never rewritten.
5. **`parsers/PersonNameParser.scala`** — rule 16 (IN/LK): two-token given+patronymic/surname parses now return conf 0.80 (aligned with rule 17b's flagged South Asian convention) instead of 0.58; `flaggedEdgeCase`, warning, and hence `needsHumanReview` are unchanged; 3+ token names keep 0.58.

No specific person/company/bank names appear as signals anywhere in these changes; every change is justified by a general convention (mail metadata, NFKC-fraction recomposition, OCR confusables, edit-distance-1 spelling repair, confidence calibration consistent with existing rule 17b).

## 3. Three-suite before/after

| Suite | Before | After | Gate |
|---|---|---|---|
| HardCase Part 2 Rules-Only | 6/10 (60.0%) | **9/10 (90.0%)** | improved |
| HardCase Part 2 Rules+Gemma | 9/10 (90.0%) | **10/10 (100.0%)** | improved |
| WebTest | 427/447 (95.5%) | **427/447 (95.5%)** | identical 20 failures (17 BANK + PERS-47/48 + ADDR-94), byte-identical fail list |
| Country detection | 426/567 (75.1%) | **426/567 (75.1%)** | unchanged |

WebTest per-category (before == after, fail set identical):
Address 73/74 · BankAccount 54/71 · Classification 55/55 · CompanyName 155/155 · PersonName 90/92.

Country detection per-category (before == after):
Address 94/94 · PersonName 80/132 · CompanyName 115/185 · BankAccount 74/86 · Classification 63/70.

Evidence chain: after changes 1–5 except the fraction recompose (i.e. before change 2), HardCase was 8/10 rules-only with HC-02 still failing — pinpointing the NFKC-fraction root cause; adding change 2 took HC-02 in both modes and reached 9/10 + 10/10.

## 4. Documented but NOT fixed

- **HC-03 (CJK city typo + romanization)**: an honest fix needs either gazetteer-side CJK fuzzy matching (GeoGazetteer.scala is outside the allowed edit set) or a CJK character-confusable table; the only table that would fix this case is one containing the exact 洲→州 pair, i.e. benchmark memorization in disguise. Left as-is; hybrid passes via LLM.
- **HC-02 street field retains the leading `Attn:`** (city repair handles the check): stripping leading routing tags from the street field on *successful* parses was judged riskier than the annotation it removes; the whole-text retry already covers failed parses.
- **NFKC ordering in `InputCleaner.deterministicClean`** (mojibake pairs checked after NFKC) is the deeper defect behind group B, but InputCleaner.scala is outside the allowed edit set; `repairMojibake`'s fraction recompose neutralizes it for the city-repair path without touching that file.

## 5. Process compliance

- No eval files edited; BankAccountParser/bank logic untouched; HK/TW/MO rule and PERS-47/48 handling untouched (their WebTest failure mode is field-based and their rule-16 confidence path is unchanged by the `core.size == 2` gate).
- Scratch files only under /tmp; no git commands run; no files created under src/.
