# Base-build prototype — Round 3 spec: subdivision, three arms head-to-head

Date: 2026-11-23. Approved by xuri (option A). Builds on SPEC2.md / REPORT2.md.
Working directory: ~/workspace/base-prototype/

## The one question

Rounds 1–2 never actually tested AI subdivision (round 1: unparsable output;
round 2: free-API failures, 1,159 rule fallbacks, F1 unchanged at 0.9309).
A local probe on 2026-11-23 showed the local channel works (Gemma 3 4B GGUF via
llama-cli: JSON parse 4/4, conservation 4/4) but with weak quality
(pairwise F1 mean ≈ 0.68 vs rule fallback ≈ 0.89 on the same 4 small components).

Round 3 settles, on a larger sample and with a frozen eval protocol, whether
either of two AI arms beats the rule fallback:

- **Arm R — rules (baseline).** The exact rule-fallback code path in
  `subdivide.py` that round 2 used. Reuse the code; do not reimplement from a
  description. If the round-2 path cannot be isolated, say so in the report
  and use the closest identifiable equivalent, flagged.
- **Arm L — local LLM, done properly.** Local Gemma 3 4B
  (`~/workspace/entity-parsing/models/gemma-3-4b-it-Q4_K_M.gguf`) via
  `~/workspace/entity-parsing/tools/llama.cpp/llama-cli`, temp 0.
  Improvements over the probe, all mandatory:
  1. **Constrained output**: check `llama-cli --help`; if `--json-schema` (or
     `--grammar`) is supported, constrain output to
     `{"groups": [[<record-id>, ...], ...]}`. If neither is supported, use the
     probe's strict prompt + last-fenced-block extraction and record that
     constrained decoding was unavailable.
  2. **Stronger prompt**: state the §10 validation contract (every record ID
     exactly once, no empty groups, groups ordered by their first record ID),
     the grouping signals in priority order (account > phone > name+address),
     and ONE worked few-shot example built from synthetic records that are NOT
     in the eval sample.
  3. **Validation layer**: parse → check conservation (exact set equality),
     non-empty groups, IDs all from the input. On failure: one retry; on
     second failure: fall back to Arm R for that component. Count parses,
     retries, fallbacks separately.
  Context/output sized to the component (records ≤ 48; start from -c 8192,
  -n scaled, timeout 600 s per call).
- **Arm P — pairwise scorer first, LLM only on the hard remainder**
  (the design Gemini proposed and xuri approved testing).
  1. For every record pair inside a component, compute features: same account
     (exact), same phone (exact), name match (exact / token-Jaccard /
     normalized edit similarity), address token-Jaccard, name+address
     composite match. Combine into one score (weights hand-set and recorded).
  2. Pairs ≥ T_high = same; ≤ T_low = different; between = ambiguous.
     Cluster by connected components over "same" pairs. Ambiguous pairs are
     adjudicated by local Gemma (same model/CLI as Arm L) with a constrained
     YES/NO answer ("do these two records describe the same person/company?").
     Final clustering = connected components over same ∪ adjudicated-YES.
  3. Report the ablation: scorer-only F1 (ambiguous pairs treated as
     "different", no LLM) AND scorer+LLM F1, plus the fraction of pairs that
     needed the LLM (this number is the arm's cost claim — it must be small).

## Eval sample (frozen)

From round-2 data (`components.json` → `components_new`, `ground_truth.json`):

- **Multi set**: ALL 59 components containing ≥ 2 true entities
  (sizes 7–48 records, 2–5 true entities, 1,169 records total).
- **Control set**: 59 single-entity components, size-matched to the multi set
  by seeded selection (seed 20261123; match the multi size distribution as
  closely as the pool allows; record the picked component indices).
- **Dev/test split**: seeded shuffle (same seed) of the 118 → dev 59 / test 59,
  stratified so multi and control are balanced in each half.
  - Tune ONLY on dev: Arm P thresholds T_high/T_low and score weights,
    Arm L prompt wording (max 2 iterations) and decoding settings.
  - **Headline numbers come from the test half, with everything frozen.**
  - Also report full-sample numbers for every arm, clearly labeled as
    full-sample (dev-tuned), for comparability with rounds 1–2 and the probe.
- All arms receive identical input: the component's record list with
  record_id, raw_name, raw_address, raw_phone, raw_account (as in the probe).

## Metrics (per arm, on test half and full sample)

- Pairwise precision / recall / F1 — primary metric on multi components.
- B-cubed F1 on multi components.
- Control false-split rate: fraction of single-entity controls predicted
  as > 1 group (guardrail metric).
- Over-split count on multi (predicted groups > true entities) and
  under-split count (predicted < true).
- Conservation violations, retries, rule fallbacks (Arm L), LLM-adjudicated
  pair fraction (Arm P).
- Wall-clock time per arm; per-call latency stats for LLM calls.

## Selection criterion (eval gate — decide by this, not by narrative)

An AI arm **beats rules** iff, on the test half:
its multi pairwise F1 > Arm R's multi pairwise F1, AND its control
false-split rate ≤ Arm R's + 5 percentage points.
Report the verdict per arm in exactly these terms.

## Timing guardrail (no silent scale cuts)

Time the first 5 Arm L components and extrapolate. If the projected Arm L
total exceeds ~3 hours, reduce Arm L (only) to a stratified subsample —
all test-half multi components first, then dev multi, then controls —
and state the reduction and its reason prominently in REPORT3.md.
Never silently shrink the sample, the model, or the metrics.
Arms R and P-scorer always run on the full 118.

## Hard constraints

- The subdivision LLM is the LOCAL Gemma only. Do NOT call OpenRouter or
  Ant Ling APIs for any subdivision/adjudication call — that channel failed
  twice for infrastructure reasons and is out of scope for this round.
- No changes to components.json / ground_truth.json / round-2 artifacts.
  New code under `round3/` (or `round3_*.py`); outputs: `results3.json`,
  `REPORT3.md` in ~/workspace/base-prototype/. Save the exact Arm L prompt,
  the grammar/schema used, and Arm P's features/weights/thresholds into
  `round3/` so the run is reproducible end-to-end (fixed seed 20261123).
- REPORT3.md states, in order: the verdict per arm under the selection
  criterion; the headline test-half table; full-sample table; the ablation
  (scorer-only vs scorer+LLM, LLM pair fraction); failure taxonomy with at
  least 3 concrete mis-split components examined record-by-record; timing.
