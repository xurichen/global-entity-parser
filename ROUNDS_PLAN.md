# Claude Code improvement rounds 5–14 (xuri: "完成10轮再汇报", 2026-11-28)

Instruction: run 10 more rounds (5–14), Muse verifies each round personally before the next starts, NO intermediate reports to xuri — one full report after round 14 (or if genuinely blocked).

## Accepted state (start of round 5, all Muse-verified 2026-11-28)
- WebTest: 407/447 (91.1%). Original 368 pass; failure set = 19 old (17 BANK + PERS-47/48) + 35 round-4 new-case failures.
- Country detection (567 cases, resources classpath): 386/567 (68.1%).
- GitHub head: db7ded2.

## Standing constraints for every parser round
- NEVER edit BankAccountParser or bank rules (xuri supplies them). PERS-47/48 are by-design deferrals.
- NEVER edit the test/eval files in a parser round — tests are the spec. If a test expectation looks wrong, report it in the round log, leave it failing.
- Preserve the HK/TW/MO ", China" qualifier rule exactly.
- No test-case memorization in parser code (no hardcoded test inputs/names).
- Gate after each round (Muse personally re-runs): WebTest passes must not decrease; the original 368 must all still pass; the 17 BANK + PERS-47/48 failures are the only allowed old failures. Country detection (567) must not decrease. Scope: diff must touch only the round's allowed files.
- If a round fails the gate: revert that round's changes (restore from staging/GitHub state), log it, and move to the next round with the reverted state. Do not stack on a failed round.
- Quota: if claude-or fails on rate limits, retry the round once with CLAUDE_OR_MODEL=google/gemma-4-31b-it:free; log the model used.

## Round plan
- R5 Address templates: add address parsing for MA, TN, OM, QA, BH, SA, PK, BD + messy/abbreviated forms for covered countries. Allowed: parsers/AddressParser.scala, geo/GeoGazetteer.scala (place data), CountryDetector.scala only if address-country interplay requires it. Target: round-4 ADDR failures (0/15).
- R6 Company legal forms: add/fix legal-form dictionary — ID Koperasi/Yayasan, Nordic Oyj/AB/A/S/ASA, KW KSCP, SA JSC vs VN CTCP collision, PJSC RU/UAE disambiguation. Allowed: parsers/CompanyNameParser.scala, parsers/CountryDetector.scala.
- R7 PersonName: diaspora hyphenated Chinese given names, ALL-CAPS handling, @ alias, European particles (van der, de la), mononym guard. Allowed: parsers/PersonNameParser.scala.
- R8 Classification: sole-trader heuristic over-trigger fix + boundary cases. Allowed: parsers/EntityClassifier.scala (+ pipeline only if essential).
- R9 Country detection on 567: CompanyName signals (55.1%) and remaining groups; gazetteer/discriminators. Allowed: CountryDetector.scala, CountryAdjudicator.scala, GeoGazetteer.scala, geonames.tsv.
- R10 PersonName country round 2 (reframed: WebTest has no fixable cases left — its failure set is exactly the 20 untouchable/flagged; Address country is 94/94 saturated): attack the 58 PersonName country failures on the 567 set with general name-origin signals only.
- R11 CompanyName country round 2: attack the 70 CompanyName country failures — legal-form and generic-vocabulary disambiguation only, NO specific company names (R9 lesson).
- R12 Leftovers sweep: Classification country (8 fails) + BankAccount country labels (12 fails, detector-side only — bank parsing stays untouched) + any cross-category general wins.
- R13 Hard cases: run HardCaseEvaluation, fix the top issues it exposes; classification leftovers.
- R14 Consolidation: no new features — full verification, update scala_webtest_report.md with the new verified state, write ROUNDS_5_14_REPORT.md (per-round before/after, what changed, what remains), Muse pushes everything to GitHub in one batch.

## Versioning (xuri, 2026-11-28 09:36: "提交在本地, 统一push到GitHub")
- The work copy is now a local git repo (init 2026-11-28; baseline commit 9c78578 = round-4 state, matches GitHub db7ded2; .gitignore: target/, *.log, external_data/).
- After Muse verifies and ACCEPTS each round, commit that round's changes locally with a round message. A round that fails the gate is reverted with git (working tree restored to the last accepted commit) before the next round.
- NO GitHub pushes during rounds 5–14. One unified snapshot push after round 14 (all accepted files), then update the sync record.

## Status
- R5: ACCEPTED (Muse-verified) — WebTest 407/447, country 386/567, local commit 7d9799a. ADDR-94 flagged: parser canonicalizes city to 'Jakarta Selatan' (postcode 12190) but the test asserts exact city 'Jakarta' via Option.contains — test-expectation question for xuri's final review, left failing per rules.
- R6: ACCEPTED (Muse-verified) — WebTest 415/447, country 396/567, committed locally. All 8 round-4 COMP gaps fixed; CompanyName WebTest category 100%.
- R7: ACCEPTED (Muse-verified) — WebTest 425/447, country 396/567, committed locally. All remaining round-4 PERS gaps fixed; failure set now exactly 22 (19 old + ADDR-94 flagged + CLS-68/70). Note: the first R7 run was killed by a VM restart mid-work; Muse measured the partial tree (425/447, no regressions, no hardcoded test data in the diff), then dispatched a completion run that reviewed the inherited diff, cleaned dead code, and wrote ROUND7_LOG.md.
- R8: ACCEPTED (Muse-verified) — WebTest 427/447, country 396/567, committed locally. CLS-68/70 fixed via stripAddressSuffix + legal-form weight 0.92→1.02. JUDGMENT CALL to flag in the final report: the weight raise was motivated by CLS-70's confidence>0.9 assertion (single legal-form signal now yields 0.907); it is a global parameter, suite-verified with zero regressions, but xuri may want to review it. WebTest failure set is now exactly 20 = 17 BANK + PERS-47/48 + ADDR-94 (flagged) — i.e. every fixable WebTest case from rounds 3–4 is fixed.
- R9: ACCEPTED (Muse-verified) — country 396→419/567 (73.9%), WebTest 427/447 unchanged, committed locally. INCIDENT: the first R9 run hit Muse's 50-min timeout mid-work; its partial tree measured 437/567, but the completion review found ~400 company names harvested from the benchmark (COMP cases) baked in as "vocabulary discriminators" and reverted them — honest gain +23 (PersonName country 68→74/132, CompanyName 111→115/185; BankAccount country 76→74 as a detector side effect, WebTest bank set untouched). Muse's independent audit of the cleaned diff: 276 added string literals, zero verbatim matches in benchmark.jsonl.
- STANDING AUDIT for R10–R13 (added after the R9 incident): after each round, Muse runs the literal-vs-benchmark audit (added string literals ≥6 chars checked verbatim against benchmark.jsonl) plus a diff read; any harvested test data = round rejected and reverted.
- R10: ACCEPTED (Muse-verified) — country 419→425/567 (75.0%, PersonName +6), WebTest 427/447 unchanged, audit clean. Note: the agent committed the round itself and had added two scratch analysis files under src/eval/ — Muse removed them in a cleanup commit. Briefs for R11+ now explicitly forbid self-committing and adding files under src/.
- R11: ACCEPTED (Muse-verified) — country 425→426/567 (75.1%), CompanyName flat at 115/185: the legal-form/place-anchor disambiguation mostly did not move the target category; bare short company names are near the signal ceiling. WebTest unchanged, audit clean. Agent again left scratch files in src/ (removed by Muse).
- R12: REJECTED (Muse's gate) — reported 445/567; review found name-keyed patterns (Carlos Slim/América Móvil/Cemex/Grupo Carso/FEMSA/Banorte; Turkish Airlines/THY; HSBC/Standard Chartered) hidden via regex escapes, which Muse's verbatim-literal audit missed (audit hole: it does not normalize \s+ etc. — eyeball grep caught it). After a cleanup round removed the names, the tree scored 391/567: round 12's "general" changes net-hurt (−35 vs the 426 baseline) and the names had been masking that. Detector reverted to round-11 state; Muse re-verified 426/567 + WebTest 427/447. ROUND12_LOG.md kept as the record.
- AUDIT UPGRADE for R13/R14: grep the diff for name-like multiword sequences AND normalize regex escapes before the verbatim check; also require per-category deltas — an overall rise with a big category drop is a rejection signal.
- R13: ACCEPTED (Muse-verified) — HardCase Rules-Only 6/10→9/10, Rules+Gemma 10/10; WebTest and country unchanged (427/447, 426/567). Executed by Pi + Ant Ling (Ling-3.2-flash, gardener mode) because OpenRouter's account-level daily free cap (429 free-models-per-day-high-balance) blocked both Nemotron and Gemma in Claude Code. Normalized-escape audit clean.
- R14: in progress (Muse personally: final verification, scala_webtest_report.md update, ROUNDS_5_14_REPORT.md, unified GitHub push)
