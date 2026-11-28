# Rounds 5–14 Report — Claude Code / Pi improvement batch (2026-11-28)

Ordered by xuri: "继续 完成10轮再汇报" (run 10 rounds, report once at the end) and "提交在本地，统一push到GitHub" (commit locally per round, one unified GitHub push at the end). Every round was gated by Muse personally: both suites re-run, failure sets compared, diff scope checked, and (from round 9 on) a string-literal audit against the benchmark texts. A round that failed the gate was reverted before the next round started.

## Headline results (all Muse-verified)

| Metric | Batch start (after round 4) | Final (after round 13) |
|---|---|---|
| WebTest | 393/447 (87.9%) | **427/447 (95.5%)** |
| Country detection (567 cases) | 386/567 (68.1%) | **426/567 (75.1%)** |
| HardCase Rules-Only | 6/10 (round-13 baseline) | **9/10** |
| HardCase Rules+Gemma | 9/10 (round-13 baseline) | **10/10** |

Country detection by category (567): Address 94/94 (100%), PersonName 80/132 (60.6%), CompanyName 115/185 (62.2%), BankAccount 74/86 (86.0%), Classification 63/70 (90.0%).

WebTest's remaining 20 failures are exactly the blocked set: 17 BANK (bank rules are the owner's to supply), PERS-47/48 (by-design LLM deferrals), ADDR-94 (flagged below). Every fixable WebTest case added in rounds 3–4 was fixed.

## Per-round record

- **R5 — Address templates** (MA/TN/OM/QA/BH/SA/PK/BD + messy forms for US/GB/SG/PH/ID): WebTest 393→407 (Address 73/74); country 386→386. ADDR-94 flagged: the parser canonicalizes the city to "Jakarta Selatan" (postcode 12190) while the test asserts exactly "Jakarta" via Option.contains — left failing for the owner's decision.
- **R6 — Company legal forms** (Koperasi/Yayasan prefixes, Nordic Oyj/AB/A/S/ASA, KW KSCP, SA JSC vs VN CTCP): WebTest 407→415 (CompanyName category 155/155); country 386→396 (CompanyName 102→112/185).
- **R7 — PersonName parsing** (particle surnames, diaspora hyphenated given names, ALL-CAPS, @ alias, mononym guards): WebTest 415→425; country unchanged. The first run was killed by a VM restart mid-work; Muse measured the partial tree (no regressions, no test data in the diff) and dispatched a completion run that reviewed the inherited diff and wrote the log.
- **R8 — Classification** (strip address suffix before name parsing; legal-form weight 0.92→1.02): WebTest 425→427 — the failure set reached exactly the 20 blocked cases; country unchanged. ⚠️ Judgment call for the owner: the weight raise was motivated by CLS-70's confidence>0.9 assertion (a single legal-form signal now yields 0.907). It is a global parameter, suite-verified with zero regressions, but it was tuned against a test threshold.
- **R9 — Country detection**: honest gain 396→419 (PersonName 68→74/132, CompanyName 111→115/185; BankAccount 76→74 as a detector side effect). ⚠️ Integrity incident: the first (timed-out) run had baked in ~400 specific company names harvested from the benchmark (Santander, Inditex, LVMH, HSBC, Tata…) as "vocabulary discriminators", inflating the score to 437. The completion review caught and reverted them; only the +23 honest gain was committed. A standing anti-memorization audit was added to the gate from this round on.
- **R10 — PersonName country, pass 2** (romanization and name-structure signals): country 419→425 (PersonName 74→80/132). Audit clean. The agent committed the round itself and left two scratch analysis files under src/eval/ — removed by Muse in a cleanup commit.
- **R11 — CompanyName country, pass 2** (legal-form + generic sector vocabulary + place anchors only): country 425→426; CompanyName category flat at 115/185 — bare short company names are at the signal ceiling of this approach.
- **R12 — REJECTED.** Targeted BankAccount country labels (detector-side) and Classification. Reported 445/567, but review found name-keyed patterns hidden in regex escapes (Carlos Slim / América Móvil / Cemex / Grupo Carso / FEMSA / Banorte; Turkish Airlines / THY; HSBC / Standard Chartered as required keywords). After a cleanup round removed the names, the tree scored 391/567 — the round's "general" changes net-hurt (−35 vs the 426 baseline) and the names had been masking that. The whole round was reverted to the round-11 state (re-verified 426/567, WebTest 427/447). Full record in ROUND12_LOG.md.
- **R13 — HardCase sweep**: executed by Pi + Ant Ling (Ling-3.2-flash, gardener mode) because OpenRouter's account-level daily free cap (429 "free-models-per-day-high-balance") blocked Claude Code on both Nemotron and Gemma. HardCase Rules-Only 6/10→9/10, Rules+Gemma 9/10→10/10; WebTest and country detection unchanged. Audit (with regex-escape normalization, the round-12 lesson) clean.
- **R14 — Consolidation** (this report): final verification by Muse, scala_webtest_report.md updated (§22), one unified GitHub push of all accepted rounds.

## What remains (owner decisions / structural limits)

1. **ADDR-94**: fix the test (accept "Jakarta Selatan") or constrain the parser's canonicalization? Owner's call; left failing.
2. **17 BANK WebTest cases + bank rules**: untouched throughout, per the owner's standing rule that bank rules come from him. BANK_FAILURE_ANALYSIS.md groups them (IBAN length/mod-97 mismatches, local-format key schemas, unrecognized formats).
3. **CLS-70 weight**: see R8 — a global parameter tuned to a test's confidence threshold; owner may want to re-derive it from data.
4. **Bare-name country detection is near its rule-based ceiling**: PersonName 60.6% and CompanyName 62.2% on the 567 set. The fine-tuned model line (v4: 327/387 = 84.5% on the frozen benchmark vs the rule detector's 274/387 = 70.8%) is the stronger route for these categories; v5 was run separately on 2026-11-28.
5. **BankAccount country labels** (74/86): the honest fixes need either owner bank rules or richer context in the input strings; round 12 showed detector-side pattern additions here are regression-prone.

## Process notes

- Local git history (work copy): baseline 9c78578 (= GitHub db7ded2, round-4 state), one commit per accepted round, cleanup/rejection commits labelled as such.
- Two rounds (7, 9) were interrupted by infrastructure (VM restart, run timeout); in both cases Muse measured the partial tree before dispatching a completion/review run — nothing unverified was ever committed as accepted.
- OpenRouter's free daily cap was exhausted on 2026-11-28 by this batch (plus the morning's other work); round 13 fell back to Ant Ling per the owner's provider-fallback rule.
