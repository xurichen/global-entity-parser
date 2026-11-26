#!/usr/bin/env python3
"""Round 4: test Gemini's proposed fixes to Arm P scorer on the frozen Round-3 protocol.
Scorer-only (adjudication had zero net effect in round 3). Tune T_high on DEV, report TEST.
Variants:
  V0 baseline (round-3 features/weights)
  V1 + near_miss_account (Levenshtein==1, w=12, gate addr_jaccard>=0.8)
  V2 = V1 + near_miss_phone (Levenshtein==1, w=6, gate same_account or addr_jaccard>=0.8)
"""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent / 'round3'))
from arm_p import compute_pair_features, compute_score, cluster_from_pairs, DEFAULT_WEIGHTS

BASE = Path("/home/hatch/workspace/base-prototype")
sd = json.load(open(BASE / 'round3/sample_def.json'))
gt = json.load(open(BASE / 'ground_truth.json'))
by_id = {r['record_id']: r for r in gt['records']}
truth = gt['ground_truth']
sample_records = json.load(open(BASE / 'round3/sample_records.json'))

def lev_le1(a: str, b: str) -> bool:
    """True iff Levenshtein distance == 1 (and a != b)."""
    if a == b or not a or not b:
        return False
    la, lb = len(a), len(b)
    if abs(la - lb) > 1:
        return False
    if la == lb:
        return sum(1 for x, y in zip(a, b) if x != y) == 1
    if la > lb:
        a, b, la, lb = b, a, lb, la
    i = j = diff = 0
    while i < la and j < lb:
        if a[i] == b[j]:
            i += 1; j += 1
        else:
            j += 1; diff += 1
            if diff > 1:
                return False
    return True

def pair_score_v2(rec1, rec2, variant):
    f = compute_pair_features(rec1, rec2)
    s = compute_score(f, DEFAULT_WEIGHTS)
    if variant in ('V1', 'V2'):
        acc1 = rec1.get('raw_account', ''); acc2 = rec2.get('raw_account', '')
        if f['same_account'] == 0.0 and f['addr_token_jaccard'] >= 0.8 and lev_le1(acc1, acc2):
            s += 12.0
    if variant == 'V2':
        ph1 = rec1.get('raw_phone', ''); ph2 = rec2.get('raw_phone', '')
        if f['same_phone'] == 0.0 and (f['same_account'] == 1.0 or f['addr_token_jaccard'] >= 0.8) and lev_le1(ph1, ph2):
            s += 6.0
    return s

def run_component(ids, variant, t_high):
    same = set()
    for i in range(len(ids)):
        for j in range(i + 1, len(ids)):
            if pair_score_v2(by_id[ids[i]], by_id[ids[j]], variant) >= t_high:
                same.add((ids[i], ids[j]))
    return cluster_from_pairs(ids, same)

def metrics(indices, variant, t_high):
    """Return (macro F1 on multi, micro F1 on multi, FSR on controls)."""
    f1s = []
    tp = fp = fn = 0
    split = total_ctrl = 0
    type_by_idx = {s['component_index']: s['type'] for s in sd['full_sample']}
    for ci in indices:
        ids = sample_records[str(ci)]
        groups = run_component(ids, variant, t_high)
        if type_by_idx[ci] == 'control':
            total_ctrl += 1
            if len(groups) > 1:
                split += 1
            continue
        pred_pairs = set()
        for g in groups:
            for i in range(len(g)):
                for j in range(i + 1, len(g)):
                    pred_pairs.add(tuple(sorted((g[i], g[j]))))
        true_pairs = set()
        by_ent = {}
        for rid in ids:
            by_ent.setdefault(truth[rid], []).append(rid)
        for g in by_ent.values():
            for i in range(len(g)):
                for j in range(i + 1, len(g)):
                    true_pairs.add(tuple(sorted((g[i], g[j]))))
        p = len(pred_pairs & true_pairs) / max(1, len(pred_pairs))
        r = len(pred_pairs & true_pairs) / max(1, len(true_pairs))
        f1s.append(2 * p * r / (p + r) if (p + r) > 0 else 0.0)
        tp += len(pred_pairs & true_pairs); fp += len(pred_pairs - true_pairs); fn += len(true_pairs - pred_pairs)
    macro = sum(f1s) / max(1, len(f1s))
    micro_p = tp / max(1, tp + fp); micro_r = tp / max(1, tp + fn)
    micro = 2 * micro_p * micro_r / (micro_p + micro_r) if (micro_p + micro_r) > 0 else 0.0
    return macro, micro, split / max(1, total_ctrl), split, total_ctrl

dev_idx = sd['dev_indices']; test_idx = sd['test_indices']
for variant in ('V0', 'V1', 'V2'):
    best = None
    for t in [13, 14, 15, 16, 17, 18]:
        macro, micro, fsr, sp, tc = metrics(dev_idx, variant, t)
        obj = macro - 2.0 * max(0.0, fsr - 0.05)
        if best is None or obj > best[0]:
            best = (obj, t, macro, fsr)
    _, t_best, dev_macro, dev_fsr = best
    tmacro, tmicro, tfsr, tsp, ttc = metrics(test_idx, variant, t_best)
    print(f"{variant}: dev-tuned T_high={t_best} (dev macroF1={dev_macro:.4f}, dev FSR={dev_fsr:.3f}) "
          f"-> TEST macroF1={tmacro:.4f} microF1={tmicro:.4f} FSR={tfsr:.4f} ({tsp}/{ttc})")
