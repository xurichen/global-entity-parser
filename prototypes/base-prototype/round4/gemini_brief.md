# Task: cut the false-split rate of a pairwise entity-resolution scorer

You are helping improve the subdivision step of an entity-resolution base build.
A connected-components pre-clustering produces components that may contain
several true entities. A pairwise scorer decides which record pairs inside a
component are the SAME entity; records are then clustered by connected
components over the "same" pairs. Pairs scoring in an ambiguous band were
adjudicated by a small local LLM, but that adjudication had ZERO net effect
(identical metrics with and without it), so treat this as a SCORER problem.

## The scorer (current design)

Features per record pair (records have raw_name, raw_address, raw_phone,
raw_account), weighted sum, max score 33:

- same_account (exact string match): weight 10
- same_phone (exact match): weight 8
- name_exact: weight 5
- name_token_jaccard * 3
- name_edit_similarity (SequenceMatcher ratio) * 2
- address_token_jaccard * 2
- name_addr_composite = min(name_token_jaccard, addr_token_jaccard) * 3

Decision: score >= T_high => same; score <= T_low => different; between =>
ambiguous. Operating point used in the last run: T_high = 16, T_low = 5
(tuned on a dev half by grid search maximizing pairwise F1 ONLY; the tuning
objective contained no false-split term).

## Frozen test-half results (59 multi-entity + 30 single-entity controls)

- Multi pairwise F1 = 0.9508 (rules baseline: 0.6461)
- Control false-split rate (FSR) = 5/30 = 16.7% (rules baseline: 0%)
- Selection criterion to pass: F1 > rules AND FSR <= rules + 5pp, i.e. FSR
  must fall to <= 5% (at most 1 of 30 controls) without giving back the F1.

## The 5 false-split controls — every one is a SINGLE record split off

In all 5 cases the split-off record's account number differs from the main
group's account by exactly ONE character (OCR/typo corruption), so
same_account = 0 and 10 points are lost. Its name is also a hard variant.
Address is identical (addr jaccard 1.0). Best cross-group pair scores:

1. Comp 576, best pair 13.85 — split-off: name "Youna, Steven" (reversed +
   typo of "Steven Young"), account "A2C758916457" vs main "ACC758916457",
   same phone, same address. Name token jaccard only 0.33.
2. Comp 740, best pair 15.60 — split-off: "J. Torres" (initial-only) vs
   "John Torres", SAME account, same address, phone differs in 1 digit.
3. Comp 1168, best pair 14.86 — split-off: "Pauf F. Thomas" (typo) vs
   "Paul F Thomas", account "A6C719718049" vs "ACC719718049", same phone,
   same address.
4. Comp 155, best pair 15.70 — split-off: "Enterprises NV LLLP" vs
   "Enterprises NV PLC" (legal-form variant), account differs in 1 digit
   (...384 vs ...304), same phone, same address.
5. Comp 286, best pair 14.43 — split-off: "GROUP" (truncated) vs
   "Group Ltd", account differs in 1 digit, same phone, same address.

## Dangers you must respect (over-merge side)

- The data contains POISON BRIDGE records: singletons that share a phone
  (e.g. a hub number +62-21-12345678 shared by MANY unrelated entities) or a
  similar address with a real entity but are NOT that entity. Phone is a weak,
  hub-prone key. Any rescue rule based mainly on phone will merge poison.
- Different entities can share name+address patterns (same building,
  similar company names). Precision on the 59 multi components (F1 0.9508)
  must not be sacrificed: report the expected precision risk of each fix.
- Accounts of DIFFERENT entities in this data differ by many characters;
  same-entity accounts differ by at most 1-2 (corruption model: single
  substitution / OCR char swap). You may use this, but state the assumption.

## What I need from you

Concrete, implementable changes to the scorer/clustering, ranked by expected
effect on FSR, each with: (a) the exact mechanism (feature/threshold/clustering
change, with suggested parameter values), (b) which of the 5 cases it fixes
and why, (c) the over-merge/precision risk and how to bound it, (d) how to
validate on the frozen dev/test protocol (tune on dev only, report test).
Also give me: a revised tuning objective that includes FSR, and your view on
whether single-linkage connected components should be replaced or augmented
(e.g. a cluster-level merge-back pass) — with the failure mode of each option.
Be specific and quantitative where the numbers above allow it. Do not propose
"use a bigger LLM" — the fix must live in the deterministic scorer.
