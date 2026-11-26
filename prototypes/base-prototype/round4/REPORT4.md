# Round 4 — Arm P false-split fix (Gemini proposal, Muse-verified)

Date: 2026-11-26. Question: cut Arm P's test control FSR (16.7%, 5/30) without
giving back its test F1 (0.9508), under the frozen round-3 protocol
(seed 20261123, dev-tune / test-report, scorer-only — adjudication was net-zero).

## Diagnosis (from the 5 false-split controls: 576, 740, 1168, 155, 286)

- All 5 are singleton split-offs. In 4 of 5 the split-off record's account
  differs from the main group's by exactly 1 character (OCR/typo corruption),
  so same_account = 0 (−10 pts); in the 5th (740) the account matches but the
  phone differs by 1 digit and the name is initial-only ("J. Torres").
- All 5 best cross-group pair scores sit at 13.85–15.70, just under the
  operating T_high = 16. That threshold was picked by dev grid search
  maximizing F1 ONLY (dev F1 peaks at T=16: 0.9646) while dev FSR at T=16 was
  already 10.3% — the tuning objective had no FSR term.
- Process bug confirmed: predictions were generated at T_high = 16, but
  results3.json / REPORT3 record the defaults (15/5).

## Gemini's proposal (via gemini-api, gemini-3.1-flash-lite; flagships 503)

A. near_miss_account feature (edit distance 1, weight 12, gated addr_jaccard
   ≥ 0.8 AND same_phone) — claimed to fix all 5 cases.
B. Hub-phone suppression (precision protector).
C. Adaptive threshold for strong-context pairs.
D. Revised tuning objective: F1 − λ·max(0, FSR − 0.05), λ ≈ 2.
E. Keep single-linkage CC + singleton merge-back pass.

Muse review: A's mechanism is right but the claim is wrong — case 740 has a
matching account and a corrupted PHONE, so A cannot fix it (verified: V1's
only remaining split is exactly 740). A's same_phone gate is also weak here
(the hub phone +62-21-12345678 matches everything). C as specified fails
case 576 (name jaccard 0.33 < its 0.4 bound). D is the correct structural fix
for the tuning flaw. E unnecessary once the features exist.

## Local verification (eval_v2.py; harness reproduces round 3 exactly:
V0 @ T=16 → test F1 0.9508, FSR 0.167)

- V1 = baseline + near_miss_account (w12, gate addr ≥ 0.8), dev-tuned T=16:
  test macro F1 0.9631, FSR 1/30 (only 740 left).
- V2 = V1 + near_miss_phone (edit distance 1, w6, gate same_account or
  addr ≥ 0.8), dev-tuned T=16: **test macro F1 0.9736 (micro 0.9734),
  FSR 0/30; dev FSR 0/29 at every T in 13–18.**
- Threshold-only alternative (V0 @ T=13): test FSR 0/30 but F1 0.9537 and
  dev FSR 3.4% — V2 dominates on both halves.

## Verdict

V2 passes the round-3 selection criterion with margin: F1 0.9736 > rules
0.6461, FSR 0.000 ≤ 0 + 5pp. The near-miss features also RAISE multi F1
(the same 1-char corruption pattern occurs inside multi components).
Recommendation: adopt V2 as the §10 default splitter configuration, with
the FSR-penalized tuning objective (D); drop the LLM adjudication layer;
hub-phone suppression (B) remains a separate precision-side option.
Caveat: synthetic-data corruption model (≤1-char account/phone corruption)
is an assumption of this dataset; re-validate the near-miss gates on real
samples before production use.

## Addendum (2026-11-26 evening): validation on realistic data — Febrl4

At xuri's direction ("让 Web crawl 查询下真实的数据来测"), the near-miss
assumption was tested on Febrl4 (found via Firecrawl; recordlinkage toolkit
distribution): 5,000 originals + 5,000 duplicates, real Australian name/address
frequency distributions, corruption model fitted from real data studies.
Mapping: account = soc_sec_id (7 digits), name/address as in the files.
This distribution has NO phone field, and no two distinct entities share a
full address — phone near-miss and family-at-one-address risk remain untested.

1. **Corrosion distribution (5,000 true pairs)** — soc_sec_id edit distance:
   0 → 91.2%, 1 → 2.1%, 2 → 2.8%, ≥3 → 3.9% (incl. wholesale replacement).
   The synthetic ≤1-char assumption captures only ~24% of changed-ID cases;
   distance ≤2 captures ~56%.
2. **False-fire risk**: among 213 confusable cross-entity pairs (same surname
   + postcode), the near-miss rule (addr jaccard ≥ 0.8 gate) fired 0 times.
3. **Subdivision on mixed components** (surname+postcode blocking; 78 multi,
   4,670 controls; dev-tune/test-report as before):
   - V0: test F1 0.9772, FSR 30/2336 (1.28%)
   - V2 (dist-1 near-miss): test F1 0.9772, FSR 27/2336 (1.16%) — safe, small gain
   - V3 (dist ≤2; +12 / +10): test F1 **0.9860**, FSR 24/2336 (1.03%) — best on both
4. Read: on realistic data the near-miss feature is safe (no precision cost
   observed) but its effect is smaller than on our synthetic data, whose
   corruption was ID-centric by construction. V3 (distance ≤2) is the better
   default candidate; §10 currently records V2 — amendment pending xuri.
